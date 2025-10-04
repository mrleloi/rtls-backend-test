import os

PARSER_HOST = os.getenv('PARSER_HOST', 'localhost')
PARSER_PORT = int(os.getenv('PARSER_PORT', 9999))

SIMULATOR_INTERVAL = float(os.getenv('SIMULATOR_INTERVAL', 1.0))
SIMULATOR_TAG_COUNT = int(os.getenv('SIMULATOR_TAG_COUNT', 3))

DB_PATH = os.getenv('DB_PATH', 'database/tag_data.db')
DB_RETENTION_DAYS = int(os.getenv('DB_RETENTION_DAYS', 7))

LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

DEFAULT_TAGS = [
    {'id': 'fa451f0755d8', 'name': 'Worker A Helmet'},
    {'id': 'ab123cd456ef', 'name': 'Worker B Badge'},
    {'id': '9f8e7d6c5b4a', 'name': 'Tool Cart Tag'},
]