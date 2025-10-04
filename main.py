import asyncio
import signal
import sys
import logging
from db import Database
from parser import StateManager, TagParser, handle_client
import config

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ParserServer:
    def __init__(self):
        self.db = None
        self.state_manager = None
        self.parser = None
        self.server = None
        self.cleanup_task = None
        self.stats_task = None
        self.running = True

    async def init(self):
        self.db = Database(config.DB_PATH)
        await self.db.init()

        self.state_manager = StateManager()
        self.parser = TagParser(self.state_manager, self.db)

        logger.info("Parser server initialized")

    async def start_server(self):
        async def client_handler(reader, writer):
            await handle_client(reader, writer, self.parser)

        self.server = await asyncio.start_server(
            client_handler,
            config.PARSER_HOST,
            config.PARSER_PORT
        )

        addr = self.server.sockets[0].getsockname()
        logger.info(f"Parser listening on {addr[0]}:{addr[1]}")

    async def periodic_cleanup(self):
        while self.running:
            await asyncio.sleep(3600)

            try:
                deleted = await self.db.cleanup_old_logs()
                if deleted > 0:
                    logger.info(f"Cleanup completed: {deleted} records removed")
            except Exception as e:
                logger.error(f"Cleanup failed: {e}")

    async def periodic_stats(self):
        while self.running:
            await asyncio.sleep(300)

            try:
                stats = self.parser.get_stats()
                db_stats = await self.db.get_stats()

                logger.info(
                    f"Stats - Processed: {stats['total']}, "
                    f"Errors: {stats['errors']}, "
                    f"Active tags: {db_stats['active_tags']}"
                )
            except Exception as e:
                logger.error(f"Stats collection failed: {e}")

    async def run(self):
        await self.init()
        await self.start_server()

        self.cleanup_task = asyncio.create_task(self.periodic_cleanup())
        self.stats_task = asyncio.create_task(self.periodic_stats())

        try:
            async with self.server:
                await self.server.serve_forever()
        except asyncio.CancelledError:
            logger.info("Server shutdown requested")
        finally:
            await self.shutdown()

    async def shutdown(self):
        self.running = False

        for task in [self.cleanup_task, self.stats_task]:
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        if self.server:
            self.server.close()
            await self.server.wait_closed()

        if self.db:
            await self.db.close()

        logger.info("Parser server stopped")


def setup_signal_handlers(server):
    if sys.platform == 'win32':
        return

    loop = asyncio.get_running_loop()

    def signal_handler():
        logger.info("Received shutdown signal")
        asyncio.create_task(server.shutdown())

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, signal_handler)


async def main():
    server = ParserServer()
    setup_signal_handlers(server)

    try:
        await server.run()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        await server.shutdown()


if __name__ == '__main__':
    print("=" * 60)
    print("RTLS Tag Parser Server")
    print("=" * 60)
    print(f"Listening on: {config.PARSER_HOST}:{config.PARSER_PORT}")
    print(f"Database: {config.DB_PATH}")
    print(f"Retention: {config.DB_RETENTION_DAYS} days")
    print("-" * 60)

    asyncio.run(main())