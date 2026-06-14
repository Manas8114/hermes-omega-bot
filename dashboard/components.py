import asyncio
import psutil
import time
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field

from database.models import TaskStatus, AgentType, AgentStatus


@dataclass
class SystemMetrics:
    cpu_percent: float = 0.0
    ram_percent: float = 0.0
    disk_percent: float = 0.0
    network_sent: float = 0.0
    network_recv: float = 0.0
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AgentInfo:
    agent_type: AgentType
    status: AgentStatus
    current_task: Optional[str] = None
    last_update: datetime = field(default_factory=datetime.utcnow)
    
    def get_status_emoji(self) -> str:
        status_emojis = {
            AgentStatus.IDLE: "🟢",
            AgentStatus.ACTIVE: "🔵",
            AgentStatus.PROCESSING: "🟡",
            AgentStatus.ERROR: "🔴",
        }
        return status_emojis.get(self.status, "⚪")


@dataclass
class TaskInfo:
    task_id: str
    title: str
    agent_type: AgentType
    status: TaskStatus
    progress: int = 0
    started_at: Optional[datetime] = None
    
    def get_status_emoji(self) -> str:
        status_emojis = {
            TaskStatus.PENDING: "⏳",
            TaskStatus.QUEUED: "📋",
            TaskStatus.IN_PROGRESS: "🔄",
            TaskStatus.COMPLETED: "✅",
            TaskStatus.FAILED: "❌",
            TaskStatus.CANCELLED: "🚫",
        }
        return status_emojis.get(self.status, "❓")
    
    def get_progress_bar(self, width: int = 10) -> str:
        filled = int(self.progress / 100 * width)
        return "█" * filled + "░" * (width - filled)


class DashboardData:
    """Container for all dashboard data."""
    
    def __init__(self):
        self.system_metrics = SystemMetrics()
        self.agents: Dict[AgentType, AgentInfo] = {}
        self.tasks: List[TaskInfo] = []
        self.running_task_count: int = 0
        self.last_update: datetime = datetime.utcnow()
        self.bot_status: str = "ONLINE"
        self.bot_uptime: float = 0.0
        self._start_time = time.time()
    
    def update_system_metrics(self):
        """Update system metrics from psutil."""
        self.system_metrics.cpu_percent = psutil.cpu_percent(interval=0.1)
        self.system_metrics.ram_percent = psutil.virtual_memory().percent
        self.system_metrics.disk_percent = psutil.disk_usage('/').percent
        net_io = psutil.net_io_counters()
        self.system_metrics.network_sent = net_io.bytes_sent / 1024 / 1024  # MB
        self.system_metrics.network_recv = net_io.bytes_recv / 1024 / 1024  # MB
        self.system_metrics.timestamp = datetime.utcnow()
    
    def update_uptime(self):
        self.bot_uptime = time.time() - self._start_time
    
    def get_uptime_str(self) -> str:
        hours = int(self.bot_uptime // 3600)
        minutes = int((self.bot_uptime % 3600) // 60)
        seconds = int(self.bot_uptime % 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    
    def update_agent(self, agent_type: AgentType, status: AgentStatus, current_task: Optional[str] = None):
        if agent_type not in self.agents:
            self.agents[agent_type] = AgentInfo(agent_type=agent_type, status=status)
        self.agents[agent_type].status = status
        if current_task:
            self.agents[agent_type].current_task = current_task
        self.agents[agent_type].last_update = datetime.utcnow()
    
    def add_task(self, task: TaskInfo):
        self.tasks.append(task)
        if task.status == TaskStatus.IN_PROGRESS:
            self.running_task_count += 1
    
    def update_task(self, task_id: str, status: Optional[TaskStatus] = None, progress: Optional[int] = None):
        for task in self.tasks:
            if task.task_id == task_id:
                old_status = task.status
                if status:
                    task.status = status
                if progress is not None:
                    task.progress = progress
                
                # Update running count
                if old_status == TaskStatus.IN_PROGRESS and status != TaskStatus.IN_PROGRESS:
                    self.running_task_count = max(0, self.running_task_count - 1)
                elif old_status != TaskStatus.IN_PROGRESS and status == TaskStatus.IN_PROGRESS:
                    self.running_task_count += 1
                break
    
    def get_running_tasks(self) -> List[TaskInfo]:
        return [t for t in self.tasks if t.status == TaskStatus.IN_PROGRESS]
    
    def get_recent_tasks(self, limit: int = 5) -> List[TaskInfo]:
        return self.tasks[-limit:] if self.tasks else []


# Global dashboard data instance
dashboard_data = DashboardData()


def format_bytes(bytes_val: float) -> str:
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} TB"


def format_uptime(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"