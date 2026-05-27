// ===== Storage =====
var storage = {
  getToken: function() { return localStorage.getItem('sv_token'); },
  setToken: function(t) { localStorage.setItem('sv_token', t); },
  clearToken: function() { localStorage.removeItem('sv_token'); },
  getUser: function() { try { return JSON.parse(localStorage.getItem('sv_user')); } catch(e) { return null; } },
  setUser: function(u) { localStorage.setItem('sv_user', JSON.stringify(u)); }
};

// ===== API =====
function api(path, opts) {
  opts = opts || {};
  var headers = {};
  var token = storage.getToken();
  if (token) headers['Authorization'] = 'Bearer ' + token;
  if (!(opts.body instanceof FormData)) {
    headers['Content-Type'] = 'application/json';
  }
  return fetch(path, { method: opts.method || 'GET', headers: headers, body: opts.body })
    .then(function(r) { return r.json().then(function(d) { if (!r.ok) throw new Error(d.message || '请求失败'); return d; }); });
}

var FALLBACK_COVER = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="600" viewBox="0 0 400 600"><rect width="400" height="600" fill="#1a1a1a"/><text x="200" y="300" fill="#555" font-size="20" text-anchor="middle">暂无封面</text></svg>');

function esc(s) { return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

// ===== Routing =====
var currentPage = 'home';
var currentVideoId = null;
var currentUserId = null;

function navTo(page, data) {
  data = data || {};
  var paths = { home:'/', friends:'/friends', messages:'/messages', profile:'/profile', auth:'/login', upload:'/upload', detail:'/video/'+(data.videoId||''), user:'/user/'+(data.userId||'') };
  window.history.pushState({}, '', paths[page] || '/');
  currentPage = page;
  if (page === 'detail') currentVideoId = data.videoId;
  if (page === 'user') currentUserId = data.userId;
  render();
}

function render() {
  var main = document.getElementById('spa-main');
  if (!main) return;
  document.querySelectorAll('.nav-btn').forEach(function(b) { b.classList.toggle('active', b.dataset.page === currentPage); });

  if (currentPage === 'home') { renderHome(main); return; }
  if (currentPage === 'detail') { renderDetail(main, currentVideoId); return; }
  if (currentPage === 'user') { renderUserProfile(main, currentUserId); return; }
  if (currentPage === 'auth') { renderAuthPage(main); return; }
  if (currentPage === 'profile') { renderProfile(main); return; }
  if (currentPage === 'friends') { renderFriends(main); return; }
  if (currentPage === 'messages') { renderMessages(main); return; }
  if (currentPage === 'upload') { renderUpload(main); return; }
}

// ===== HOME - Video Feed =====
var feedState = { videos: [], currentIdx: 0, searchMode: false };

function renderHome(main) {
  main.innerHTML =
    '<div class="video-feed-container">' +
      '<div class="search-bar" id="search-bar">' +
        '<div class="search-input-wrap">' +
          '<input class="search-input" id="search-input" placeholder="搜索视频/用户...">' +
          '<button class="search-clear" id="search-clear">✕</button>' +
        '</div>' +
        '<button class="search-cancel" id="search-cancel" style="display:none">取消</button>' +
      '</div>' +
      '<div class="search-results" id="search-results" style="display:none"></div>' +
      '<div class="video-feed-list" id="video-feed-list"></div>' +
    '</div>';

  setupSearch();
  loadFeed();
}

function setupSearch() {
  var input = document.getElementById('search-input');
  var clear = document.getElementById('search-clear');
  var cancel = document.getElementById('search-cancel');
  var results = document.getElementById('search-results');
  var feed = document.getElementById('video-feed-list');
  var timer = null;

  input.addEventListener('input', function() {
    var v = input.value.trim();
    clear.style.display = v ? 'flex' : 'none';
    cancel.style.display = v ? 'block' : 'none';
    if (timer) clearTimeout(timer);
    if (v) {
      timer = setTimeout(function() { doSearch(v); }, 400);
      results.style.display = 'block';
      feed.style.display = 'none';
    } else {
      results.style.display = 'none';
      feed.style.display = '';
      results.innerHTML = '';
    }
  });

  clear.addEventListener('click', function() {
    input.value = '';
    clear.style.display = 'none';
    cancel.style.display = 'none';
    results.style.display = 'none';
    feed.style.display = '';
    results.innerHTML = '';
  });

  cancel.addEventListener('click', function() {
    input.value = '';
    clear.style.display = 'none';
    cancel.style.display = 'none';
    results.style.display = 'none';
    feed.style.display = '';
    results.innerHTML = '';
  });
}

function doSearch(q) {
  var results = document.getElementById('search-results');
  if (!results) return;
  results.innerHTML = '<div class="empty-state">搜索中...</div>';
  api('/api/search?q=' + encodeURIComponent(q)).then(function(data) {
    var items = data.items || [];
    if (items.length === 0) {
      results.innerHTML = '<div class="empty-state">没有找到相关内容</div>';
      return;
    }
    results.innerHTML =
      '<div class="video-grid">' +
      items.map(function(v) {
        return '<div class="search-result-card" data-id="' + v.id + '">' +
          '<img src="' + esc(v.cover_path || FALLBACK_COVER) + '" alt="" onerror="this.src=\'' + FALLBACK_COVER + '\'">' +
          '<div class="card-info"><div class="card-title">' + esc(v.title) + '</div><div class="card-views">♥ ' + (v.likes_count||0) + '</div></div>' +
        '</div>';
      }).join('') +
      '</div>';
    results.querySelectorAll('.search-result-card').forEach(function(card) {
      card.addEventListener('click', function() {
        var vid = Number(card.dataset.id);
        if (vid) navTo('detail', { videoId: vid });
      });
    });
  }).catch(function() {
    results.innerHTML = '<div class="empty-state">搜索失败</div>';
  });
}

function loadFeed() {
  var feed = document.getElementById('video-feed-list');
  if (!feed) return;
  feed.innerHTML = '<div class="empty-state">加载中...</div>';
  api('/api/videos?sort=latest&page=1&size=20').then(function(data) {
    feedState.videos = data.items || [];
    if (feedState.videos.length === 0) { feed.innerHTML = '<div class="empty-state">暂无视频</div>'; return; }
    feed.innerHTML = feedState.videos.map(function(v, i) { return feedVideoHTML(v, i); }).join('');
    feed.querySelectorAll('.feed-video-section').forEach(function(s, i) {
      setupFeedSection(s, i);
    });
    playSection(0);
    startFeedObserver(feed);
  }).catch(function() { feed.innerHTML = '<div class="empty-state">加载失败</div>'; });
}

function feedVideoHTML(v, i) {
  var avatarUrl = (v.user && v.user.avatar_url) || '';
  var avatarFallback = 'data:image/svg+xml,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100"><rect width="100" height="100" fill="#444"/><text x="50" y="65" fill="#aaa" font-size="40" text-anchor="middle">' + esc((v.user && v.user.username || 'U')[0]) + '</text></svg>');
  return '<section class="feed-video-section" data-idx="' + i + '" data-id="' + v.id + '" data-uid="' + (v.user && v.user.id || 0) + '">' +
    '<video class="feed-video" src="' + esc(v.storage_path) + '" poster="' + esc(v.cover_path || FALLBACK_COVER) + '" preload="metadata" playsinline webkit-playsinline loop muted></video>' +
    '<button class="feed-sound-toggle" data-idx="' + i + '">' +
      '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
        '<polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/>' +
      '</svg>' +
    '</button>' +
    '<div class="feed-info">' +
      '<div class="feed-username">@' + esc(v.user && v.user.username || '用户') + '</div>' +
      '<div class="feed-title">' + esc(v.title || '') + '</div>' +
      '<div class="feed-music"><span class="feed-music-icon">♪</span><span class="feed-music-text">@' + esc(v.user && v.user.username || '') + ' · 原创</span></div>' +
    '</div>' +
    '<div class="feed-actions">' +
      '<div class="feed-avatar-wrap" data-action="user" data-uid="' + (v.user && v.user.id || 0) + '">' +
        '<div class="feed-avatar-ring"><img src="' + esc(avatarUrl) + '" alt="" onerror="this.src=\'' + avatarFallback + '\'"></div>' +
        '<div class="feed-follow-badge">+</div>' +
      '</div>' +
      '<button class="feed-action-item like-btn' + (v.liked_by_me ? ' liked' : '') + '" data-action="like" data-id="' + v.id + '"><span class="feed-action-icon">♥</span><span class="feed-action-count">' + (v.likes_count||0) + '</span></button>' +
      '<button class="feed-action-item collect-btn' + (v.collected_by_me ? ' collected' : '') + '" data-action="collect" data-id="' + v.id + '"><span class="feed-action-icon">★</span><span class="feed-action-count">' + (v.collects_count||0) + '</span></button>' +
      '<button class="feed-action-item" data-action="comment" data-id="' + v.id + '"><span class="feed-action-icon">◎</span><span class="feed-action-count">评论</span></button>' +
      '<button class="feed-action-item" data-action="share" data-id="' + v.id + '"><span class="feed-action-icon">↗</span><span class="feed-action-count">分享</span></button>' +
    '</div>' +
    '<div class="speed-menu" id="speed-menu-' + i + '">' +
      ['0.5','0.75','1','1.25','1.5','2'].map(function(s) { return '<button class="speed-option' + (s==='1'?' active':'') + '" data-speed="' + s + '">' + s + 'x</button>'; }).join('') +
    '</div>' +
  '</section>';
}

