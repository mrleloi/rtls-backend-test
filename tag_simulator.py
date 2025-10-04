import asyncio
from datetime import datetime
from typing import List, Dict
import random
import config


class TagSimulator:
    def __init__(self, tags: List[Dict], host: str, port: int):
        self.tags = tags
        self.host = host
        self.port = port
        self.counters = {tag['id']: 0 for tag in tags}
        self.writer = None

    def generate_message(self, tag_id: str) -> str:
        self.counters[tag_id] += 1
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S.%f')[:-3]
        return f"TAG,{tag_id},{self.counters[tag_id]},{timestamp}\n"

    async def simulate_handle_message(self, tag_id: str) -> str:
        if random.random() < 0.01:
            self.counters[tag_id] += random.randint(2, 5)

        return self.generate_message(tag_id)

    async def connect(self):
        while True:
            try:
                reader, writer = await asyncio.open_connection(self.host, self.port)
                self.writer = writer
                print(f"Connected to parser at {self.host}:{self.port}")
                return reader, writer
            except (ConnectionRefusedError, OSError):
                print(f"Parser not ready, retrying in 2s...")
                await asyncio.sleep(2)

    async def run(self):
        reader, writer = await self.connect()

        try:
            while True:
                for tag in self.tags:
                    msg = await self.simulate_handle_message(tag['id'])
                    writer.write(msg.encode())
                    await writer.drain()

                jitter = random.uniform(-0.1, 0.1)
                await asyncio.sleep(config.SIMULATOR_INTERVAL + jitter)

        except (KeyboardInterrupt, asyncio.CancelledError):
            print("\nSimulator stopped")
        except Exception as e:
            print(f"Error: {e}")
        finally:
            if writer:
                writer.close()
                await writer.wait_closed()


async def main():
    simulator = TagSimulator(
        tags=config.DEFAULT_TAGS,
        host=config.PARSER_HOST,
        port=config.PARSER_PORT
    )

    print(f"Starting simulator with {len(config.DEFAULT_TAGS)} tags")
    print(f"Sending to {config.PARSER_HOST}:{config.PARSER_PORT}")
    print(f"Interval: {config.SIMULATOR_INTERVAL}s")
    print("-" * 50)

    await simulator.run()


if __name__ == '__main__':
    asyncio.run(main())