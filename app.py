import os
import secrets
from datetime import datetime, timedelta
from functools import wraps

import pymysql
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(__file__)
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
VIDEO_DIR = os.path.join(UPLOAD_DIR, 'videos')
COVER_DIR = os.path.join(UPLOAD_DIR, 'covers')
ALLOWED_EXTENSIONS = {'mp4', 'mov', 'avi', 'mkv', 'webm'}
IMAGE_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-change-me')
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024
app.config['JSON_AS_ASCII'] = False

DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', '123456'),
    'database': os.environ.get('DB_NAME', 'short_video_platform'),
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor,
}

os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(COVER_DIR, exist_ok=True)


def get_db():
    conn = pymysql.connect(**DB_CONFIG)
    return conn


def query_one(sql, params=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchone()
    finally:
        conn.close()


def query_all(sql, params=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchall()
    finally:
        conn.close()


def execute(sql, params=None):
    conn = get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params or ())
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def format_datetime_value(value):
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    return value


def serialize_row(row):
    if row is None:
        return None
    data = {}
    for key, value in row.items():
        data[key] = format_datetime_value(value)
    return data


def serialize_rows(rows):
    return [serialize_row(row) for row in rows]


def hash_password(raw):
    from werkzeug.security import generate_password_hash
    return generate_password_hash(raw)


def check_password(raw, hashed):
    from werkzeug.security import check_password_hash
    return check_password_hash(hashed, raw)


def allowed_file(filename, allowed):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


def create_token(user_id):
    token = secrets.token_urlsafe(32)
    expires_at = (datetime.utcnow() + timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S')
    execute(
        'INSERT INTO auth_tokens(user_id, token, expires_at) VALUES (%s, %s, %s)',
        (user_id, token, expires_at)
    )
    return token


def get_user_from_token(token):
    if not token:
        return None
    row = query_one(
        'SELECT user_id, expires_at FROM auth_tokens WHERE token=%s LIMIT 1',
        (token,)
    )
    if not row:
        return None

    expires_at = row['expires_at']
    if isinstance(expires_at, str):
        try:
            expires_at = datetime.strptime(expires_at, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            return None

    if expires_at < datetime.utcnow():
        return None

    user = query_one('SELECT id, username, avatar_url, created_at FROM users WHERE id=%s LIMIT 1', (row['user_id'],))
    return user


def auth_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get('Authorization', '')
        token = auth_header.replace('Bearer ', '').strip()
        if not token:
            token = request.headers.get('X-Auth-Token')
        user = get_user_from_token(token)
        if not user:
            return jsonify({'ok': False, 'message': '请先登录'}), 401
        request.current_user = user
        return fn(*args, **kwargs)
    return wrapper


def get_current_user_from_request():
    token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
    if not token:
        token = request.headers.get('X-Auth-Token')
    return get_user_from_token(token)


def parse_tag_ids(raw):
    if not raw:
        return []
    ids = []
    for part in str(raw).split(','):
        part = part.strip()
        if part:
            try:
                ids.append(int(part))
            except ValueError:
                continue
    return ids


def save_upload(file_storage, target_dir, allowed):
    filename = secure_filename(file_storage.filename)
    if not filename or not allowed_file(filename, allowed):
        raise ValueError('文件格式不合法')
    suffix = filename.rsplit('.', 1)[1].lower()
    unique_name = f'{secrets.token_hex(12)}.{suffix}'
    save_path = os.path.join(target_dir, unique_name)
    file_storage.save(save_path)
    return f'/uploads/{os.path.basename(target_dir)}/{unique_name}'


def fetch_video_list(sql, params=None):
    rows = query_all(sql, params or ())
    return rows


def format_user_payload(user):
    return {
        'id': user['id'],
        'username': user['username'],
        'avatar_url': user['avatar_url'] or '/static/images/default-avatar.png',
        'created_at': user['created_at'].strftime('%Y-%m-%d %H:%M:%S') if isinstance(user['created_at'], datetime) else str(user['created_at'])
    }


def format_video_row(row, current_user_id=None):
    return {
        'id': row['id'],
        'title': row['title'],
        'storage_path': row['storage_path'],
        'cover_path': row['cover_path'],
        'is_public': bool(row['is_public']),
        'category_id': row['category_id'],
        'category_name': row['category_name'],
        'tags': [tag for tag in (row['tags'] or '').split(',') if tag],
        'likes_count': row['likes_count'],
        'collects_count': row['collects_count'],
        'forwards_count': row['forwards_count'],
        'created_at': row['created_at'].strftime('%Y-%m-%d %H:%M:%S') if isinstance(row['created_at'], datetime) else str(row['created_at']),
        'user': {
            'id': row['user_id'],
            'username': row['username'],
            'avatar_url': row['avatar_url'] or '/static/images/default-avatar.png'
        },
        'liked_by_me': bool(row['liked_by_me']) if current_user_id else False,
        'collected_by_me': bool(row['collected_by_me']) if current_user_id else False,
    }


@app.route('/health')
def health():
    return jsonify({'ok': True, 'message': 'short video platform is running'})


@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    return send_from_directory(UPLOAD_DIR, filename)


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/login')
def login_page():
    return render_template('login.html')


@app.route('/upload')
def upload_page():
    return render_template('upload.html')


@app.route('/profile')
def profile_page():
    return render_template('profile.html')


@app.route('/friends')
def friends_page():
    return render_template('friends.html')


@app.route('/messages')
def messages_page():
    return render_template('messages.html')


@app.route('/video/<int:video_id>')
def video_detail_page(video_id):
    return render_template('video_detail.html', video_id=video_id)


@app.route('/user/<int:user_id>')
def user_profile_page(user_id):
    return render_template('user_profile.html', user_id=user_id)


@app.route('/api/register', methods=['POST'])
def register():
    payload = request.get_json(silent=True) or request.form
    username = str(payload.get('username', '')).strip()
    password = str(payload.get('password', '')).strip()
    if not username or not password:
        return jsonify({'ok': False, 'message': '用户名和密码不能为空'}), 400
    if len(password) < 4:
        return jsonify({'ok': False, 'message': '密码至少4位'}), 400
    existing = query_one('SELECT id FROM users WHERE username=%s LIMIT 1', (username,))
    if existing:
        return jsonify({'ok': False, 'message': '用户名已存在'}), 409
    user_id = execute(
        'INSERT INTO users(username, password_hash, avatar_url, created_at) VALUES (%s, %s, %s, %s)',
        (username, hash_password(password), None, datetime.utcnow())
    )
    token = create_token(user_id)
    user = query_one('SELECT id, username, avatar_url, created_at FROM users WHERE id=%s LIMIT 1', (user_id,))
    return jsonify({'ok': True, 'token': token, 'user': format_user_payload(user)})


@app.route('/api/login', methods=['POST'])
def login():
    payload = request.get_json(silent=True) or request.form
    username = str(payload.get('username', '')).strip()
    password = str(payload.get('password', '')).strip()
    if not username or not password:
        return jsonify({'ok': False, 'message': '用户名和密码不能为空'}), 400
    user = query_one('SELECT id, username, password_hash, avatar_url, created_at FROM users WHERE username=%s LIMIT 1', (username,))
    if not user or not check_password(password, user['password_hash']):
        return jsonify({'ok': False, 'message': '用户名或密码错误'}), 401
    token = create_token(user['id'])
    return jsonify({'ok': True, 'token': token, 'user': format_user_payload(user)})


@app.route('/api/logout', methods=['POST'])
def logout():
    token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
    if token:
        execute('DELETE FROM auth_tokens WHERE token=%s', (token,))
    return jsonify({'ok': True, 'message': '已退出登录'})


@app.route('/api/me')
@auth_required
def me():
    return jsonify({'ok': True, 'user': format_user_payload(request.current_user)})


@app.route('/api/categories')
def categories():
    return jsonify({'ok': True, 'items': serialize_rows(query_all('SELECT id, name, created_at FROM categories ORDER BY id ASC'))})


@app.route('/api/search')
def api_search():
    q = request.args.get('q', '').strip()
    if not q:
        return jsonify({'ok': True, 'items': []})

    current_user = None
    token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
    if token:
        current_user = get_user_from_token(token)
    current_user_id = current_user['id'] if current_user else None

    search_param = f'%{q}%'
    rows = query_all(
        '''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            CASE WHEN EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id) THEN 1 ELSE 0 END AS liked_by_me,
            CASE WHEN EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id) THEN 1 ELSE 0 END AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE v.is_public = 1 AND (v.title LIKE %s OR u.username LIKE %s)
        GROUP BY v.id
        ORDER BY v.created_at DESC
        LIMIT 30
        ''',
        (current_user_id or 0, current_user_id or 0, search_param, search_param)
    )
    return jsonify({'ok': True, 'items': [format_video_row(row, current_user_id) for row in rows]})


@app.route('/api/tags')
def tags():
    return jsonify({'ok': True, 'items': serialize_rows(query_all('SELECT id, name, created_at FROM tags ORDER BY id ASC'))})


@app.route('/api/videos')
def api_videos():
    current_user = None
    token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
    if token:
        current_user = get_user_from_token(token)

    current_user_id = current_user['id'] if current_user else None
    sort = request.args.get('sort', 'latest')
    page = max(1, int(request.args.get('page', 1)))
    size = min(50, int(request.args.get('size', 12)))
    offset = (page - 1) * size
    category_id = request.args.get('category_id', type=int)
    tag_id = request.args.get('tag_id', type=int)

    if sort == 'hot':
        order_sql = 'ORDER BY (v.likes_count + v.collects_count + v.forwards_count) DESC, v.created_at DESC'
    else:
        order_sql = 'ORDER BY v.created_at DESC'

    where = ['v.is_public = 1']
    params = [current_user_id or 0, current_user_id or 0]
    if category_id:
        where.append('v.category_id = %s')
        params.append(category_id)
    if tag_id:
        where.append('EXISTS (SELECT 1 FROM video_tag vt2 WHERE vt2.video_id = v.id AND vt2.tag_id = %s)')
        params.append(tag_id)

    sql = f'''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            CASE WHEN EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id) THEN 1 ELSE 0 END AS liked_by_me,
            CASE WHEN EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id) THEN 1 ELSE 0 END AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE {' AND '.join(where)}
        GROUP BY v.id
        {order_sql}
        LIMIT %s OFFSET %s
    '''
    params.extend([size, offset])
    rows = query_all(sql, tuple(params))
    return jsonify({'ok': True, 'items': [format_video_row(row, current_user_id) for row in rows]})


@app.route('/api/videos/<int:video_id>')
def api_video_detail(video_id):
    current_user = None
    token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
    if token:
        current_user = get_user_from_token(token)

    current_user_id = current_user['id'] if current_user else None
    row = query_one(
        '''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            CASE WHEN EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id) THEN 1 ELSE 0 END AS liked_by_me,
            CASE WHEN EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id) THEN 1 ELSE 0 END AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE v.id = %s
        GROUP BY v.id
        LIMIT 1
        ''',
        (current_user_id or 0, current_user_id or 0, video_id)
    )
    if not row:
        return jsonify({'ok': False, 'message': '视频不存在'}), 404
    if not row['is_public'] and (not current_user or current_user['id'] != row['user_id']):
        return jsonify({'ok': False, 'message': '该视频为私有内容'}), 403
    comments = serialize_rows(query_all(
        'SELECT c.id, c.comment_content, c.created_at, u.username, u.avatar_url FROM comments c JOIN users u ON u.id = c.user_id WHERE c.video_id=%s ORDER BY c.created_at DESC',
        (video_id,)
    ))
    return jsonify({'ok': True, 'video': format_video_row(row, current_user_id), 'comments': comments})


@app.route('/api/videos/<int:video_id>/comments')
def api_comments(video_id):
    comments = serialize_rows(query_all(
        'SELECT c.id, c.comment_content, c.created_at, u.username, u.avatar_url FROM comments c JOIN users u ON u.id = c.user_id WHERE c.video_id=%s ORDER BY c.created_at DESC',
        (video_id,)
    ))
    return jsonify({'ok': True, 'items': comments})


@app.route('/api/videos/<int:video_id>/comment', methods=['POST'])
@auth_required
def post_comment(video_id):
    content = request.get_json(silent=True, force=True).get('content', '').strip() if request.get_json(silent=True) else request.form.get('content', '').strip()
    if not content:
        return jsonify({'ok': False, 'message': '评论内容不能为空'}), 400
    video = query_one('SELECT id FROM videos WHERE id=%s LIMIT 1', (video_id,))
    if not video:
        return jsonify({'ok': False, 'message': '视频不存在'}), 404
    execute(
        'INSERT INTO comments(user_id, video_id, comment_content, created_at) VALUES (%s, %s, %s, %s)',
        (request.current_user['id'], video_id, content, datetime.utcnow())
    )
    return jsonify({'ok': True, 'message': '评论成功'})


@app.route('/api/videos/<int:video_id>/like', methods=['POST'])
@auth_required
def toggle_like(video_id):
    existing = query_one('SELECT id FROM likes WHERE user_id=%s AND video_id=%s LIMIT 1', (request.current_user['id'], video_id))
    if existing:
        execute('DELETE FROM likes WHERE id=%s', (existing['id'],))
        execute('UPDATE videos SET likes_count = GREATEST(0, likes_count - 1) WHERE id=%s', (video_id,))
        return jsonify({'ok': True, 'liked': False, 'message': '已取消点赞'})
    execute('INSERT INTO likes(user_id, video_id, created_at) VALUES (%s, %s, %s)', (request.current_user['id'], video_id, datetime.utcnow()))
    execute('UPDATE videos SET likes_count = likes_count + 1 WHERE id=%s', (video_id,))
    return jsonify({'ok': True, 'liked': True, 'message': '点赞成功'})


@app.route('/api/videos/<int:video_id>/collect', methods=['POST'])
@auth_required
def toggle_collect(video_id):
    existing = query_one('SELECT id FROM collects WHERE user_id=%s AND video_id=%s LIMIT 1', (request.current_user['id'], video_id))
    if existing:
        execute('DELETE FROM collects WHERE id=%s', (existing['id'],))
        execute('UPDATE videos SET collects_count = GREATEST(0, collects_count - 1) WHERE id=%s', (video_id,))
        return jsonify({'ok': True, 'collected': False, 'message': '已取消收藏'})
    execute('INSERT INTO collects(user_id, video_id, created_at) VALUES (%s, %s, %s)', (request.current_user['id'], video_id, datetime.utcnow()))
    execute('UPDATE videos SET collects_count = collects_count + 1 WHERE id=%s', (video_id,))
    return jsonify({'ok': True, 'collected': True, 'message': '收藏成功'})


@app.route('/api/videos/<int:video_id>/forward', methods=['POST'])
@auth_required
def forward_video(video_id):
    data = request.get_json(silent=True) or request.form
    content = str(data.get('content', '')).strip()
    if not content:
        return jsonify({'ok': False, 'message': '转发内容不能为空'}), 400
    video = query_one('SELECT id FROM videos WHERE id=%s LIMIT 1', (video_id,))
    if not video:
        return jsonify({'ok': False, 'message': '视频不存在'}), 404
    execute('INSERT INTO forwards(user_id, original_video_id, forward_content, created_at) VALUES (%s, %s, %s, %s)', (request.current_user['id'], video_id, content, datetime.utcnow()))
    execute('UPDATE videos SET forwards_count = forwards_count + 1 WHERE id=%s', (video_id,))
    return jsonify({'ok': True, 'message': '转发成功'})


@app.route('/api/upload', methods=['POST'])
@auth_required
def api_upload():
    video_file = request.files.get('video')
    cover_file = request.files.get('cover')
    title = request.form.get('title', '').strip()
    category_id = request.form.get('category_id', '').strip()
    is_public = 1 if request.form.get('is_public', '1') == '1' else 0
    tag_ids = parse_tag_ids(request.form.get('tag_ids', ''))

    if not title:
        return jsonify({'ok': False, 'message': '标题不能为空'}), 400
    if not video_file or not cover_file:
        return jsonify({'ok': False, 'message': '请上传视频和封面'}), 400
    if not category_id:
        return jsonify({'ok': False, 'message': '请选择分类'}), 400

    try:
        video_path = save_upload(video_file, VIDEO_DIR, ALLOWED_EXTENSIONS)
        cover_path = save_upload(cover_file, COVER_DIR, IMAGE_EXTENSIONS)
    except ValueError as exc:
        return jsonify({'ok': False, 'message': str(exc)}), 400

    video_id = execute(
        'INSERT INTO videos(user_id, title, storage_path, cover_path, is_public, category_id, likes_count, collects_count, forwards_count, created_at) VALUES (%s, %s, %s, %s, %s, %s, 0, 0, 0, %s)',
        (request.current_user['id'], title, video_path, cover_path, is_public, int(category_id), datetime.utcnow())
    )

    for tag_id in tag_ids:
        execute('INSERT INTO video_tag(video_id, tag_id) VALUES (%s, %s)', (video_id, tag_id))

    return jsonify({'ok': True, 'message': '上传成功', 'video_id': video_id})


@app.route('/api/profile/videos')
@auth_required
def profile_videos():
    rows = query_all(
        '''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            0 AS liked_by_me,
            0 AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE v.user_id=%s
        GROUP BY v.id
        ORDER BY v.created_at DESC
        ''',
        (request.current_user['id'],)
    )
    return jsonify({'ok': True, 'items': [format_video_row(row, request.current_user['id']) for row in rows]})


@app.route('/api/profile/liked')
@auth_required
def profile_liked():
    rows = query_all(
        '''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            1 AS liked_by_me,
            CASE WHEN EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id) THEN 1 ELSE 0 END AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id)
        GROUP BY v.id
        ORDER BY v.created_at DESC
        ''',
        (request.current_user['id'], request.current_user['id'])
    )
    return jsonify({'ok': True, 'items': [format_video_row(row, request.current_user['id']) for row in rows]})


@app.route('/api/profile/collected')
@auth_required
def profile_collected():
    rows = query_all(
        '''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            CASE WHEN EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id) THEN 1 ELSE 0 END AS liked_by_me,
            1 AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id)
        GROUP BY v.id
        ORDER BY v.created_at DESC
        ''',
        (request.current_user['id'], request.current_user['id'])
    )
    return jsonify({'ok': True, 'items': [format_video_row(row, request.current_user['id']) for row in rows]})


@app.route('/api/friends')
@auth_required
def api_friends():
    user_id = request.current_user['id']
    following = query_all(
        '''
        SELECT u.id, u.username, u.avatar_url
        FROM follows f
        JOIN users u ON u.id = f.followee_id
        WHERE f.follower_id = %s
        ORDER BY u.username ASC
        ''',
        (user_id,)
    )
    followed_ids = [row['id'] for row in following]
    items = []
    if followed_ids:
        placeholders = ','.join(['%s'] * len(followed_ids))
        rows = query_all(
            f'''
            SELECT
                v.*,
                u.username,
                u.avatar_url,
                c.name AS category_name,
                GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
                CASE WHEN EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id) THEN 1 ELSE 0 END AS liked_by_me,
                CASE WHEN EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id) THEN 1 ELSE 0 END AS collected_by_me
            FROM videos v
            JOIN users u ON u.id = v.user_id
            JOIN categories c ON c.id = v.category_id
            LEFT JOIN video_tag vt ON vt.video_id = v.id
            LEFT JOIN tags t ON t.id = vt.tag_id
            WHERE v.user_id IN ({placeholders}) AND v.is_public = 1
            GROUP BY v.id
            ORDER BY v.created_at DESC
            LIMIT 12
            ''',
            (user_id, user_id, *followed_ids)
        )
        items = [format_video_row(row, user_id) for row in rows]

    return jsonify({'ok': True, 'items': items, 'following': serialize_rows(following)})


@app.route('/api/messages')
@auth_required
def api_messages():
    user_id = request.current_user['id']
    rows = query_all(
        '''
        SELECT
            n.id,
            n.type,
            n.message,
            n.is_read,
            n.created_at,
            s.id AS sender_id,
            s.username AS sender_username,
            s.avatar_url AS sender_avatar,
            v.id AS video_id,
            v.title AS video_title
        FROM notifications n
        JOIN users s ON s.id = n.sender_id
        LEFT JOIN videos v ON v.id = n.video_id
        WHERE n.recipient_id = %s
        ORDER BY n.created_at DESC
        LIMIT 50
        ''',
        (user_id,)
    )
    return jsonify({'ok': True, 'items': serialize_rows(rows)})


@app.route('/api/user/<int:user_id>')
def api_user_profile(user_id):
    current_user = get_current_user_from_request()
    current_user_id = current_user['id'] if current_user else None

    user = query_one(
        'SELECT id, username, avatar_url, created_at FROM users WHERE id=%s LIMIT 1',
        (user_id,)
    )
    if not user:
        return jsonify({'ok': False, 'message': '用户不存在'}), 404

    videos = query_all(
        '''
        SELECT
            v.*,
            u.username,
            u.avatar_url,
            c.name AS category_name,
            GROUP_CONCAT(t.name ORDER BY t.name SEPARATOR ',') AS tags,
            CASE WHEN EXISTS (SELECT 1 FROM likes l WHERE l.user_id = %s AND l.video_id = v.id) THEN 1 ELSE 0 END AS liked_by_me,
            CASE WHEN EXISTS (SELECT 1 FROM collects co WHERE co.user_id = %s AND co.video_id = v.id) THEN 1 ELSE 0 END AS collected_by_me
        FROM videos v
        JOIN users u ON u.id = v.user_id
        JOIN categories c ON c.id = v.category_id
        LEFT JOIN video_tag vt ON vt.video_id = v.id
        LEFT JOIN tags t ON t.id = vt.tag_id
        WHERE v.user_id = %s AND v.is_public = 1
        GROUP BY v.id
        ORDER BY v.created_at DESC
        ''',
        (current_user_id or 0, current_user_id or 0, user_id)
    )

    follower_count = query_one(
        'SELECT COUNT(*) AS cnt FROM follows WHERE followee_id = %s',
        (user_id,)
    )['cnt']

    is_following = False
    if current_user_id and current_user_id != user_id:
        f = query_one(
            'SELECT id FROM follows WHERE follower_id=%s AND followee_id=%s LIMIT 1',
            (current_user_id, user_id)
        )
        is_following = bool(f)

    return jsonify({
        'ok': True,
        'user': format_user_payload(user),
        'videos': [format_video_row(v, current_user_id) for v in videos],
        'video_count': len(videos),
        'follower_count': follower_count,
        'is_following': is_following,
    })


@app.route('/api/user/<int:user_id>/follow', methods=['POST'])
@auth_required
def api_user_follow(user_id):
    if request.current_user['id'] == user_id:
        return jsonify({'ok': False, 'message': '不能关注自己'}), 400

    user = query_one('SELECT id FROM users WHERE id=%s LIMIT 1', (user_id,))
    if not user:
        return jsonify({'ok': False, 'message': '用户不存在'}), 404

    existing = query_one(
        'SELECT id FROM follows WHERE follower_id=%s AND followee_id=%s LIMIT 1',
        (request.current_user['id'], user_id)
    )

    if existing:
        execute('DELETE FROM follows WHERE id=%s', (existing['id'],))
        following = False
    else:
        execute(
            'INSERT INTO follows(follower_id, followee_id, created_at) VALUES (%s, %s, %s)',
            (request.current_user['id'], user_id, datetime.utcnow())
        )
        following = True

    follower_count = query_one(
        'SELECT COUNT(*) AS cnt FROM follows WHERE followee_id = %s',
        (user_id,)
    )['cnt']

    return jsonify({
        'ok': True,
        'following': following,
        'follower_count': follower_count,
        'message': '已关注' if following else '已取消关注',
    })


@app.route('/api/videos/<int:video_id>/edit', methods=['POST'])
@auth_required
def edit_video(video_id):
    video = query_one('SELECT id, user_id FROM videos WHERE id=%s LIMIT 1', (video_id,))
    if not video:
        return jsonify({'ok': False, 'message': '视频不存在'}), 404
    if video['user_id'] != request.current_user['id']:
        return jsonify({'ok': False, 'message': '无权限修改该视频'}), 403

    data = request.get_json(silent=True) or request.form
    title = str(data.get('title', '')).strip()
    is_public = data.get('is_public', None)
    category_id = data.get('category_id', None)
    tag_ids = parse_tag_ids(data.get('tag_ids', ''))

    updates = []
    params = []
    if title:
        updates.append('title=%s')
        params.append(title)
    if is_public is not None:
        updates.append('is_public=%s')
        params.append(1 if str(is_public) == '1' else 0)
    if category_id is not None and str(category_id) != '':
        updates.append('category_id=%s')
        params.append(int(category_id))

    if updates:
        params.append(video_id)
        execute(f'UPDATE videos SET {", ".join(updates)} WHERE id=%s', tuple(params))

    execute('DELETE FROM video_tag WHERE video_id=%s', (video_id,))
    for tag_id in tag_ids:
        execute('INSERT INTO video_tag(video_id, tag_id) VALUES (%s, %s)', (video_id, tag_id))

    return jsonify({'ok': True, 'message': '视频信息已更新'})


@app.context_processor
def inject_globals():
    return {'current_year': datetime.utcnow().year}


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