function setupFeedSection(section, idx) {
  var video = section.querySelector('video');
  var speedMenu = document.getElementById('speed-menu-' + idx);
  var soundBtn = section.querySelector('.feed-sound-toggle');
  if (!video) return;

  // Video starts muted; sound toggle
  var isMuted = true;
  video.muted = true;
  if (soundBtn) {
    soundBtn.addEventListener('click', function(e) {
      e.stopPropagation();
      isMuted = !isMuted;
      video.muted = isMuted;
      soundBtn.innerHTML = isMuted
        ? '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>'
        : '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M19.07 4.93a10 10 0 010 14.14M15.54 8.46a5 5 0 010 7.07"/></svg>';
      if (!isMuted) {
        video.play().catch(function() {});
      }
    });
  }

  // Video error fallback - show poster on failure
  video.addEventListener('error', function() {
    video.style.display = 'none';
  });

  // Double-tap to like (no single-tap behavior - Douyin style)
  var tapTimer = null;
  section.addEventListener('click', function(e) {
    if (e.target.closest('button') || e.target.closest('.feed-avatar-wrap') || e.target.closest('.feed-actions')) return;
    if (tapTimer) {
      clearTimeout(tapTimer); tapTimer = null;
      handleDoubleTapLike(section, e);
    } else {
      tapTimer = setTimeout(function() { tapTimer = null; }, 280);
    }
  });

  // Long-press to toggle speed menu
  var pressTimer = null;
  section.addEventListener('touchstart', function(e) {
    if (e.target.closest('button') || e.target.closest('.feed-avatar-wrap')) return;
    pressTimer = setTimeout(function() {
      speedMenu.classList.toggle('show');
    }, 600);
  });
  section.addEventListener('touchend', function() { if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; } });
  section.addEventListener('touchmove', function() { if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; } });
  section.addEventListener('mousedown', function(e) {
    if (e.target.closest('button') || e.target.closest('.feed-avatar-wrap')) return;
    pressTimer = setTimeout(function() {
      speedMenu.classList.toggle('show');
    }, 600);
  });
  section.addEventListener('mouseup', function() { if (pressTimer) { clearTimeout(pressTimer); pressTimer = null; } });

  // Speed menu
  speedMenu.querySelectorAll('.speed-option').forEach(function(opt) {
    opt.addEventListener('click', function(e) {
      e.stopPropagation();
      video.playbackRate = parseFloat(opt.dataset.speed);
      speedMenu.querySelectorAll('.speed-option').forEach(function(o) { o.classList.toggle('active', o === opt); });
      speedMenu.classList.remove('show');
    });
  });

  // Action buttons
  section.querySelectorAll('[data-action]').forEach(function(btn) {
    btn.addEventListener('click', function(e) {
      e.stopPropagation();
      handleAction(btn.dataset.action, Number(btn.dataset.id), btn);
    });
  });

  // Avatar click -> user profile
  var avatarWrap = section.querySelector('.feed-avatar-wrap');
  if (avatarWrap) {
    avatarWrap.addEventListener('click', function(e) {
      e.stopPropagation();
      var uid = Number(avatarWrap.dataset.uid);
      if (uid) navTo('user', { userId: uid });
    });
  }
}

