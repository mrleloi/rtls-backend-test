import pytest
import asyncio
import os
from db import Database
from parser import StateManager, TagParser

TEST_DB = 'test_integration.db'


@pytest.fixture
async def setup():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

    db = Database(TEST_DB)
    await db.init()

    state_manager = StateManager()
    parser = TagParser(state_manager, db)

    yield db, state_manager, parser

    await db.close()
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


@pytest.mark.asyncio
class TestIntegration:
    async def test_end_to_end_flow(self, setup):
        db, state_manager, parser = setup

        await db.register_tag("fa451f0755d8", "Worker Helmet")

        await parser.process_line("TAG,fa451f0755d8,1,20240503140059.456")
        await parser.process_line("TAG,fa451f0755d8,2,20240503140100.456")
        await parser.process_line("TAG,fa451f0755d8,3,20240503140101.456")

        tag = await db.get_tag("fa451f0755d8")
        assert tag['last_cnt'] == 3

        state = await state_manager.get_state("fa451f0755d8")
        assert state['cnt'] == 3

    async def test_multiple_tags_processing(self, setup):
        db, state_manager, parser = setup

        await db.register_tag("ab1234567890", "Tag A")
        await db.register_tag("cd9876543210", "Tag B")

        messages = [
            "TAG,ab1234567890,1,20240503140059.456",
            "TAG,cd9876543210,1,20240503140059.456",
            "TAG,ab1234567890,2,20240503140100.456",
            "TAG,cd9876543210,2,20240503140100.456",
        ]

        for msg in messages:
            await parser.process_line(msg)

        tag_a = await db.get_tag("ab1234567890")
        tag_b = await db.get_tag("cd9876543210")

        assert tag_a['last_cnt'] == 2
        assert tag_b['last_cnt'] == 2

    async def test_parser_error_handling(self, setup):
        db, state_manager, parser = setup

        await parser.process_line("INVALID,DATA")
        await parser.process_line("TAG,fa451f0755d8,100,20240503140059.456")

        stats = parser.get_stats()
        assert stats['errors'] == 1
        assert stats['total'] == 2
        assert stats['updates'] == 1

    async def test_high_throughput(self, setup):
        db, state_manager, parser = setup

        await db.register_tag("fa451f0755d8", "High Volume Tag")

        for i in range(1, 1001):
            line = f"TAG,fa451f0755d8,{i},202405031400{i % 60:02d}.456"
            await parser.process_line(line)

        tag = await db.get_tag("fa451f0755d8")
        assert tag['last_cnt'] == 1000

        stats = parser.get_stats()
        assert stats['total'] == 1000
        assert stats['errors'] == 0

    async def test_concurrent_tag_updates(self, setup):
        db, state_manager, parser = setup

        for i in range(10):
            tag_id = f"{i:012x}"
            await db.register_tag(tag_id, f"Tag {i}")

        async def process_tag(tag_id, count):
            for i in range(1, count + 1):
                line = f"TAG,{tag_id},{i},202405031400{i % 60:02d}.456"
                await parser.process_line(line)

        tasks = [process_tag(f"{i:012x}", 100) for i in range(10)]
        await asyncio.gather(*tasks)

        stats = parser.get_stats()
        assert stats['total'] == 1000
        assert stats['updates'] == 1000