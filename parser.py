import asyncio
import re
from datetime import datetime
from typing import Optional, Dict
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

TAG_PATTERN = re.compile(r'^TAG,([a-f0-9]{12}),(\d+),(\d{14}\.\d{3})$')


class ParseError(Exception):
    pass


class TagMessage:
    def __init__(self, tag_id: str, cnt: int, timestamp: str):
        self.tag_id = tag_id
        self.cnt = cnt
        self.timestamp = timestamp
        self.received_at = datetime.now()

    @classmethod
    def parse(cls, line: str) -> 'TagMessage':
        match = TAG_PATTERN.match(line.strip())
        if not match:
            raise ParseError(f"Invalid format: {line}")

        tag_id, cnt, timestamp = match.groups()
        return cls(tag_id, int(cnt), timestamp)


class StateManager:
    def __init__(self):
        self._states: Dict[str, Dict] = {}
        self._lock = asyncio.Lock()

    async def update(self, msg: TagMessage) -> bool:
        async with self._lock:
            old_state = self._states.get(msg.tag_id)

            if old_state:
                if msg.cnt <= old_state['cnt']:
                    if msg.cnt < old_state['cnt']:
                        logger.warning(f"CNT reset detected: {msg.tag_id} ({old_state['cnt']} -> {msg.cnt})")
                    return False

                gap = msg.cnt - old_state['cnt']
                if gap > 1:
                    logger.warning(f"Packet loss detected: {msg.tag_id} (gap: {gap - 1})")

            self._states[msg.tag_id] = {
                'cnt': msg.cnt,
                'timestamp': msg.timestamp,
                'last_update': msg.received_at
            }

            logger.info(f"Tag updated: {msg.tag_id} cnt={msg.cnt}")
            return True

    async def get_state(self, tag_id: str) -> Optional[Dict]:
        async with self._lock:
            return self._states.get(tag_id)

    async def get_all_states(self) -> Dict[str, Dict]:
        async with self._lock:
            return self._states.copy()


class TagParser:
    def __init__(self, state_manager: StateManager, db=None):
        self.state_manager = state_manager
        self.db = db
        self.stats = {'total': 0, 'errors': 0, 'updates': 0}

    async def process_line(self, line: str):
        self.stats['total'] += 1
        try:
            msg = TagMessage.parse(line)

            updated = await self.state_manager.update(msg)
            if updated:
                self.stats['updates'] += 1

                if self.db:
                    await self.db.save_log(msg.tag_id, msg.cnt, msg.timestamp)

        except ParseError as e:
            self.stats['errors'] += 1
            logger.error(f"Parse error: {e}")
        except Exception as e:
            self.stats['errors'] += 1
            logger.error(f"Processing error: {e}")

    def get_stats(self) -> Dict:
        return self.stats.copy()


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, parser: TagParser):
    addr = writer.get_extra_info('peername')
    logger.info(f"Client connected: {addr}")

    buffer = ""

    try:
        while True:
            data = await reader.read(1024)
            if not data:
                break

            buffer += data.decode('utf-8', errors='ignore')

            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                if line.strip():
                    await parser.process_line(line)

    except Exception as e:
        logger.error(f"Connection error: {e}")
    finally:
        writer.close()
        await writer.wait_closed()
        logger.info(f"Client disconnected: {addr}")