function toggleSpeedMenu(menu, idx) {
  menu.classList.toggle('show');
}

function handleDoubleTapLike(section, e) {
  if (!storage.getToken()) return;
  var videoId = Number(section.dataset.id);
  var idx = Number(section.dataset.idx);

  // Heart burst animation
  var cx = (e.touches && e.touches[0] ? e.touches[0].clientX : e.clientX);
  var cy = (e.touches && e.touches[0] ? e.touches[0].clientY : e.clientY);

  for (var i = 0; i < 3; i++) {
    (function(delay, offsetX, offsetY, size) {
      setTimeout(function() {
        var heart = document.createElement('div');
        heart.className = 'heart-burst';
        heart.textContent = '♥';
        heart.style.left = (cx + offsetX) + 'px';
        heart.style.top = (cy + offsetY) + 'px';
        heart.style.fontSize = size + 'rem';
        document.body.appendChild(heart);
        setTimeout(function() { heart.remove(); }, 1000);
      }, delay);
    })(i * 40, (Math.random() - 0.5) * 40, (Math.random() - 0.5) * 40, 3.5 + Math.random() * 2);
  }

  // API call
  api('/api/videos/' + videoId + '/like', { method: 'POST' }).then(function(r) {
    var v = feedState.videos[idx];
    if (v) { v.liked_by_me = r.liked; v.likes_count = Math.max(0, (v.likes_count||0) + (r.liked ? 1 : -1)); }
    var btn = section.querySelector('.like-btn');
    if (btn) {
      btn.classList.toggle('liked', r.liked);
      btn.querySelector('.feed-action-count').textContent = v ? v.likes_count : 0;
    }
  }).catch(function() {});
}

function handleAction(action, videoId, btn) {
  if (action === 'detail') { navTo('detail', { videoId: videoId }); return; }
  if (action === 'comment') { showCommentModal(videoId); return; }
  if (action === 'share') {
    var url = location.origin + '/video/' + videoId;
    if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(url).then(function() { alert('链接已复制'); }); }
    else { prompt('复制分享链接', url); }
    return;
  }
  if (!storage.getToken()) { navTo('auth'); return; }

  api('/api/videos/' + videoId + '/' + action, { method: 'POST' }).then(function(r) {
    var section = btn.closest('.feed-video-section');
    var countEl = btn.querySelector('.feed-action-count');
    if (action === 'like') {
      btn.classList.toggle('liked', r.liked);
      if (countEl) countEl.textContent = Math.max(0, Number(countEl.textContent||0) + (r.liked ? 1 : -1));
    }
    if (action === 'collect') {
      btn.classList.toggle('collected', r.collected);
      if (countEl) countEl.textContent = Math.max(0, Number(countEl.textContent||0) + (r.collected ? 1 : -1));
    }
  }).catch(function(e) { alert(e.message); });
}

