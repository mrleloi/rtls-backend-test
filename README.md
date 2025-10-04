# RTLS BACKEND TEST SUBMISSION

Backend implementation for real-time location system (RTLS) tag processing on edge devices.

## Project Structure

```
rtls-backend-test/
├── main.py              # Parser server entry point
├── parser.py            # Tag message parsing and state management
├── api.py               # REST API (FastAPI)
├── db.py                # SQLite operations
├── tag_simulator.py     # Tag simulator
├── config.py            # Configuration
├── requirements.txt     # Dependencies
├── database/            # Database file store
├── tests/               # Test suite
│   ├── test_parser.py
│   ├── test_db.py
│   ├── test_api.py
│   └── test_integration.py
├── MEMORY_ANALYSIS.md   # Exercise 3 analysis
└── README.md
```

---

## Quick Demo

```bash
# Automated demo script
chmod +x demo.sh
./demo.sh
```

This will:
1. Start parser server
2. Start API server
3. Start simulator
4. Register all tags
5. Display real-time updates
6. Show API query results

Press Ctrl+C to stop all services.

---

## Environment Setup and Execution

### Requirements
- Ubuntu 20.04+
- Python 3.9+

### Installation

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Execution

**1. Start Parser Server**
```bash
python main.py
```

**2. Start Tag Simulator (in new terminal)**
```bash
source venv/bin/activate
python tag_simulator.py
```

**3. Start API Server (in new terminal)**
```bash
source venv/bin/activate
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

---

## Tag Simulation Method

### Implementation Approach

The simulator uses **TCP socket communication** to send tag data to the parser server, emulating real sensor behavior.

**Architecture:**
```
Simulator (Client) ──TCP Socket──> Parser (Server:9999)
```

**Data Format:**
```
TAG,<tag_id>,<cnt>,<timestamp>
Example: TAG,fa451f0755d8,197,20240503140059.456
```

### Simulation Design keynotes

**1. Timing Jitter**
```python
jitter = random.uniform(-0.1, 0.1)
await asyncio.sleep(interval + jitter)
```
- Base interval: 1 second/tag
- Random jitter: ±100ms
- Simulates RF transmission variance

**2. Packet Loss Simulation**
```python
if random.random() < 0.01:
    self.counters[tag_id] += random.randint(2, 5)
```
- 1% chance of CNT gap
- Tests parser's packet loss detection
- Validates gap logging functionality

**3. Multiple Concurrent Tags**
- 3 default tags transmitting simultaneously
- Interleaved messages
- Tests concurrent state management

**4. Connection Handling**
- Auto-reconnect with retry logic
- Simulates sensor disconnection/reconnection
- Tests parser robustness

### Tag Configuration

Default tags (configurable in `config.py`):
```python
DEFAULT_TAGS = [
    {'id': 'fa451f0755d8', 'name': 'Worker A Helmet'},
    {'id': 'ab123cd456ef', 'name': 'Worker B Badge'},
    {'id': '9f8e7d6c5b4a', 'name': 'Tool Cart Tag'},
]
```

---

## API Testing Method

### Test Approach

Testing performed using **curl** commands for manual verification and **pytest** for automated testing.

### Manual Testing with curl

**Register Tags:**
```bash
curl -X POST http://localhost:8000/tags \
  -H "Content-Type: application/json" \
  -d '{"id": "fa451f0755d8", "description": "Helmet Tag for worker A"}'

curl -X POST http://localhost:8000/tags \
  -H "Content-Type: application/json" \
  -d '{"id": "ab123cd456ef", "description": "Badge Tag for worker B"}'

curl -X POST http://localhost:8000/tags \
  -H "Content-Type: application/json" \
  -d '{"id": "9f8e7d6c5b4a", "description": "Tool Cart Tag"}'
```

**Query All Tags:**
```bash
curl http://localhost:8000/tags | python3 -m json.tool
```

**Query Single Tag:**
```bash
curl http://localhost:8000/tag/fa451f0755d8 | python3 -m json.tool
```

**Health Check:**
```bash
curl http://localhost:8000/health | python3 -m json.tool
```

### Test Scenarios Covered

**1. Registration Validation**
- Valid tag ID format (12-char hex)
- Invalid format rejection (400 error)
- Duplicate registration (409 conflict)

**2. State Updates**
- Verify `last_cnt` updates after simulator sends data
- Check `last_seen` timestamp accuracy
- Confirm only registered tags have state

**3. Health Monitoring**
- Component status (database, API)
- Metrics accuracy (total_tags, active_tags)
- Uptime calculation

**4. Error Handling**
- Non-existent tag query (404)
- Invalid tag ID format (400)
- Malformed request body (422)

### Automated Testing

**Run test suite:**
```bash
pip install pytest pytest-asyncio httpx
pytest tests/ -v
```

**Test coverage:**
```
tests/test_parser.py ............ [Unit tests: parsing, state management]
tests/test_db.py ................ [Database operations, retention]
tests/test_api.py ............... [API endpoints, validation]
tests/test_integration.py ....... [End-to-end flows, concurrency]

34 tests total
```

**Key test cases:**
- CNT overflow handling
- CNT reset detection (device reboot)
- Concurrent tag updates (race conditions)
- Packet loss gap detection
- High throughput (1000+ messages)
- Database cleanup and retention

---

## SQLite Database (Optional Exercise)

**Schema:**
```sql
CREATE TABLE tags (
    id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    last_cnt INTEGER,
    last_seen TEXT
);

CREATE TABLE tag_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_id TEXT NOT NULL,
    cnt INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    received_at TEXT NOT NULL
);
```

**Features:**
- WAL mode for concurrent access
- Automatic log retention (7 days default)
- Indexed queries for performance
- Batch writes for efficiency

**Database file:** `database/tag_data.db`

---

## Configuration

Environment variables (optional, defaults provided):
```bash
PARSER_HOST=localhost
PARSER_PORT=9999
DB_PATH=database/tag_data.db
DB_RETENTION_DAYS=7
LOG_LEVEL=INFO
```

---

## Memory Analysis (Exercise 3)

See `MEMORY_ANALYSIS.md` for detailed analysis of the provided code snippet and optimization solutions.

**Key issues identified:**
1. Unbounded memory growth → OOM on edge devices
2. No thread safety → Race conditions
3. No persistence → Data loss on crash
4. Inefficient lookup → O(n) complexity

**Solutions implemented:**
- Dictionary-based state: O(tags) memory
- Asyncio locks for thread safety
- SQLite persistence with retention
- O(1) indexed access

---

## Design Decisions Key Notes

**1. TCP Socket Communication**

**2. Async/Await for High-throughput**

**3. State Management**
- In-memory dictionary: O(tags) not O(events)
- Thread-safe with asyncio.Lock

**4. SQLite with WAL Mode**
- WAL: Concurrent reads during writes
- Auto retention: 7 days default

---
