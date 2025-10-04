import pytest
import asyncio
from parser import TagMessage, ParseError, StateManager


class TestTagMessage:
    def test_valid_message(self):
        line = "TAG,fa451f0755d8,197,20240503140059.456"
        msg = TagMessage.parse(line)

        assert msg.tag_id == "fa451f0755d8"
        assert msg.cnt == 197
        assert msg.timestamp == "20240503140059.456"

    def test_invalid_format(self):
        with pytest.raises(ParseError):
            TagMessage.parse("INVALID,DATA")

    def test_invalid_tag_id_length(self):
        with pytest.raises(ParseError):
            TagMessage.parse("TAG,short,197,20240503140059.456")

    def test_invalid_tag_id_chars(self):
        with pytest.raises(ParseError):
            TagMessage.parse("TAG,ZZZZZZZZZZZZ,197,20240503140059.456")

    def test_large_cnt(self):
        line = "TAG,fa451f0755d8,999999999,20240503140059.456"
        msg = TagMessage.parse(line)
        assert msg.cnt == 999999999


@pytest.mark.asyncio
class TestStateManager:
    async def test_first_update(self):
        manager = StateManager()
        msg = TagMessage("fa451f0755d8", 1, "20240503140059.456")

        updated = await manager.update(msg)
        assert updated is True

        state = await manager.get_state("fa451f0755d8")
        assert state['cnt'] == 1

    async def test_sequential_updates(self):
        manager = StateManager()

        for i in range(1, 5):
            msg = TagMessage("fa451f0755d8", i, f"2024050314005{i}.456")
            updated = await manager.update(msg)
            assert updated is True

        state = await manager.get_state("fa451f0755d8")
        assert state['cnt'] == 4

    async def test_duplicate_cnt_rejected(self):
        manager = StateManager()

        msg1 = TagMessage("fa451f0755d8", 10, "20240503140059.456")
        await manager.update(msg1)

        msg2 = TagMessage("fa451f0755d8", 10, "20240503140060.456")
        updated = await manager.update(msg2)

        assert updated is False

    async def test_cnt_reset_detection(self):
        manager = StateManager()

        msg1 = TagMessage("fa451f0755d8", 100, "20240503140059.456")
        await manager.update(msg1)

        msg2 = TagMessage("fa451f0755d8", 5, "20240503140060.456")
        updated = await manager.update(msg2)

        assert updated is False

    async def test_multiple_tags(self):
        manager = StateManager()

        msg1 = TagMessage("ab1234567890", 10, "20240503140059.456")
        msg2 = TagMessage("cd9876543210", 20, "20240503140059.456")

        await manager.update(msg1)
        await manager.update(msg2)

        states = await manager.get_all_states()
        assert len(states) == 2
        assert states["ab1234567890"]['cnt'] == 10
        assert states["cd9876543210"]['cnt'] == 20

    async def test_concurrent_updates(self):
        manager = StateManager()

        async def update_tag(tag_id, start, count):
            for i in range(start, start + count):
                msg = TagMessage(tag_id, i, f"2024050314{i:04d}.456")
                await manager.update(msg)

        await asyncio.gather(
            update_tag("ab1234567890", 1, 50),
            update_tag("cd9876543210", 1, 50),
            update_tag("ef1234567890", 1, 50)
        )

        states = await manager.get_all_states()
        assert len(states) == 3