function playSection(idx) {
  var feed = document.getElementById('video-feed-list');
  if (!feed) return;
  var sections = feed.querySelectorAll('.feed-video-section');
  sections.forEach(function(s, i) {
    var v = s.querySelector('video');
    if (!v) return;
    if (i === idx) { v.muted = true; v.play().catch(function() {}); v.style.display = ''; }
    else { v.pause(); v.currentTime = 0; }
  });
  sections[idx] && sections[idx].scrollIntoView({ behavior: 'smooth', block: 'start' });
  feedState.currentIdx = idx;
}

function startFeedObserver(feed) {
  var observer = new IntersectionObserver(function(entries) {
    entries.forEach(function(entry) {
      var video = entry.target.querySelector('video');
      if (!video) return;
      if (entry.isIntersecting) {
        video.muted = true;
        video.play().catch(function() {});
      } else {
        video.pause();
      }
    });
  }, { threshold: 0.6 });
  feed.querySelectorAll('.feed-video-section').forEach(function(s) { observer.observe(s); });

  // Keyboard
  document.addEventListener('keydown', function(e) {
    if (currentPage !== 'home') return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      var next = feedState.currentIdx + (e.key === 'ArrowDown' ? 1 : -1);
      if (next >= 0 && next < feedState.videos.length) playSection(next);
    }
  });
}

// ===== Comment Modal =====
function showCommentModal(videoId) {
  var existing = document.querySelector('.modal-overlay');
  if (existing) existing.remove();

  var overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.innerHTML =
    '<div class="modal-sheet">' +
      '<div class="modal-sheet-header"><h3>评论</h3><button class="modal-sheet-close">✕</button></div>' +
      '<div class="modal-sheet-body" id="modal-comments"><div class="empty-state">加载中...</div></div>' +
      '<div class="modal-sheet-footer"><input id="modal-input" placeholder="说点什么..."><button id="modal-submit">发送</button></div>' +
    '</div>';
  document.body.appendChild(overlay);

  overlay.querySelector('.modal-sheet-close').onclick = function() { overlay.remove(); };
  overlay.onclick = function(e) { if (e.target === overlay) overlay.remove(); };

  function loadComments() {
    api('/api/videos/' + videoId + '/comments').then(function(d) {
      var list = document.getElementById('modal-comments');
      if (!list) return;
      if (!d.items || d.items.length === 0) { list.innerHTML = '<div class="empty-state">暂无评论</div>'; return; }
      list.innerHTML = d.items.map(function(c) {
        return '<div class="modal-comment-item">' +
          '<div class="modal-comment-avatar"><img src="' + esc(c.avatar_url||'') + '" onerror="this.style.display=\'none\'"></div>' +
          '<div class="modal-comment-body"><strong>' + esc(c.username) + '</strong><p>' + esc(c.comment_content) + '</p><small>' + esc(c.created_at) + '</small></div>' +
        '</div>';
      }).join('');
    }).catch(function() { var l = document.getElementById('modal-comments'); if (l) l.innerHTML = '<div class="empty-state">加载失败</div>'; });
  }

  loadComments();

  document.getElementById('modal-submit').onclick = function() {
    if (!storage.getToken()) { navTo('auth'); overlay.remove(); return; }
    var input = document.getElementById('modal-input');
    var content = (input.value || '').trim();
    if (!content) return;
    api('/api/videos/' + videoId + '/comment', { method: 'POST', body: JSON.stringify({ content: content }) }).then(function() {
      input.value = '';
      loadComments();
    }).catch(function(e) { alert(e.message); });
  };
}

// ===== Auth Page =====
function renderAuthPage(main) {
  main.innerHTML =
    '<div class="auth-page">' +
      '<div class="auth-card">' +
        '<h2>短视频平台</h2>' +
        '<p class="subtitle">登录后体验完整功能</p>' +
        '<div class="auth-tabs"><button class="auth-tab active" data-mode="login">登录</button><button class="auth-tab" data-mode="register">注册</button></div>' +
        '<input class="auth-input" id="auth-username" placeholder="请输入用户名" autocomplete="username">' +
        '<input class="auth-input" id="auth-password" type="password" placeholder="请输入密码" autocomplete="current-password">' +
        '<input class="auth-input" id="auth-confirm" type="password" placeholder="请再次输入密码" style="display:none">' +
        '<button class="auth-submit" id="auth-submit">立即登录</button>' +
        '<p class="auth-message" id="auth-msg"></p>' +
        '<p style="text-align:center;margin-top:16px;font-size:0.78rem;color:#666">测试账号：任意中文名 / 密码 123456</p>' +
      '</div>' +
    '</div>';

  var mode = 'login';
  var tabs = main.querySelectorAll('.auth-tab');
  var confirmInput = document.getElementById('auth-confirm');
  var submitBtn = document.getElementById('auth-submit');

  tabs.forEach(function(t) {
    t.addEventListener('click', function() {
      mode = t.dataset.mode;
      tabs.forEach(function(b) { b.classList.toggle('active', b === t); });
      confirmInput.style.display = mode === 'register' ? 'block' : 'none';
      submitBtn.textContent = mode === 'register' ? '立即注册' : '立即登录';
    });
  });

  submitBtn.addEventListener('click', function() {
    var username = document.getElementById('auth-username').value.trim();
    var password = document.getElementById('auth-password').value;
    var confirm = document.getElementById('auth-confirm').value;
    var msg = document.getElementById('auth-msg');

    if (!username || !password) { msg.textContent = '请输入用户名和密码'; msg.className = 'auth-message error'; return; }
    if (mode === 'register' && password !== confirm) { msg.textContent = '两次密码不一致'; msg.className = 'auth-message error'; return; }
    if (mode === 'register' && password.length < 4) { msg.textContent = '密码至少4位'; msg.className = 'auth-message error'; return; }

    submitBtn.disabled = true;
    submitBtn.textContent = '请稍候...';
    msg.textContent = '';
    msg.className = 'auth-message';

    var path = mode === 'register' ? '/api/register' : '/api/login';
    api(path, { method: 'POST', body: JSON.stringify({ username: username, password: password }) }).then(function(r) {
      storage.setToken(r.token);
      storage.setUser(r.user);
      msg.textContent = '登录成功！';
      msg.className = 'auth-message success';
      setTimeout(function() { navTo('home'); }, 300);
    }).catch(function(e) {
      msg.textContent = e.message || '操作失败，请重试';
      msg.className = 'auth-message error';
    }).finally(function() {
      submitBtn.disabled = false;
      submitBtn.textContent = mode === 'register' ? '立即注册' : '立即登录';
    });
  });

  // Enter key to submit
  main.querySelectorAll('.auth-input').forEach(function(inp) {
    inp.addEventListener('keydown', function(e) { if (e.key === 'Enter') submitBtn.click(); });
  });
}

