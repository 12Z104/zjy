# 短视频平台

一个仿抖音风格的短视频 Web 应用，采用 **Python Flask** 后端 + **原生 JavaScript SPA** 前端架构，MySQL 数据持久化。

> GitHub: [https://github.com/12Z104/zjy](https://github.com/12Z104/zjy)

---

## 目录

- [功能特性](#功能特性)
- [技术栈](#技术栈)
- [项目结构](#项目结构)
- [数据库设计](#数据库设计)
- [快速开始](#快速开始)
- [环境变量](#环境变量)
- [API 文档](#api-文档)
- [前端架构](#前端架构)
- [设计说明](#设计说明)
- [许可证](#许可证)

---

## 功能特性

### 核心功能

- **视频 Feed 流** — 首页无限滚动加载，支持"最新"和"最热"两种排序
- **分类 & 标签筛选** — 按视频分类（搞笑/旅行/美食/音乐/科技）和标签过滤
- **视频播放** — 详情页支持 HTML5 原生视频播放器，展示完整信息

### 用户系统

- **注册 / 登录** — 用户名 + 密码注册，密码经 Werkzeug 哈希加密存储
- **Token 鉴权** — 登录后生成 Bearer Token，存入 `auth_tokens` 表，支持过期和登出
- **个人主页** — 展示用户发布的视频、点赞过的视频、收藏过的视频
- **查看他人主页** — 浏览任意用户的公开信息和视频列表

### 社交互动

- **点赞 / 取消点赞** — 实时更新视频点赞数
- **收藏 / 取消收藏** — 保存喜欢的视频到个人收藏夹
- **转发** — 附带文案转发视频
- **评论** — 在视频详情页发表和查看评论
- **关注 / 取关** — 关注感兴趣的用户，构建社交关系链

### 其他

- **朋友动态** — 专属 Feed 流，仅展示已关注用户发布的视频
- **通知中心** — 接收点赞、评论、关注、转发四类消息通知，支持已读/未读状态
- **搜索** — 按视频标题或用户名模糊搜索
- **视频上传** — 支持 mp4 / mov / avi / mkv / webm 格式，最大 200MB，自动生成上传记录

---

## 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| 后端框架 | Flask | 3.0.3 |
| 数据库驱动 | PyMySQL | 1.1.1 |
| WSGI 工具 | Werkzeug | 3.0.4 |
| 数据库 | MySQL | 5.7+ |
| 前端框架 | 原生 JavaScript（无框架依赖） | — |
| 样式方案 | CSS 自定义属性 + 暗夜主题 | — |
| 字体 | Google Fonts — Noto Sans SC | — |
| 头像生成 | DiceBear Avatars API | — |
| 封面图片 | Picsum Photos | — |

---

## 项目结构

```
短视频项目/
├── app.py                  # Flask 主应用（所有路由 + API + 鉴权中间件）
├── init_db.py              # 数据库初始化脚本（建库 → 建表 → 种子数据）
├── requirements.txt        # Python 依赖清单
├── .gitignore              # Git 忽略规则
│
├── templates/              # Jinja2 模板（SPA 页面外壳）
│   ├── base.html           #   基础布局：暗夜主题 <head> + 底部导航栏
│   ├── index.html          #   首页 — 视频 Feed 流
│   ├── login.html          #   登录 / 注册页
│   ├── upload.html         #   视频上传页
│   ├── profile.html        #   个人中心（我的作品/点赞/收藏）
│   ├── friends.html        #   朋友动态 Feed
│   ├── messages.html       #   通知中心
│   ├── video_detail.html   #   视频详情页（播放器 + 评论区）
│   └── user_profile.html   #   他人用户主页
│
├── static/                 # 前端静态资源
│   ├── app.css             #   全局样式表（~1000 行，精炼暗夜主题）
│   └── app.js              #   前端核心逻辑（SPA 路由 + API 封装 + UI 渲染）
│
├── uploads/                # 用户上传文件目录（.gitignore 排除）
│   ├── videos/             #   上传的视频文件
│   └── covers/             #   上传的封面图片
│
├── tmp_uploads/            # 上传临时目录（.gitignore 排除）
└── report_assets/          # 文档截图资源（.gitignore 排除）
```

---

## 数据库设计

共 **12 张表**，使用 InnoDB 引擎，utf8mb4 字符集，完整外键约束。

### ER 关系图

```
users ──1:N──> videos ──1:N──> comments
  │              │
  │              └── N:M ──> tags (via video_tag)
  │
  ├── N:M ──> users (via follows: follower → followee)
  │
  ├── 1:N ──> likes (user + video, unique)
  ├── 1:N ──> collects (user + video, unique)
  ├── 1:N ──> forwards (user + video)
  ├── 1:N ──> notifications (recipient + sender)
  └── 1:N ──> auth_tokens

videos ──N:1──> categories
```

### 表结构详情

| 表名 | 关键字段 | 说明 |
|------|----------|------|
| `users` | id, username, password_hash, avatar_url, created_at | 用户账号，密码 Werkzeug 哈希 |
| `categories` | id, name | 视频分类（搞笑/旅行/美食/音乐/科技） |
| `tags` | id, name | 视频标签（日常/城市/教程/创意/挑战） |
| `videos` | id, user_id, title, storage_path, cover_path, is_public, category_id, likes/collects/forwards_count | 视频元数据，冗余计数提升查询性能 |
| `video_tag` | video_id, tag_id (UNIQUE) | 视频-标签多对多关联 |
| `likes` | user_id, video_id (UNIQUE) | 点赞记录，唯一约束防重复 |
| `collects` | user_id, video_id (UNIQUE) | 收藏记录，唯一约束防重复 |
| `forwards` | user_id, original_video_id, forward_content | 转发记录 |
| `comments` | user_id, video_id, comment_content | 视频评论 |
| `follows` | follower_id, followee_id (UNIQUE) | 关注关系 |
| `notifications` | recipient_id, sender_id, type(ENUM), video_id, is_read | 通知消息（like/comment/follow/forward） |
| `auth_tokens` | user_id, token(UNIQUE), expires_at | 登录会话 Token |

### 设计要点

- **冗余计数** — `videos` 表的 `likes_count` / `collects_count` / `forwards_count` 通过应用层维护，避免高频 COUNT 查询
- **唯一约束** — 点赞/收藏/关注均设置唯一复合键，防止重复操作
- **软删除支持** — `videos.is_public` 字段可标记视频下架而非物理删除
- **Token 过期** — `auth_tokens.expires_at` 字段支持会话时效管理

---

## 快速开始

### 环境要求

- **Python** 3.8 及以上
- **MySQL** 5.7 及以上（需提前安装并运行）

### 1. 克隆项目

```bash
git clone https://github.com/12Z104/zjy.git
cd zjy
```

### 2. 配置 Python 环境

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows
.venv\Scripts\activate

pip install -r requirements.txt
```

### 3. 配置数据库

确保 MySQL 服务已启动，然后检查 `app.py` 和 `init_db.py` 中的数据库连接配置：

```python
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '123456',   # 修改为你的 MySQL 密码
}
```

也可以通过环境变量配置（见下方[环境变量](#环境变量)章节）。

### 4. 初始化数据库

```bash
python init_db.py
```

该脚本自动完成：
1. 创建数据库 `short_video_platform`
2. 创建全部 12 张数据表（含外键和索引）
3. 生成种子数据：10 个用户、40 条视频、关注关系、点赞、收藏、评论、通知

### 5. 启动应用

```bash
python app.py
```

默认在 `http://localhost:5000` 启动，终端会打印访问地址。

### 6. 测试账号

种子数据预设了 **10 个用户**，密码统一为 `123456`：

| 用户名 | 人设 | 视频数 |
|--------|------|--------|
| 小明爱旅行 | 旅行博主 | 4 |
| 吃货小红 | 美食博主 | 4 |
| 音乐达人阿杰 | 音乐博主 | 4 |
| 科技控老张 | 科技博主 | 4 |
| 搞笑大王 | 搞笑博主 | 4 |
| 舞蹈小仙女 | 舞蹈博主 | 4 |
| 摄影爱好者 | 摄影博主 | 4 |
| 宠物博主阿花 | 宠物博主 | 4 |
| 健身教练Leo | 健身博主 | 4 |
| 美妆博主CC | 美妆博主 | 4 |

每个用户之间已有随机关注关系、点赞和评论互动，可直接体验完整功能。

---

## 环境变量

应用支持通过环境变量覆盖默认配置，适用于生产部署：

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `FLASK_SECRET_KEY` | `dev-secret-change-me` | Flask Session 加密密钥，生产环境务必修改 |
| `DB_HOST` | `localhost` | MySQL 主机地址 |
| `DB_USER` | `root` | MySQL 用户名 |
| `DB_PASSWORD` | `123456` | MySQL 密码 |
| `DB_NAME` | `short_video_platform` | 数据库名称 |

使用示例（Linux / macOS）：

```bash
export FLASK_SECRET_KEY="your-random-secret"
export DB_PASSWORD="your-db-password"
python app.py
```

Windows (CMD)：

```cmd
set FLASK_SECRET_KEY=your-random-secret
set DB_PASSWORD=your-db-password
python app.py
```

---

## API 文档

### 页面路由（返回 HTML）

| 路径 | 方法 | 对应模板 | 说明 |
|------|------|----------|------|
| `/` | GET | index.html | 首页 Feed 流 |
| `/login` | GET | login.html | 登录/注册页 |
| `/upload` | GET | upload.html | 视频上传页 |
| `/profile` | GET | profile.html | 个人中心 |
| `/friends` | GET | friends.html | 朋友动态 |
| `/messages` | GET | messages.html | 通知中心 |
| `/video/<id>` | GET | video_detail.html | 视频详情页 |
| `/user/<id>` | GET | user_profile.html | 用户主页 |

### 认证 API

所有认证接口返回统一格式 `{ ok: bool, message?: string }`。

#### POST `/api/register` — 用户注册

```
Request:  { "username": "test", "password": "123456" }
Response: { "ok": true, "token": "xxx...", "user": { "id": 1, "username": "test", ... } }
Error:    { "ok": false, "message": "用户名已存在" }  (409)
```

#### POST `/api/login` — 用户登录

```
Request:  { "username": "test", "password": "123456" }
Response: { "ok": true, "token": "xxx...", "user": { ... } }
Error:    { "ok": false, "message": "用户名或密码错误" }  (401)
```

#### POST `/api/logout` — 退出登录

```
Headers:  Authorization: Bearer <token>
Response: { "ok": true, "message": "已退出登录" }
```

#### GET `/api/me` — 获取当前用户

```
Headers:  Authorization: Bearer <token>
Response: { "ok": true, "user": { "id": 1, "username": "test", ... } }
```

### 视频 API

#### GET `/api/videos` — 视频列表

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `sort` | string | `latest` | 排序方式：`latest`（最新）/ `hot`（最热） |
| `page` | int | `1` | 页码 |
| `size` | int | `12` | 每页数量（最大 50） |
| `category_id` | int | — | 按分类筛选 |
| `tag_id` | int | — | 按标签筛选 |

```
Response: {
  "ok": true,
  "items": [{
    "id": 1,
    "title": "视频标题",
    "storage_path": "videos/xxx.mp4",
    "cover_path": "https://picsum.photos/...",
    "username": "小明爱旅行",
    "avatar_url": "https://api.dicebear.com/...",
    "category_name": "旅行",
    "tags": "日常,城市",
    "likes_count": 42,
    "collects_count": 15,
    "forwards_count": 8,
    "liked_by_me": true,
    "collected_by_me": false,
    "created_at": "2026-05-20 14:30:00"
  }]
}
```

#### GET `/api/videos/<id>` — 视频详情

返回完整视频信息 + 作者信息 + 关注状态 + 转发列表。

#### GET `/api/search` — 搜索

| 参数 | 说明 |
|------|------|
| `q` | 搜索关键词（匹配视频标题和用户名） |

#### POST `/api/upload` — 上传视频

```
Content-Type: multipart/form-data
Fields:  title (文本), category_id (文本), tags (文本, 逗号分隔), file (视频文件), cover (封面图, 可选)
```

#### 互动 API

| 方法 | 路径 | 说明 | 幂等性 |
|------|------|------|--------|
| POST | `/api/videos/<id>/like` | 点赞（已赞则取消） | 是 |
| POST | `/api/videos/<id>/collect` | 收藏（已收藏则取消） | 是 |
| POST | `/api/videos/<id>/forward` | 转发（需 `content` 字段） | 否 |
| POST | `/api/videos/<id>/comment` | 发表评论（需 `content` 字段） | 否 |
| GET | `/api/videos/<id>/comments` | 获取评论列表 | — |
| POST | `/api/videos/<id>/edit` | 编辑视频（仅作者可操作） | — |

### 用户 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/user/<id>` | 用户详情（含关注/粉丝数、是否已关注） |
| POST | `/api/user/<id>/follow` | 关注/取关（幂等） |
| GET | `/api/profile/videos` | 当前用户的视频作品 |
| GET | `/api/profile/liked` | 当前用户点赞过的视频 |
| GET | `/api/profile/collected` | 当前用户收藏过的视频 |

### 其他 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/categories` | 分类列表 |
| GET | `/api/tags` | 标签列表 |
| GET | `/api/friends` | 朋友动态（已关注用户的视频） |
| GET | `/api/messages` | 通知消息列表 |
| GET | `/health` | 健康检查 |

---

## 前端架构

### SPA 路由方案

前端采用无框架的单页应用架构，核心逻辑位于 [static/app.js](static/app.js)：

```
URL 变化 → popstate / click 事件 → renderPage(page) → fetch API → innerHTML 渲染
```

- **客户端路由** — 通过 `history.pushState` + `popstate` 事件实现无刷新页面切换
- **底部导航栏** — 5 个 Tab（首页 / 朋友 / 上传 / 消息 / 我），通过 `data-page` 属性绑定路由
- **状态管理** — Token 和用户信息存储在 `localStorage`，通过 `storage` 对象统一读写
- **API 封装** — 统一的 `api(path, opts)` 函数，自动携带 Authorization Header，统一错误处理

### 样式系统

[static/app.css](static/app.css) 约 1000 行，采用 CSS 自定义属性构建主题：

```css
:root {
  --bg-base:        #08080c;   /* 最深背景 */
  --bg-elevated:    #111116;   /* 抬高背景 */
  --bg-surface:     #18181e;   /* 表面背景 */
  --bg-card:        #1e1e26;   /* 卡片背景 */
  --text-primary:   #f0f0f5;   /* 主文字 */
  --text-secondary: #a0a0b0;   /* 次要文字 */
  --accent:         #ff2e56;   /* 强调色（霓虹红） */
  --accent-glow:    rgba(255, 46, 86, 0.35);
  --gold:           #f5a623;   /* 金色强调 */
  --cyan:           #2dd4bf;   /* 青色强调 */
}
```

设计特点：
- **深色层次** — 4 级背景色构建空间纵深感
- **霓虹强调** — 红/金/青三色点缀，带 glow 发光效果
- **移动端优先** — `max-width: 480px` 居中布局，底部安全区适配
- **交互动效** — 按钮 hover/active 态、卡片悬浮、页面切换过渡

---

## 设计说明

### 鉴权流程

```
注册/登录 → 服务端生成随机 Token → 存入 auth_tokens 表 → 返回客户端
客户端 → localStorage 持久化 Token → 每次请求带 Authorization: Bearer <token>
服务端 → @auth_required 装饰器 → 查 auth_tokens 表校验 → 注入 request.current_user
```

- Token 通过 Python `secrets` 模块生成，256 位随机字符串
- `auth_tokens` 表记录过期时间，登出时物理删除
- 点赞/收藏等操作设计为幂等切换（再次请求即取消）

### 文件上传

- 视频文件通过 `werkzeug.secure_filename` 安全化文件名
- 存储路径格式：`uploads/videos/<uuid>_<original_name>`
- 封面图同理：`uploads/covers/<uuid>_<original_name>`
- Flask 限制单次上传最大 200MB

### 种子数据

`init_db.py` 的 `seed_rich_data()` 函数生成完整的社交关系网：

- 每个用户 4 条视频，随机分配分类和 1-2 个标签
- 每个用户随机关注 3-7 个其他用户
- 每个用户随机点赞 8-20 个视频、收藏 3-10 个视频
- 每个用户随机评论 5-12 个视频
- 自动生成点赞/评论/关注通知
- 视频素材使用 W3C 公开测试视频，封面使用 Picsum 随机图片

---

## 许可证

本项目仅用于学习目的。
