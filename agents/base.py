import asyncio
import logging
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field

from database.models import TaskStatus, AgentType, AgentStatus
from database import Task, TaskCreate, TaskUpdate, get_session
from dashboard.components import TaskInfo, dashboard_data

logger = logging.getLogger(__name__)


@dataclass
class AgentResult:
    success: bool
    output: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


class BaseAgent(ABC):
    """Base class for all Hermes agents."""
    
    def __init__(self, agent_type: AgentType, bot=None):
        self.agent_type = agent_type
        self.bot = bot
        self.status = AgentStatus.IDLE
        self.current_task_id: Optional[str] = None
        self._task_queue: asyncio.Queue = asyncio.Queue()
        self._worker_task: Optional[asyncio.Task] = None
        self._running = False
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable agent name."""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """Agent description."""
        pass
    
    @property
    @abstractmethod
    def capabilities(self) -> List[str]:
        """List of agent capabilities."""
        pass
    
    async def start(self):
        """Start the agent worker loop."""
        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop())
        await self._update_status(AgentStatus.IDLE)
        logger.info(f"{self.name} agent started")
    
    async def stop(self):
        """Stop the agent worker loop."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        await self._update_status(AgentStatus.IDLE)
        logger.info(f"{self.name} agent stopped")
    
    async def _worker_loop(self):
        """Main worker loop processing tasks from queue."""
        while self._running:
            try:
                task_data = await asyncio.wait_for(self._task_queue.get(), timeout=1.0)
                await self._process_task(task_data)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error in {self.name} worker loop: {e}")
    
    async def queue_task(self, task_data: Dict[str, Any]) -> str:
        """Queue a new task for this agent."""
        task_id = task_data.get("task_id", str(uuid.uuid4())[:8])
        task_data["task_id"] = task_id
        task_data["agent_type"] = self.agent_type
        await self._task_queue.put(task_data)
        return task_id
    
    async def _process_task(self, task_data: Dict[str, Any]):
        """Process a single task."""
        task_id = task_data["task_id"]
        self.current_task_id = task_id
        
        await self._update_status(AgentStatus.PROCESSING, task_data.get("title", "Unknown task"))
        
        # Create task in database
        await self._create_task_record(task_data)
        
        # Update dashboard
        if self.bot and hasattr(self.bot, 'dashboard'):
            task_info = TaskInfo(
                task_id=task_id,
                title=task_data.get("title", "Unknown"),
                agent_type=self.agent_type,
                status=TaskStatus.IN_PROGRESS,
            )
            await self.bot.dashboard.add_task(task_info)
        
        try:
            # Execute the task
            result = await self.execute(task_data)
            
            # Update task record
            await self._update_task_record(task_id, TaskStatus.COMPLETED, 100, result.output)
            
            # Update dashboard
            if self.bot and hasattr(self.bot, 'dashboard'):
                await self.bot.dashboard.update_task(task_id, TaskStatus.COMPLETED, 100)
            
            # Send completion notification
            await self._on_task_complete(task_data, result)
            
        except Exception as e:
            logger.error(f"Task {task_id} failed: {e}")
            await self._update_task_record(task_id, TaskStatus.FAILED, 0, error=str(e))
            
            if self.bot and hasattr(self.bot, 'dashboard'):
                await self.bot.dashboard.update_task(task_id, TaskStatus.FAILED)
            
            await self._on_task_error(task_data, str(e))
        
        finally:
            self.current_task_id = None
            await self._update_status(AgentStatus.IDLE)
    
    @abstractmethod
    async def execute(self, task_data: Dict[str, Any]) -> AgentResult:
        """Execute the agent's specific task logic."""
        pass
    
    async def _update_status(self, status: AgentStatus, current_task: Optional[str] = None):
        """Update agent status in database and dashboard."""
        self.status = status
        
        # Update dashboard data
        dashboard_data.update_agent(self.agent_type, status, current_task)
        
        # Update database
        try:
            async for session in get_session():
                from database.models import AgentState
                from sqlalchemy import select
                
                stmt = select(AgentState).where(AgentState.agent_type == self.agent_type)
                result = await session.execute(stmt)
                agent_state = result.scalar_one_or_none()
                
                if not agent_state:
                    agent_state = AgentState(agent_type=self.agent_type)
                    session.add(agent_state)
                
                agent_state.status = status
                agent_state.current_task_id = current_task
                agent_state.last_activity = datetime.utcnow()
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to update agent state in DB: {e}")
        
        # Update live dashboard
        if self.bot and hasattr(self.bot, 'dashboard'):
            await self.bot.dashboard.update_agent_status(self.agent_type, status, current_task)
    
    async def _create_task_record(self, task_data: Dict[str, Any]):
        """Create task record in database."""
        try:
            async for session in get_session():
                task = Task(
                    task_id=task_data["task_id"],
                    title=task_data.get("title", "Unknown"),
                    description=task_data.get("description"),
                    agent_type=self.agent_type,
                    status=TaskStatus.IN_PROGRESS,
                    progress=0,
                    thread_id=task_data.get("thread_id"),
                    user_id=task_data.get("user_id"),
                    channel_id=task_data.get("channel_id"),
                    meta=task_data.get("meta"),
                )
                session.add(task)
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to create task record: {e}")
    
    async def _update_task_record(
        self, 
        task_id: str, 
        status: TaskStatus, 
        progress: int, 
        result: Optional[str] = None,
        error: Optional[str] = None
    ):
        """Update task record in database."""
        try:
            async for session in get_session():
                from sqlalchemy import select
                stmt = select(Task).where(Task.task_id == task_id)
                result_obj = await session.execute(stmt)
                task = result_obj.scalar_one_or_none()
                
                if task:
                    task.status = status
                    task.progress = progress
                    if result:
                        task.result = result
                    if error:
                        task.error = error
                    if status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                        task.completed_at = datetime.utcnow()
                    task.updated_at = datetime.utcnow()
                    await session.commit()
        except Exception as e:
            logger.error(f"Failed to update task record: {e}")
    
    async def _on_task_complete(self, task_data: Dict[str, Any], result: AgentResult):
        """Hook called when task completes successfully."""
        # Override in subclasses for custom behavior
        pass
    
    async def _on_task_error(self, task_data: Dict[str, Any], error: str):
        """Hook called when task fails."""
        # Override in subclasses for custom behavior
        pass
    
    def get_status_info(self) -> Dict[str, Any]:
        """Get current status information."""
        return {
            "agent_type": self.agent_type.value,
            "name": self.name,
            "status": self.status.value,
            "current_task": self.current_task_id,
            "queue_size": self._task_queue.qsize(),
            "capabilities": self.capabilities,
        }