// ===== Profile Page =====
function renderProfile(main) {
  if (!storage.getToken()) { navTo('auth'); return; }

  var user = storage.getUser();
  main.innerHTML =
    '<div class="profile-shell">' +
      '<div class="profile-top">' +
        '<img class="profile-avatar" src="' + esc(user.avatar_url||'') + '" onerror="this.style.display=\'none\'">' +
        '<div class="profile-stats">' +
          '<div class="profile-stat"><div class="profile-stat-num" id="stat-videos">0</div><div class="profile-stat-label">作品</div></div>' +
          '<div class="profile-stat"><div class="profile-stat-num" id="stat-likes">0</div><div class="profile-stat-label">获赞</div></div>' +
          '<div class="profile-stat"><div class="profile-stat-num" id="stat-following">0</div><div class="profile-stat-label">关注</div></div>' +
        '</div>' +
      '</div>' +
      '<div class="profile-bio"><strong>@' + esc(user.username||'') + '</strong></div>' +
      '<div class="profile-actions">' +
        '<button class="profile-action-btn" id="profile-logout">退出登录</button>' +
      '</div>' +
      '<div class="profile-tabs">' +
        '<button class="profile-tab active" data-tab="mine">作品</button>' +
        '<button class="profile-tab" data-tab="liked">赞过</button>' +
        '<button class="profile-tab" data-tab="collected">收藏</button>' +
      '</div>' +
      '<div class="profile-video-grid" id="profile-grid"></div>' +
    '</div>';

  document.getElementById('profile-logout').onclick = function() {
    api('/api/logout', { method: 'POST' }).catch(function(){});
    storage.clearToken();
    navTo('home');
  };

  var tabs = main.querySelectorAll('.profile-tab');
  tabs.forEach(function(t) {
    t.addEventListener('click', function() {
      tabs.forEach(function(b) { b.classList.toggle('active', b === t); });
      loadProfileTab(t.dataset.tab);
    });
  });

  loadProfileTab('mine');
  loadProfileStats();
}

function loadProfileTab(tab) {
  var grid = document.getElementById('profile-grid');
  if (!grid) return;
  grid.innerHTML = '<div class="empty-state">加载中...</div>';

  var urls = { mine: '/api/profile/videos', liked: '/api/profile/liked', collected: '/api/profile/collected' };
  api(urls[tab] || urls.mine).then(function(d) {
    if (!d.items || d.items.length === 0) {
      grid.innerHTML = '<div class="empty-state">暂无内容</div>'; return;
    }
    grid.innerHTML = d.items.map(function(v) {
      return '<div class="profile-video-card" data-id="' + v.id + '">' +
        '<img src="' + esc(v.cover_path || FALLBACK_COVER) + '" alt="" onerror="this.src=\'' + FALLBACK_COVER + '\'">' +
        '<span class="play-icon">▷ ' + (v.likes_count||0) + '</span>' +
      '</div>';
    }).join('');
    grid.querySelectorAll('.profile-video-card').forEach(function(c) {
      c.addEventListener('click', function() { navTo('detail', { videoId: Number(c.dataset.id) }); });
    });
  }).catch(function() { grid.innerHTML = '<div class="empty-state">加载失败</div>'; });
}

function loadProfileStats() {
  var uid = storage.getUser() ? storage.getUser().id : 0;
  api('/api/profile/videos').then(function(d) { document.getElementById('stat-videos').textContent = (d.items||[]).length; }).catch(function(){});
  api('/api/profile/liked').then(function(d) { document.getElementById('stat-likes').textContent = (d.items||[]).length; }).catch(function(){});
  api('/api/friends').then(function(d) { document.getElementById('stat-following').textContent = (d.following||[]).length; }).catch(function(){});
}

