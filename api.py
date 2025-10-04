from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field, validator
from typing import Optional, List
from datetime import datetime, timedelta
import re
import logging

from db import Database
from parser import StateManager
import config

logger = logging.getLogger(__name__)

app = FastAPI(title="RTLS Tag Management API", version="1.0.0", docs="/docs")

db: Optional[Database] = None
state_manager: Optional[StateManager] = None
start_time = datetime.now()


class TagRegistration(BaseModel):
    id: str = Field(..., min_length=12, max_length=12)
    description: str = Field(..., max_length=200)

    @validator('id')
    def validate_tag_id(cls, v):
        if not re.match(r'^[a-f0-9]{12}$', v):
            raise ValueError('Tag ID must be 12-character hex string')
        return v


class TagResponse(BaseModel):
    id: str
    description: str
    last_cnt: Optional[int] = None
    last_seen: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    uptime_seconds: float
    components: dict
    metrics: dict


@app.on_event("startup")
async def startup():
    global db, state_manager

    db = Database(config.DB_PATH)
    await db.init()

    state_manager = StateManager()

    logger.info("API server started")


@app.on_event("shutdown")
async def shutdown():
    if db:
        await db.close()
    logger.info("API server stopped")


@app.post("/tags", status_code=status.HTTP_201_CREATED, response_model=TagResponse)
async def register_tag(tag: TagRegistration):
    if await db.tag_exists(tag.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Tag {tag.id} already registered"
        )

    success = await db.register_tag(tag.id, tag.description)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register tag"
        )

    logger.info(f"Tag registered: {tag.id}")

    return TagResponse(
        id=tag.id,
        description=tag.description,
        last_cnt=None,
        last_seen=None
    )


@app.get("/tags", response_model=List[TagResponse])
async def get_tags(active_only: bool = False):
    tags = await db.get_all_tags()

    if active_only:
        threshold = (datetime.now() - timedelta(minutes=5)).isoformat()
        tags = [t for t in tags if t['last_seen'] and t['last_seen'] > threshold]

    return [
        TagResponse(
            id=t['id'],
            description=t['description'],
            last_cnt=t['last_cnt'],
            last_seen=t['last_seen']
        )
        for t in tags
    ]


@app.get("/tag/{tag_id}", response_model=TagResponse)
async def get_tag(tag_id: str):
    if len(tag_id) != 12 or not re.match(r'^[a-f0-9]{12}$', tag_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid tag ID format"
        )

    tag = await db.get_tag(tag_id)
    if not tag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tag {tag_id} not found"
        )

    return TagResponse(
        id=tag['id'],
        description=tag['description'],
        last_cnt=tag['last_cnt'],
        last_seen=tag['last_seen']
    )


@app.get("/health", response_model=HealthResponse)
async def health_check():
    uptime = (datetime.now() - start_time).total_seconds()

    db_healthy = False
    try:
        await db.get_stats()
        db_healthy = True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")

    stats = await db.get_stats() if db_healthy else {}

    return HealthResponse(
        status="healthy" if db_healthy else "degraded",
        timestamp=datetime.now().isoformat(),
        uptime_seconds=round(uptime, 2),
        components={
            "database": "up" if db_healthy else "down",
            "api": "up"
        },
        metrics={
            "total_tags": stats.get('total_tags', 0),
            "active_tags": stats.get('active_tags', 0),
            "total_logs": stats.get('total_logs', 0)
        }
    )