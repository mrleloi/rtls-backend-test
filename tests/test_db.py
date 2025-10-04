import pytest
import os
import asyncio
from datetime import datetime, timedelta
from db import Database

TEST_DB = 'test_tags.db'


@pytest.fixture
async def db():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    database = Database(TEST_DB)
    await database.init()
    yield database
    await database.close()

    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


@pytest.mark.asyncio
class TestDatabase:
    async def test_register_tag(self, db):
        success = await db.register_tag("fa451f0755d8", "Test Tag")
        assert success is True

        exists = await db.tag_exists("fa451f0755d8")
        assert exists is True

    async def test_duplicate_tag(self, db):
        await db.register_tag("fa451f0755d8", "Test Tag")
        success = await db.register_tag("fa451f0755d8", "Duplicate")

        assert success is False

    async def test_get_tag(self, db):
        await db.register_tag("fa451f0755d8", "Worker Helmet")

        tag = await db.get_tag("fa451f0755d8")
        assert tag is not None
        assert tag['id'] == "fa451f0755d8"
        assert tag['description'] == "Worker Helmet"
        assert tag['last_cnt'] is None

    async def test_get_nonexistent_tag(self, db):
        tag = await db.get_tag("ab0000000000")
        assert tag is None

    async def test_save_log(self, db):
        await db.register_tag("fa451f0755d8", "Test Tag")
        await db.save_log("fa451f0755d8", 100, "20240503140059.456")

        tag = await db.get_tag("fa451f0755d8")
        assert tag['last_cnt'] == 100
        assert tag['last_seen'] == "20240503140059.456"

    async def test_get_all_tags(self, db):
        await db.register_tag("ab1234567890", "Tag A")
        await db.register_tag("cd9876543210", "Tag B")
        await db.register_tag("ef1234567890", "Tag C")

        tags = await db.get_all_tags()
        assert len(tags) == 3

    async def test_cleanup_old_logs(self, db):
        await db.register_tag("fa451f0755d8", "Test Tag")

        old_time = (datetime.now() - timedelta(days=10)).isoformat()

        await db.conn.execute(
            'INSERT INTO tag_logs (tag_id, cnt, timestamp, received_at) VALUES (?, ?, ?, ?)',
            ("fa451f0755d8", 1, "20240101120000.000", old_time)
        )
        await db.conn.commit()

        recent_time = datetime.now().isoformat()
        await db.conn.execute(
            'INSERT INTO tag_logs (tag_id, cnt, timestamp, received_at) VALUES (?, ?, ?, ?)',
            ("fa451f0755d8", 2, "20240503120000.000", recent_time)
        )
        await db.conn.commit()

        deleted = await db.cleanup_old_logs()
        assert deleted >= 1

        cursor = await db.conn.execute('SELECT COUNT(*) FROM tag_logs')
        count = (await cursor.fetchone())[0]
        assert count == 1

    async def test_stats(self, db):
        await db.register_tag("ab1234567890", "Tag A")
        await db.register_tag("cd9876543210", "Tag B")

        now = datetime.now().isoformat()
        await db.save_log("ab1234567890", 10, now)

        stats = await db.get_stats()
        assert stats['total_tags'] == 2
        assert stats['active_tags'] == 1

    async def test_concurrent_writes(self, db):
        await db.register_tag("fa451f0755d8", "Test Tag")

        async def write_logs(start, count):
            for i in range(start, start + count):
                timestamp = f"202405031400{i:02d}.456"
                await db.save_log("fa451f0755d8", i, timestamp)

        await asyncio.gather(
            write_logs(0, 20),
            write_logs(20, 20)
        )

        tag = await db.get_tag("fa451f0755d8")
        assert tag['last_cnt'] >= 0