// ===== User Profile Page (viewing another user) =====
function renderUserProfile(main, userId) {
  if (!userId) { navTo('home'); return; }

  main.innerHTML =
    '<div class="profile-shell">' +
      '<div class="profile-top">' +
        '<img class="profile-avatar" id="up-avatar" src="" alt="">' +
        '<div class="profile-stats">' +
          '<div class="profile-stat"><div class="profile-stat-num" id="up-videos">0</div><div class="profile-stat-label">作品</div></div>' +
          '<div class="profile-stat"><div class="profile-stat-num" id="up-followers">0</div><div class="profile-stat-label">粉丝</div></div>' +
        '</div>' +
      '</div>' +
      '<div class="profile-bio"><strong id="up-name">加载中...</strong></div>' +
      '<div class="profile-actions">' +
        '<button class="profile-action-btn primary" id="up-follow">关注</button>' +
        '<button class="profile-action-btn" id="up-back">返回首页</button>' +
      '</div>' +
      '<div class="profile-video-grid" id="up-grid"></div>' +
    '</div>';

  document.getElementById('up-back').onclick = function() { navTo('home'); };

  // Load user data
  api('/api/user/' + userId).then(function(d) {
    var u = d.user;
    document.getElementById('up-name').textContent = '@' + (u.username || '');
    document.getElementById('up-avatar').src = u.avatar_url || '';
    document.getElementById('up-avatar').onerror = function() { this.style.display = 'none'; };
    document.getElementById('up-videos').textContent = d.video_count || 0;
    document.getElementById('up-followers').textContent = d.follower_count || 0;

    var followBtn = document.getElementById('up-follow');
    if (d.is_following) {
      followBtn.textContent = '已关注';
      followBtn.classList.remove('primary');
    }

    followBtn.onclick = function() {
      if (!storage.getToken()) { navTo('auth'); return; }
      api('/api/user/' + userId + '/follow', { method: 'POST' }).then(function(r) {
        if (r.following) {
          followBtn.textContent = '已关注';
          followBtn.classList.remove('primary');
        } else {
          followBtn.textContent = '关注';
          followBtn.classList.add('primary');
        }
        document.getElementById('up-followers').textContent = r.follower_count || 0;
      }).catch(function(e) { alert(e.message); });
    };

    // Videos
    var grid = document.getElementById('up-grid');
    if (!d.videos || d.videos.length === 0) {
      grid.innerHTML = '<div class="empty-state">暂无视频</div>';
    } else {
      grid.innerHTML = d.videos.map(function(v) {
        return '<div class="profile-video-card" data-id="' + v.id + '">' +
          '<img src="' + esc(v.cover_path || FALLBACK_COVER) + '" alt="" onerror="this.src=\'' + FALLBACK_COVER + '\'">' +
        '</div>';
      }).join('');
      grid.querySelectorAll('.profile-video-card').forEach(function(c) {
        c.addEventListener('click', function() { navTo('detail', { videoId: Number(c.dataset.id) }); });
      });
    }
  }).catch(function() {
    main.innerHTML = '<div class="empty-state" style="padding-top:100px">用户不存在</div>';
  });
}

// ===== Friends Page =====
function renderFriends(main) {
  if (!storage.getToken()) { navTo('auth'); return; }

  main.innerHTML =
    '<div class="friends-shell">' +
      '<h2>关注动态</h2>' +
      '<div class="following-scroll" id="following-list"></div>' +
      '<div class="friends-video-grid" id="friends-grid"></div>' +
    '</div>';

  api('/api/friends').then(function(d) {
    var following = d.following || [];
    var items = d.items || [];

    var fl = document.getElementById('following-list');
    if (following.length === 0) { fl.innerHTML = '<div class="empty-state">还没关注任何人</div>'; }
    else {
      fl.innerHTML = following.map(function(u) {
        return '<div class="following-chip">' +
          '<img src="' + esc(u.avatar_url||'') + '" onerror="this.style.display=\'none\'">' +
          '<span>' + esc(u.username) + '</span></div>';
      }).join('');
    }

    var fg = document.getElementById('friends-grid');
    if (items.length === 0) { fg.innerHTML = '<div class="empty-state">关注的人还没有发布视频</div>'; }
    else {
      fg.innerHTML = items.map(function(v) {
        return '<div class="profile-video-card" data-id="' + v.id + '">' +
          '<img src="' + esc(v.cover_path || FALLBACK_COVER) + '" alt="" onerror="this.src=\'' + FALLBACK_COVER + '\'">' +
        '</div>';
      }).join('');
      fg.querySelectorAll('.profile-video-card').forEach(function(c) {
        c.addEventListener('click', function() { navTo('detail', { videoId: Number(c.dataset.id) }); });
      });
    }
  }).catch(function() {
    document.getElementById('following-list').innerHTML = '<div class="empty-state">加载失败</div>';
  });
}

