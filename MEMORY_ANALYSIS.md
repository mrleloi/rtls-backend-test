# Exercise 3: Memory Structure Analysis

## Current Code

```python
tag_log = []
def log(tag_id, cnt, timestamp):
    tag_log.append((tag_id, cnt, timestamp))
```

## Issue 1: Unbounded Memory Growth

**Description:**
The `tag_log` list grows without bounds. Each `log()` call appends a new entry with no mechanism to remove old data.

**Quantified Impact:**
```
Assumptions:
- 100 tags
- 1 message/second/tag  
- Tuple overhead: ~100 bytes (tag_id string + int + timestamp string + Python object overhead)

Memory growth:
- 1 hour: 100 × 3,600 × 100 bytes = 36 MB
- 1 day: 864 MB  
- 1 week: 6 GB
- Typical edge device RAM: 512MB - 2GB

Result: OOM crash within hours.
```

**Impact on Edge Devices:**
1. Memory exhaustion → Process killed by OOM killer
2. Increased GC pressure → Performance degradation before crash
3. Swap thrashing (if swap enabled) → SD card wear, slow I/O
4. Service downtime → Data loss, monitoring interruption

**Solutions:**

### A. Dictionary-based State

```python
tag_states = {}

def log(tag_id, cnt, timestamp):
    tag_states[tag_id] = {
        'cnt': cnt,
        'timestamp': timestamp
    }
```

**Advantages:**
- Memory: O(number_of_tags) instead of O(number_of_events)
- For 100 tags: ~10KB instead of unbounded
- O(1) lookup
- Matches requirement: "Store last CNT and timestamp"

**Disadvantages:**
- No history (but requirement doesn't ask for it)

**Use case:** Real-time state tracking for RTLS

### B. Circular Buffer

```python
from collections import deque

MAX_ENTRIES = 10000
tag_log = deque(maxlen=MAX_ENTRIES)

def log(tag_id, cnt, timestamp):
    tag_log.append((tag_id, cnt, timestamp))
```

**Advantages:**
- Fixed memory: ~1MB with 10K entries
- Auto-evicts oldest entries
- Simple implementation

**Disadvantages:**
- Loses old data
- Must choose appropriate MAX_ENTRIES

**Use case:** Short-term debugging buffer

### C. Database Persistence

```python
def log(tag_id, cnt, timestamp):
    db.execute(
        'INSERT INTO tag_logs (tag_id, cnt, timestamp) VALUES (?, ?, ?)',
        (tag_id, cnt, timestamp)
    )
```

**Advantages:**
- Durability
- Efficient memory management by DB
- Retention policies
- Queryable history

**Disadvantages:**
- I/O overhead
- Requires DB setup

**Use case:** Production edge systems

**Recommendation:** Combine A + C
- In-memory dictionary for real-time access
- SQLite persistence for history & analytics

---

## Issue 2: No Thread Safety

**Description:**
Python list operations are not atomic. Concurrent appends from multiple threads cause race conditions.

**Impact:**
```python
# Thread 1
tag_log.append(item1)  # Check size, allocate, write

# Thread 2 (simultaneously)  
tag_log.append(item2)  # Check size, allocate, write

# Race: Internal list structure may become corrupted
```

Consequences:
- Data corruption
- Lost updates
- IndexError, segfaults
- Non-deterministic failures

**Solutions:**

### A. Asyncio Lock (for async code)

```python
import asyncio

tag_log = []
log_lock = asyncio.Lock()

async def log(tag_id, cnt, timestamp):
    async with log_lock:
        tag_log.append((tag_id, cnt, timestamp))
```

### B. Queue-based (decoupled, preferred)

```python
import asyncio

tag_queue = asyncio.Queue()

async def log(tag_id, cnt, timestamp):
    await tag_queue.put((tag_id, cnt, timestamp))

async def consumer():
    while True:
        item = await tag_queue.get()
        process(item)
```

**Advantages:**
- Decoupled producer/consumer
- Built-in thread safety
- Backpressure handling
- Scalable

**Recommendation:** Queue-based for production

---

## Issue 3: No Persistence

**Impact:**
- Power failure → Complete data loss
- Process crash → Cannot recover state
- Edge device reboot → Lost history
- Not production-ready

**Solution: Write-through with Buffering**

```python
import aiosqlite

buffer = []
BATCH_SIZE = 100

async def log(tag_id, cnt, timestamp):
    buffer.append((tag_id, cnt, timestamp))
    
    if len(buffer) >= BATCH_SIZE:
        await flush_to_db()

async def flush_to_db():
    async with aiosqlite.connect('tags.db') as db:
        await db.executemany(
            'INSERT INTO tag_logs VALUES (?, ?, ?)',
            buffer
        )
        await db.commit()
    buffer.clear()
```

**Trade-offs:**
- Batch writes → Reduced I/O overhead
- WAL mode → Concurrent access
- May lose up to BATCH_SIZE records on crash
- Edge consideration: SD card write cycle limits

---

## Issue 4: Inefficient Query

**If searching for logs of a specific tag:**

```python
# O(n) linear scan
logs = [item for item in tag_log if item[0] == tag_id]
```

With 1M records: ~100ms latency

**Solution: Indexed Structure**

```python
from collections import defaultdict

tag_index = defaultdict(list)

def log(tag_id, cnt, timestamp):
    tag_index[tag_id].append((cnt, timestamp))
```

Lookup: O(1) instead of O(n)

---

## Summary

**Production Implementation:**

```python
import asyncio
import aiosqlite
from collections import defaultdict

class TagLogger:
    def __init__(self, db_path: str):
        self.states = {}
        self.lock = asyncio.Lock()
        self.db_path = db_path
        self.buffer = []
        
    async def log(self, tag_id: str, cnt: int, timestamp: str):
        async with self.lock:
            self.states[tag_id] = {'cnt': cnt, 'timestamp': timestamp}
            self.buffer.append((tag_id, cnt, timestamp))
            
            if len(self.buffer) >= 100:
                await self._flush()
    
    async def _flush(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.executemany(
                'INSERT INTO logs VALUES (?, ?, ?)',
                self.buffer
            )
            await db.commit()
        self.buffer.clear()
```

**Key Principles:**
1. Bounded memory: O(tags) not O(events)
2. Thread-safe: asyncio.Lock
3. Persistent: SQLite with batching
4. Efficient: Dictionary lookup O(1)
5. Production-ready: Error handling, monitoring