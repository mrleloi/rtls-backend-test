import aiosqlite
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict
import config

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.conn: Optional[aiosqlite.Connection] = None

    async def init(self):
        self.conn = await aiosqlite.connect(self.db_path)

        await self.conn.execute('PRAGMA journal_mode=WAL')
        await self.conn.execute('PRAGMA synchronous=NORMAL')
        await self.conn.execute('PRAGMA cache_size=-32000')
        await self.conn.execute('PRAGMA temp_store=MEMORY')

        await self._create_tables()
        logger.info(f"Database initialized: {self.db_path}")

    async def _create_tables(self):
        await self.conn.execute('''
            CREATE TABLE IF NOT EXISTS tags (
                id TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_cnt INTEGER,
                last_seen TEXT
            )
        ''')

        await self.conn.execute('''
            CREATE TABLE IF NOT EXISTS tag_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tag_id TEXT NOT NULL,
                cnt INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                received_at TEXT NOT NULL,
                FOREIGN KEY (tag_id) REFERENCES tags(id)
            )
        ''')

        await self.conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_tag_logs_tag_time 
            ON tag_logs(tag_id, timestamp DESC)
        ''')

        await self.conn.execute('''
            CREATE INDEX IF NOT EXISTS idx_tags_last_seen 
            ON tags(last_seen DESC)
        ''')

        await self.conn.commit()

    async def register_tag(self, tag_id: str, description: str) -> bool:
        try:
            await self.conn.execute(
                'INSERT INTO tags (id, description, created_at) VALUES (?, ?, ?)',
                (tag_id, description, datetime.now().isoformat())
            )
            await self.conn.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

    async def tag_exists(self, tag_id: str) -> bool:
        cursor = await self.conn.execute(
            'SELECT 1 FROM tags WHERE id = ?',
            (tag_id,)
        )
        result = await cursor.fetchone()
        return result is not None

    async def get_tag(self, tag_id: str) -> Optional[Dict]:
        cursor = await self.conn.execute(
            'SELECT id, description, last_cnt, last_seen FROM tags WHERE id = ?',
            (tag_id,)
        )
        row = await cursor.fetchone()

        if row:
            return {
                'id': row[0],
                'description': row[1],
                'last_cnt': row[2],
                'last_seen': row[3]
            }
        return None

    async def get_all_tags(self) -> List[Dict]:
        cursor = await self.conn.execute(
            'SELECT id, description, last_cnt, last_seen FROM tags ORDER BY id'
        )
        rows = await cursor.fetchall()

        return [
            {
                'id': row[0],
                'description': row[1],
                'last_cnt': row[2],
                'last_seen': row[3]
            }
            for row in rows
        ]

    async def save_log(self, tag_id: str, cnt: int, timestamp: str):
        try:
            await self.conn.execute(
                'INSERT INTO tag_logs (tag_id, cnt, timestamp, received_at) VALUES (?, ?, ?, ?)',
                (tag_id, cnt, timestamp, datetime.now().isoformat())
            )

            await self.conn.execute(
                '''UPDATE tags 
                   SET last_cnt = ?, last_seen = ? 
                   WHERE id = ?''',
                (cnt, timestamp, tag_id)
            )

            await self.conn.commit()
        except Exception as e:
            logger.error(f"Failed to save log: {e}")

    async def cleanup_old_logs(self):
        cutoff = datetime.now() - timedelta(days=config.DB_RETENTION_DAYS)

        cursor = await self.conn.execute(
            'DELETE FROM tag_logs WHERE received_at < ?',
            (cutoff.isoformat(),)
        )
        await self.conn.commit()

        deleted = cursor.rowcount
        if deleted > 0:
            logger.info(f"Cleaned up {deleted} old log entries")

            if deleted > 1000:
                await self.conn.execute('VACUUM')

        return deleted

    async def get_stats(self) -> Dict:
        cursor = await self.conn.execute('SELECT COUNT(*) FROM tags')
        tag_count = (await cursor.fetchone())[0]

        cursor = await self.conn.execute('SELECT COUNT(*) FROM tag_logs')
        log_count = (await cursor.fetchone())[0]

        five_min_ago = (datetime.now() - timedelta(minutes=5)).isoformat()
        cursor = await self.conn.execute(
            'SELECT COUNT(*) FROM tags WHERE last_seen > ?',
            (five_min_ago,)
        )
        active_count = (await cursor.fetchone())[0]

        return {
            'total_tags': tag_count,
            'active_tags': active_count,
            'total_logs': log_count
        }

    async def close(self):
        if self.conn:
            await self.conn.close()
            logger.info("Database connection closed")