// ===== Messages Page =====
function renderMessages(main) {
  if (!storage.getToken()) { navTo('auth'); return; }

  main.innerHTML =
    '<div class="messages-shell">' +
      '<h2>通知中心</h2>' +
      '<div class="notification-list" id="notif-list"></div>' +
    '</div>';

  api('/api/messages').then(function(d) {
    var list = document.getElementById('notif-list');
    if (!d.items || d.items.length === 0) { list.innerHTML = '<div class="empty-state">暂无消息</div>'; return; }
    var icons = { like:'♥', comment:'◈', follow:'◎', forward:'↗' };
    list.innerHTML = d.items.map(function(n) {
      return '<div class="notification-item' + (n.is_read ? '' : ' unread') + '">' +
        '<div class="notif-icon ' + n.type + '">' + (icons[n.type]||'◆') + '</div>' +
        '<div class="notif-body"><p><strong>' + esc(n.sender_username) + '</strong> ' + esc(n.message) + '</p>' +
        (n.video_title ? '<div class="notif-video">视频：' + esc(n.video_title) + '</div>' : '') +
        '<small>' + esc(n.created_at) + '</small></div></div>';
    }).join('');
  }).catch(function() {
    document.getElementById('notif-list').innerHTML = '<div class="empty-state">加载失败</div>';
  });
}

// ===== Detail Page =====
function renderDetail(main, videoId) {
  if (!videoId) { navTo('home'); return; }
  main.innerHTML =
    '<div class="detail-shell">' +
      '<div class="detail-video-wrap"><video id="detail-video" controls playsinline></video></div>' +
      '<div class="detail-info">' +
        '<h2 id="d-title"></h2>' +
        '<p class="detail-author" id="d-author"></p>' +
        '<div class="detail-stats"><span id="d-likes"></span><span id="d-collects"></span><span id="d-forwards"></span></div>' +
        '<div class="detail-actions-row">' +
          '<button class="detail-btn" id="d-like">♥ 点赞</button>' +
          '<button class="detail-btn" id="d-collect">★ 收藏</button>' +
          '<button class="detail-btn" id="d-share">↗ 分享</button>' +
        '</div>' +
        '<div class="detail-comments"><h3>评论</h3>' +
          '<div class="detail-comment-form"><input id="d-comment-input" placeholder="说点什么..."><button id="d-comment-submit">发送</button></div>' +
          '<div id="d-comment-list"></div>' +
        '</div>' +
      '</div>' +
    '</div>';

  api('/api/videos/' + videoId).then(function(r) {
    var v = r.video;
    var comments = r.comments || [];
    var videoEl = document.getElementById('detail-video');
    videoEl.src = v.storage_path;
    videoEl.poster = v.cover_path || FALLBACK_COVER;
    document.getElementById('d-title').textContent = v.title;
    document.getElementById('d-author').textContent = '@' + (v.user && v.user.username) + ' · ' + v.created_at;
    document.getElementById('d-likes').textContent = '♥ ' + (v.likes_count||0);
    document.getElementById('d-collects').textContent = '★ ' + (v.collects_count||0);
    document.getElementById('d-forwards').textContent = '↗ ' + (v.forwards_count||0);
    if (v.liked_by_me) document.getElementById('d-like').classList.add('active');
    if (v.collected_by_me) document.getElementById('d-collect').classList.add('active');

    document.getElementById('d-like').onclick = function() {
      if (!storage.getToken()) { navTo('auth'); return; }
      api('/api/videos/' + videoId + '/like', { method: 'POST' }).then(function(rr) {
        v.liked_by_me = rr.liked; v.likes_count = Math.max(0, (v.likes_count||0) + (rr.liked?1:-1));
        document.getElementById('d-like').classList.toggle('active', rr.liked);
        document.getElementById('d-likes').textContent = '♥ ' + v.likes_count;
      });
    };
    document.getElementById('d-collect').onclick = function() {
      if (!storage.getToken()) { navTo('auth'); return; }
      api('/api/videos/' + videoId + '/collect', { method: 'POST' }).then(function(rr) {
        v.collected_by_me = rr.collected; v.collects_count = Math.max(0, (v.collects_count||0) + (rr.collected?1:-1));
        document.getElementById('d-collect').classList.toggle('active', rr.collected);
        document.getElementById('d-collects').textContent = '★ ' + v.collects_count;
      });
    };
    document.getElementById('d-share').onclick = function() {
      var url = location.origin + '/video/' + videoId;
      if (navigator.clipboard) { navigator.clipboard.writeText(url).then(function() { alert('链接已复制'); }); }
      else { prompt('复制链接', url); }
    };

    var cl = document.getElementById('d-comment-list');
    if (comments.length === 0) { cl.innerHTML = '<div class="empty-state">暂无评论</div>'; }
    else {
      cl.innerHTML = comments.map(function(c) {
        return '<div class="modal-comment-item">' +
          '<div class="modal-comment-avatar"><img src="' + esc(c.avatar_url||'') + '" onerror="this.style.display=\'none\'"></div>' +
          '<div class="modal-comment-body"><strong>' + esc(c.username) + '</strong><p>' + esc(c.comment_content) + '</p><small>' + esc(c.created_at) + '</small></div>' +
        '</div>';
      }).join('');
    }

    document.getElementById('d-comment-submit').onclick = function() {
      if (!storage.getToken()) { navTo('auth'); return; }
      var content = document.getElementById('d-comment-input').value.trim();
      if (!content) return;
      api('/api/videos/' + videoId + '/comment', { method: 'POST', body: JSON.stringify({ content: content }) }).then(function() {
        window.location.reload();
      });
    };
  }).catch(function() {
    main.innerHTML = '<div class="empty-state" style="padding-top:100px">视频加载失败</div>';
  });
}

