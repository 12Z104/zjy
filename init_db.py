import pymysql
import random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '123456',
    'charset': 'utf8mb4',
    'cursorclass': pymysql.cursors.DictCursor
}

DB_NAME = 'short_video_platform'

# Publicly available sample videos (W3C media - accessible globally including China)
SAMPLE_VIDEOS = [
    'https://media.w3.org/2010/05/sintel/trailer.mp4',
    'https://media.w3.org/2010/05/bunny/trailer.mp4',
]

# DiceBear avatars — consistent per seed
def avatar_url(seed):
    return f'https://api.dicebear.com/8.x/avataaars/svg?seed={seed}'

# Picsum cover images
def cover_url(n):
    return f'https://picsum.photos/640/360?random={n}'


def get_conn():
    return pymysql.connect(**DB_CONFIG)


def execute(sql, params=None):
    conn = get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params or ())
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def query_all(sql, params=None):
    conn = get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params or ())
            return cursor.fetchall()
    finally:
        conn.close()


def create_database():
    conn = get_conn()
    try:
        with conn.cursor() as cursor:
            cursor.execute(f'CREATE DATABASE IF NOT EXISTS {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci')
        conn.commit()
    finally:
        conn.close()


def create_tables():
    conn = pymysql.connect(**DB_CONFIG, database=DB_NAME)
    try:
        with conn.cursor() as cursor:
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    username VARCHAR(50) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    avatar_url VARCHAR(255),
                    created_at DATETIME NOT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS categories (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    name VARCHAR(50) NOT NULL UNIQUE,
                    created_at DATETIME NOT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS tags (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    name VARCHAR(50) NOT NULL UNIQUE,
                    created_at DATETIME NOT NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS follows (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    follower_id BIGINT NOT NULL,
                    followee_id BIGINT NOT NULL,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (follower_id) REFERENCES users(id),
                    FOREIGN KEY (followee_id) REFERENCES users(id),
                    UNIQUE KEY uq_follow (follower_id, followee_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS videos (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    title VARCHAR(120) NOT NULL,
                    storage_path VARCHAR(255) NOT NULL,
                    cover_path VARCHAR(255) NOT NULL,
                    is_public TINYINT NOT NULL DEFAULT 1,
                    category_id BIGINT NOT NULL,
                    likes_count INT NOT NULL DEFAULT 0,
                    collects_count INT NOT NULL DEFAULT 0,
                    forwards_count INT NOT NULL DEFAULT 0,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (category_id) REFERENCES categories(id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS video_tag (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    video_id BIGINT NOT NULL,
                    tag_id BIGINT NOT NULL,
                    FOREIGN KEY (video_id) REFERENCES videos(id),
                    FOREIGN KEY (tag_id) REFERENCES tags(id),
                    UNIQUE KEY uq_video_tag (video_id, tag_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS likes (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    video_id BIGINT NOT NULL,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (video_id) REFERENCES videos(id),
                    UNIQUE KEY uq_like (user_id, video_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS collects (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    video_id BIGINT NOT NULL,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (video_id) REFERENCES videos(id),
                    UNIQUE KEY uq_collect (user_id, video_id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS forwards (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    original_video_id BIGINT NOT NULL,
                    forward_content VARCHAR(300) NOT NULL,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (original_video_id) REFERENCES videos(id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS comments (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    video_id BIGINT NOT NULL,
                    comment_content VARCHAR(500) NOT NULL,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    FOREIGN KEY (video_id) REFERENCES videos(id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS notifications (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    recipient_id BIGINT NOT NULL,
                    sender_id BIGINT NOT NULL,
                    type ENUM('like', 'comment', 'follow', 'forward') NOT NULL,
                    video_id BIGINT,
                    comment_id BIGINT,
                    message VARCHAR(255) NOT NULL,
                    is_read TINYINT NOT NULL DEFAULT 0,
                    created_at DATETIME NOT NULL,
                    FOREIGN KEY (recipient_id) REFERENCES users(id),
                    FOREIGN KEY (sender_id) REFERENCES users(id),
                    FOREIGN KEY (video_id) REFERENCES videos(id),
                    FOREIGN KEY (comment_id) REFERENCES comments(id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS auth_tokens (
                    id BIGINT PRIMARY KEY AUTO_INCREMENT,
                    user_id BIGINT NOT NULL,
                    token VARCHAR(255) NOT NULL UNIQUE,
                    expires_at DATETIME NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            ''')
        conn.commit()
    finally:
        conn.close()


def seed_rich_data():
    """Generate rich seed data: users, videos, follows, likes, comments, notifications."""
    conn = pymysql.connect(**DB_CONFIG, database=DB_NAME)
    try:
        with conn.cursor() as cursor:
            now = datetime.utcnow()

            # === Categories ===
            cursor.execute('SELECT COUNT(*) AS cnt FROM categories')
            if cursor.fetchone()['cnt'] == 0:
                cursor.executemany(
                    'INSERT INTO categories(name, created_at) VALUES (%s, %s)',
                    [('搞笑', now), ('旅行', now), ('美食', now), ('音乐', now), ('科技', now)]
                )

            # === Tags ===
            cursor.execute('SELECT COUNT(*) AS cnt FROM tags')
            if cursor.fetchone()['cnt'] == 0:
                cursor.executemany(
                    'INSERT INTO tags(name, created_at) VALUES (%s, %s)',
                    [('日常', now), ('城市', now), ('教程', now), ('创意', now), ('挑战', now)]
                )
            conn.commit()

            # === Users ===
            cursor.execute('SELECT COUNT(*) AS cnt FROM users')
            if cursor.fetchone()['cnt'] > 0:
                print('数据库已有用户数据，跳过种子数据生成')
                return

            usernames = [
                '小明爱旅行', '吃货小红', '音乐达人阿杰', '科技控老张', '搞笑大王',
                '舞蹈小仙女', '摄影爱好者', '宠物博主阿花', '健身教练Leo', '美妆博主CC'
            ]
            password_hash = generate_password_hash('123456')
            user_ids = []
            for i, name in enumerate(usernames):
                cursor.execute(
                    'INSERT INTO users(username, password_hash, avatar_url, created_at) VALUES (%s, %s, %s, %s)',
                    (name, password_hash, avatar_url(name), now - timedelta(days=random.randint(1, 120)))
                )
                user_ids.append(cursor.lastrowid)
            conn.commit()

            # === Videos (3-4 per user) ===
            video_titles = [
                # 小明爱旅行
                ['云南大理三日游攻略', '说走就走的西藏之旅', '海边日落太美了', '古城丽江慢生活'],
                # 吃货小红
                ['打卡网红火锅店', '家庭版红烧肉教程', '深夜放毒：烧烤合集', '夏日必备冰粉教程'],
                # 音乐达人阿杰
                ['吉他弹唱《晴天》', '原创歌曲首秀来啦', '钢琴即兴演奏', '街头卖唱挑战'],
                # 科技控老张
                ['iPhone 20 开箱体验', '程序员的一百种崩溃瞬间', 'AI 绘画到底有多强', '我的智能家居改造'],
                # 搞笑大王
                ['办公室沙雕日常', '整蛊同事合集', '猫咪搞笑合集 笑到肚子疼', '配音搞笑名场面'],
                # 舞蹈小仙女
                ['舞蹈室日常基本功训练', '街舞教学入门第一课', 'K-pop 翻跳 Blackpink', '古典舞《采薇》'],
                # 摄影爱好者
                ['教你拍出好看的日出', '城市夜景摄影技巧', '人像摄影构图分享', '手机也能拍大片'],
                # 宠物博主阿花
                ['我家猫咪的迷惑行为', '狗狗第一次去海边', '仓鼠跑轮大赛', '养宠好物推荐'],
                # 健身教练Leo
                ['五分钟腹肌训练', '新手健身房指南', '减脂餐搭配分享', '居家徒手训练计划'],
                # 美妆博主CC
                ['日常通勤妆教程', '口红试色合集', '夏日不脱妆秘籍', '新手化妆必备单品']
            ]

            video_ids = []
            for i, uid in enumerate(user_ids):
                titles = video_titles[i]
                for j, title in enumerate(titles):
                    cursor.execute(
                        '''INSERT INTO videos(user_id, title, storage_path, cover_path, is_public, category_id, likes_count, collects_count, forwards_count, created_at)
                           VALUES (%s, %s, %s, %s, 1, %s, 0, 0, 0, %s)''',
                        (uid, title,
                         SAMPLE_VIDEOS[(i * 4 + j) % len(SAMPLE_VIDEOS)],
                         cover_url(i * 10 + j),
                         random.randint(1, 5),
                         now - timedelta(days=random.randint(1, 90), hours=random.randint(0, 23)))
                    )
                    vid = cursor.lastrowid
                    video_ids.append(vid)
                    # Attach 1-2 random tags
                    tag_count = random.randint(1, 2)
                    chosen = random.sample(range(1, 6), tag_count)
                    for tid in chosen:
                        cursor.execute('INSERT INTO video_tag(video_id, tag_id) VALUES (%s, %s)', (vid, tid))
            conn.commit()

            # === Follows (each user follows 3-7 others) ===
            for follower_id in user_ids:
                candidates = [u for u in user_ids if u != follower_id]
                follow_count = random.randint(3, min(7, len(candidates)))
                for followee_id in random.sample(candidates, follow_count):
                    try:
                        cursor.execute(
                            'INSERT INTO follows(follower_id, followee_id, created_at) VALUES (%s, %s, %s)',
                            (follower_id, followee_id, now - timedelta(days=random.randint(1, 60)))
                        )
                    except Exception:
                        pass  # Duplicate, skip
            conn.commit()

            # === Likes (each user likes 8-20 random videos) ===
            for uid in user_ids:
                candidates = [v for v in video_ids if not _is_own_video(cursor, v, uid)]
                like_count = random.randint(8, min(20, len(candidates)))
                for vid in random.sample(candidates, like_count):
                    try:
                        cursor.execute(
                            'INSERT INTO likes(user_id, video_id, created_at) VALUES (%s, %s, %s)',
                            (uid, vid, now - timedelta(days=random.randint(1, 30)))
                        )
                        cursor.execute('UPDATE videos SET likes_count = likes_count + 1 WHERE id = %s', (vid,))
                    except Exception:
                        pass
            conn.commit()

            # === Collects (each user collects 3-10 random videos) ===
            for uid in user_ids:
                candidates = [v for v in video_ids if not _is_own_video(cursor, v, uid)]
                collect_count = random.randint(3, min(10, len(candidates)))
                for vid in random.sample(candidates, collect_count):
                    try:
                        cursor.execute(
                            'INSERT INTO collects(user_id, video_id, created_at) VALUES (%s, %s, %s)',
                            (uid, vid, now - timedelta(days=random.randint(1, 30)))
                        )
                        cursor.execute('UPDATE videos SET collects_count = collects_count + 1 WHERE id = %s', (vid,))
                    except Exception:
                        pass
            conn.commit()

            # === Comments (each user comments on 5-12 videos) ===
            comment_texts = [
                '太棒了！', '学到了学到了', '哈哈哈哈笑死', '这个真不错', '已三连',
                '支持博主！', '好厉害', '羡慕了', '66666', '下次试试',
                '做得真好', '干货满满', '很喜欢这个风格', '加油加油', '点赞了',
                '好美！', '绝绝子', '爱了爱了', '太有创意了', '忍不住收藏了',
                '每天都来看', '博主更新好快', '这个系列太赞了', '学到了新知识', '爆笑如雷',
            ]
            all_comment_ids = []
            for uid in user_ids:
                candidates = [v for v in video_ids if not _is_own_video(cursor, v, uid)]
                comment_count = random.randint(5, min(12, len(candidates)))
                for vid in random.sample(candidates, comment_count):
                    cursor.execute(
                        'INSERT INTO comments(user_id, video_id, comment_content, created_at) VALUES (%s, %s, %s, %s)',
                        (uid, vid, random.choice(comment_texts),
                         now - timedelta(days=random.randint(1, 20), hours=random.randint(0, 23)))
                    )
                    all_comment_ids.append(cursor.lastrowid)
            conn.commit()

            # === Notifications ===
            # Like notifications
            for uid in user_ids:
                liked_videos = _get_liked_video_ids(cursor, uid)
                for vid in liked_videos[:5]:
                    liker_ids = _get_likers_for_video(cursor, vid, uid)
                    for liker_id in liker_ids[:3]:
                        cursor.execute(
                            '''INSERT INTO notifications(recipient_id, sender_id, type, video_id, message, is_read, created_at)
                               VALUES (%s, %s, 'like', %s, %s, %s, %s)''',
                            (uid, liker_id, vid, '赞了你的视频', random.randint(0, 1),
                             now - timedelta(days=random.randint(1, 10)))
                        )

            # Comment notifications
            for uid in user_ids:
                commented_videos = _get_commented_video_ids_for_owner(cursor, uid)
                for vid in commented_videos[:3]:
                    commenters = _get_commenters_for_video(cursor, vid, uid)
                    for commenter_id in commenters[:2]:
                        cursor.execute(
                            '''INSERT INTO notifications(recipient_id, sender_id, type, video_id, message, is_read, created_at)
                               VALUES (%s, %s, 'comment', %s, %s, %s, %s)''',
                            (uid, commenter_id, vid, '评论了你的视频', random.randint(0, 1),
                             now - timedelta(days=random.randint(1, 10)))
                        )

            # Follow notifications
            for followee_id in user_ids:
                follower_ids = _get_follower_ids(cursor, followee_id)
                for follower_id in follower_ids[:5]:
                    cursor.execute(
                        '''INSERT INTO notifications(recipient_id, sender_id, type, video_id, message, is_read, created_at)
                           VALUES (%s, %s, 'follow', NULL, %s, %s, %s)''',
                        (followee_id, follower_id, '关注了你', random.randint(0, 1),
                         now - timedelta(days=random.randint(1, 20)))
                    )
            conn.commit()

            print(f'种子数据生成完成：{len(user_ids)} 个用户，{len(video_ids)} 条视频')
            print('测试账号密码统一为：123456')

    finally:
        conn.close()


def _is_own_video(cursor, video_id, user_id):
    cursor.execute('SELECT user_id FROM videos WHERE id = %s', (video_id,))
    row = cursor.fetchone()
    return row and row['user_id'] == user_id


def _get_liked_video_ids(cursor, owner_id):
    cursor.execute('''
        SELECT DISTINCT v.id FROM videos v
        JOIN likes l ON l.video_id = v.id
        WHERE v.user_id = %s
    ''', (owner_id,))
    return [r['id'] for r in cursor.fetchall()]


def _get_likers_for_video(cursor, video_id, exclude_id):
    cursor.execute('''
        SELECT user_id FROM likes WHERE video_id = %s AND user_id != %s LIMIT 5
    ''', (video_id, exclude_id))
    return [r['user_id'] for r in cursor.fetchall()]


def _get_commented_video_ids_for_owner(cursor, owner_id):
    cursor.execute('''
        SELECT DISTINCT v.id FROM videos v
        JOIN comments c ON c.video_id = v.id
        WHERE v.user_id = %s
    ''', (owner_id,))
    return [r['id'] for r in cursor.fetchall()]


def _get_commenters_for_video(cursor, video_id, exclude_id):
    cursor.execute('''
        SELECT user_id FROM comments WHERE video_id = %s AND user_id != %s LIMIT 5
    ''', (video_id, exclude_id))
    return [r['user_id'] for r in cursor.fetchall()]


def _get_follower_ids(cursor, followee_id):
    cursor.execute('''
        SELECT follower_id FROM follows WHERE followee_id = %s LIMIT 8
    ''', (followee_id,))
    return [r['follower_id'] for r in cursor.fetchall()]


if __name__ == '__main__':
    create_database()
    create_tables()
    seed_rich_data()
    print('数据库初始化完成：', DB_NAME)
