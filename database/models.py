from datetime import datetime
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum as SQLEnum, ForeignKey, JSON, Boolean
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

from config import settings

Base = declarative_base()


class TaskStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentType(str, Enum):
    ORCHESTRATOR = "orchestrator"
    SCOUT = "scout"
    SCHOLAR = "scholar"
    QUIZMASTER = "quizmaster"
    PLANNER = "planner"
    DEV = "dev"


class AgentStatus(str, Enum):
    IDLE = "idle"
    ACTIVE = "active"
    PROCESSING = "processing"
    ERROR = "error"


class Task(Base):
    __tablename__ = "tasks"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(256), nullable=False)
    description = Column(Text, nullable=True)
    agent_type = Column(SQLEnum(AgentType), nullable=False)
    status = Column(SQLEnum(TaskStatus), default=TaskStatus.PENDING, nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    result = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
    task_meta = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Relationships
    thread_id = Column(String(64), nullable=True, index=True)
    user_id = Column(String(64), nullable=True, index=True)
    channel_id = Column(String(64), nullable=True, index=True)


class AgentState(Base):
    __tablename__ = "agent_states"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_type = Column(SQLEnum(AgentType), unique=True, nullable=False)
    status = Column(SQLEnum(AgentStatus), default=AgentStatus.IDLE, nullable=False)
    current_task_id = Column(String(64), nullable=True)
    last_activity = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    agent_meta = Column(JSON, nullable=True)


class FileUpload(Base):
    __tablename__ = "file_uploads"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    file_id = Column(String(64), unique=True, index=True, nullable=False)
    original_filename = Column(String(256), nullable=False)
    stored_path = Column(String(512), nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String(128), nullable=True)
    extension = Column(String(16), nullable=True)
    uploaded_by = Column(String(64), nullable=True, index=True)
    channel_id = Column(String(64), nullable=True, index=True)
    status = Column(SQLEnum(TaskStatus), default=TaskStatus.PENDING, nullable=False)
    processed_by = Column(SQLEnum(AgentType), nullable=True)
    result = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    processed_at = Column(DateTime, nullable=True)


class DashboardMessage(Base):
    __tablename__ = "dashboard_messages"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    message_id = Column(String(64), unique=True, index=True, nullable=False)
    channel_id = Column(String(64), index=True, nullable=False)
    guild_id = Column(String(64), index=True, nullable=False)
    dashboard_type = Column(String(64), default="live", nullable=False)
    last_updated = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    content_hash = Column(String(64), nullable=True)


class VoiceAnnouncement(Base):
    __tablename__ = "voice_announcements"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    channel_id = Column(String(64), index=True, nullable=False)
    guild_id = Column(String(64), index=True, nullable=False)
    text = Column(Text, nullable=False)
    voice = Column(String(64), nullable=True)
    played_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    success = Column(Boolean, default=True, nullable=False)


# Async database setup
engine = create_async_engine(settings.database_url, echo=False)
async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    """Initialize database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncSession:
    """Get database session."""
    async with async_session_maker() as session:
        yield session


# Pydantic models for API/serialization
class TaskCreate(BaseModel):
    task_id: str
    title: str
    description: Optional[str] = None
    agent_type: AgentType
    user_id: Optional[str] = None
    channel_id: Optional[str] = None
    thread_id: Optional[str] = None
    meta: Optional[dict] = None


class TaskUpdate(BaseModel):
    status: Optional[TaskStatus] = None
    progress: Optional[int] = None
    result: Optional[str] = None
    error: Optional[str] = None
    meta: Optional[dict] = None


class TaskResponse(BaseModel):
    id: int
    task_id: str
    title: str
    description: Optional[str]
    agent_type: AgentType
    status: TaskStatus
    progress: int
    result: Optional[str]
    error: Optional[str]
    meta: Optional[dict]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    updated_at: datetime
    thread_id: Optional[str]
    user_id: Optional[str]
    channel_id: Optional[str]
    
    class Config:
        from_attributes = True


class AgentStateResponse(BaseModel):
    agent_type: AgentType
    status: AgentStatus
    current_task_id: Optional[str]
    last_activity: datetime
    metadata: Optional[dict]
    
    class Config:
        from_attributes = True


class FileUploadResponse(BaseModel):
    id: int
    file_id: str
    original_filename: str
    stored_path: str
    file_size: int
    mime_type: Optional[str]
    extension: Optional[str]
    uploaded_by: Optional[str]
    channel_id: Optional[str]
    status: TaskStatus
    processed_by: Optional[AgentType]
    result: Optional[str]
    created_at: datetime
    processed_at: Optional[datetime]
    
    class Config:
        from_attributes = True