// ===== Upload Page =====
function renderUpload(main) {
  if (!storage.getToken()) { navTo('auth'); return; }

  main.innerHTML =
    '<div class="upload-shell">' +
      '<div class="upload-card">' +
        '<h2>发布视频</h2>' +
        '<div class="upload-field"><label>视频标题</label><input type="text" id="up-title" placeholder="添加标题..."></div>' +
        '<div class="upload-field"><label>分类</label><select id="up-category"></select></div>' +
        '<div class="upload-field"><label>标签</label><div class="tag-chips" id="up-tags"></div></div>' +
        '<div class="upload-field"><label>视频文件</label><input type="file" id="up-video" accept="video/*"></div>' +
        '<div class="upload-field"><label>封面图片</label><input type="file" id="up-cover" accept="image/*"></div>' +
        '<button class="upload-submit" id="up-submit">发布</button>' +
        '<p class="upload-message" id="up-msg"></p>' +
      '</div>' +
    '</div>';

  Promise.all([api('/api/categories'), api('/api/tags')]).then(function(r) {
    var cats = r[0].items || [];
    var tags = r[1].items || [];
    var sel = document.getElementById('up-category');
    cats.forEach(function(c) { var o = document.createElement('option'); o.value = c.id; o.textContent = c.name; sel.appendChild(o); });
    var tc = document.getElementById('up-tags');
    tags.forEach(function(t) {
      var chip = document.createElement('span'); chip.className = 'tag-chip'; chip.textContent = t.name;
      chip.dataset.id = t.id;
      chip.addEventListener('click', function() { chip.classList.toggle('active'); });
      tc.appendChild(chip);
    });
  });

  document.getElementById('up-submit').addEventListener('click', function() {
    var title = document.getElementById('up-title').value.trim();
    var video = document.getElementById('up-video').files[0];
    var cover = document.getElementById('up-cover').files[0];
    var category = document.getElementById('up-category').value;
    var tags = Array.from(document.querySelectorAll('#up-tags .tag-chip.active')).map(function(c) { return c.dataset.id; });
    var msg = document.getElementById('up-msg');

    if (!title) { msg.textContent = '请输入标题'; msg.className = 'upload-message error'; return; }
    if (!video || !cover) { msg.textContent = '请选择视频和封面'; msg.className = 'upload-message error'; return; }
    if (!category) { msg.textContent = '请选择分类'; msg.className = 'upload-message error'; return; }

    var fd = new FormData();
    fd.append('title', title);
    fd.append('category_id', category);
    fd.append('tag_ids', tags.join(','));
    fd.append('video', video);
    fd.append('cover', cover);

    var btn = document.getElementById('up-submit');
    btn.disabled = true; btn.textContent = '上传中...';
    msg.textContent = ''; msg.className = 'upload-message';

    fetch('/api/upload', { method: 'POST', headers: { 'Authorization': 'Bearer ' + storage.getToken() }, body: fd })
      .then(function(r) { return r.json(); })
      .then(function(d) {
        if (!d.ok) throw new Error(d.message);
        msg.textContent = '发布成功！'; msg.className = 'upload-message success';
        setTimeout(function() { navTo('home'); }, 800);
      }).catch(function(e) {
        msg.textContent = e.message; msg.className = 'upload-message error';
      }).finally(function() {
        btn.disabled = false; btn.textContent = '发布';
      });
  });
}

// ===== Navigation =====
function setupNav() {
  document.querySelectorAll('.nav-btn').forEach(function(btn) {
    btn.addEventListener('click', function() {
      navTo(btn.dataset.page);
    });
  });
}

// ===== Init =====
document.addEventListener('DOMContentLoaded', function() {
  setupNav();
  // Determine initial page from URL path or pageInit
  var path = window.location.pathname;
  if (path === '/login') currentPage = 'auth';
  else if (path === '/profile') currentPage = 'profile';
  else if (path === '/friends') currentPage = 'friends';
  else if (path === '/messages') currentPage = 'messages';
  else if (path === '/upload') currentPage = 'upload';
  else if (/^\/video\/(\d+)$/.test(path)) { currentPage = 'detail'; currentVideoId = Number(path.match(/^\/video\/(\d+)$/)[1]); }
  else if (/^\/user\/(\d+)$/.test(path)) { currentPage = 'user'; currentUserId = Number(path.match(/^\/user\/(\d+)$/)[1]); }
  else if (window.pageInit === 'user' && window.initUserId) { currentPage = 'user'; currentUserId = window.initUserId; }
  else if (window.pageInit) currentPage = window.pageInit;
  else currentPage = 'home';
  render();
});

window.addEventListener('popstate', function() {
  var path = window.location.pathname;
  if (path === '/login') currentPage = 'auth';
  else if (path === '/profile') currentPage = 'profile';
  else if (path === '/friends') currentPage = 'friends';
  else if (path === '/messages') currentPage = 'messages';
  else if (path === '/upload') currentPage = 'upload';
  else if (/^\/video\/(\d+)$/.test(path)) { currentPage = 'detail'; currentVideoId = Number(path.match(/^\/video\/(\d+)$/)[1]); }
  else if (/^\/user\/(\d+)$/.test(path)) { currentPage = 'user'; currentUserId = Number(path.match(/^\/user\/(\d+)$/)[1]); }
  else currentPage = 'home';
  render();
});
