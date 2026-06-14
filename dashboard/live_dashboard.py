import asyncio
import logging
from datetime import datetime
from typing import Optional, TYPE_CHECKING

import discord
from discord.ext import tasks

from config import settings
from dashboard.components import (
    dashboard_data,
    AgentInfo,
    TaskInfo,
    SystemMetrics,
    AgentType,
    AgentStatus,
    TaskStatus,
    format_uptime,
)

if TYPE_CHECKING:
    from bot import HermesBot

logger = logging.getLogger(__name__)


class LiveDashboard:
    """Live updating dashboard that edits a single Discord message."""
    
    def __init__(self, bot: "HermesBot"):
        self.bot = bot
        self.dashboard_message: Optional[discord.Message] = None
        self.dashboard_channel: Optional[discord.TextChannel] = None
        self.is_running = False
        self._update_task: Optional[asyncio.Task] = None
        self._last_content_hash = ""
    
    async def initialize(self, channel: discord.TextChannel):
        """Initialize the dashboard in a specific channel."""
        self.dashboard_channel = channel
        await self._find_or_create_dashboard_message()
        self.is_running = True
        self._update_task = asyncio.create_task(self._update_loop())
        logger.info(f"Live dashboard initialized in #{channel.name}")
    
    async def _find_or_create_dashboard_message(self):
        """Find existing dashboard message or create new one."""
        if not self.dashboard_channel:
            return
        
        # Look for existing dashboard message (pinned or recent)
        async for message in self.dashboard_channel.history(limit=50):
            if message.author == self.bot.user and "HERMES OMEGA" in message.content:
                self.dashboard_message = message
                logger.info("Found existing dashboard message")
                return
        
        # Create new dashboard message
        content = self._generate_dashboard_content()
        self.dashboard_message = await self.dashboard_channel.send(content=content)
        # Pin the message for visibility
        try:
            await self.dashboard_message.pin()
        except discord.HTTPException:
            logger.warning("Could not pin dashboard message")
        logger.info("Created new dashboard message")
    
    def _generate_dashboard_content(self) -> str:
        """Generate the dashboard content as a formatted string."""
        dashboard_data.update_system_metrics()
        dashboard_data.update_uptime()
        
        lines = []
        
        # Header
        lines.append("=" * 50)
        lines.append("HERMES OMEGA")
        lines.append("=" * 50)
        lines.append("")
        
        # Status
        status_emoji = "🟢" if dashboard_data.bot_status == "ONLINE" else "🔴"
        lines.append(f"Status: {status_emoji} {dashboard_data.bot_status}")
        lines.append("")
        
        # Running Tasks
        lines.append(f"Running Tasks: {dashboard_data.running_task_count}")
        lines.append("")
        
        # Agents
        lines.append("Agents:")
        agent_order = [
            AgentType.ORCHESTRATOR,
            AgentType.SCOUT,
            AgentType.SCHOLAR,
            AgentType.QUIZMASTER,
            AgentType.PLANNER,
            AgentType.DEV,
        ]
        
        for agent_type in agent_order:
            if agent_type in dashboard_data.agents:
                agent = dashboard_data.agents[agent_type]
                emoji = agent.get_status_emoji()
                name = agent_type.value.title()
                task_info = f" - {agent.current_task}" if agent.current_task else ""
                lines.append(f"{emoji} {name} {agent.status.value.capitalize()}{task_info}")
            else:
                # Show default idle agents
                emoji = "🟢"
                name = agent_type.value.title()
                lines.append(f"{emoji} {name} Idle")
        
        lines.append("")
        
        # System Metrics
        lines.append(f"CPU: {dashboard_data.system_metrics.cpu_percent:.0f}%")
        lines.append(f"RAM: {dashboard_data.system_metrics.ram_percent:.0f}%")
        lines.append("")
        
        # Uptime
        lines.append(f"Uptime: {format_uptime(dashboard_data.bot_uptime)}")
        lines.append("")
        
        # Last Update
        lines.append(f"Last Update: {datetime.utcnow().strftime('%H:%M:%S UTC')}")
        lines.append("")
        lines.append("=" * 50)
        lines.append("Updates every 5–10 seconds.")
        
        return "\n".join(lines)
    
    async def _update_loop(self):
        """Main update loop for the dashboard."""
        while self.is_running:
            try:
                await self._update_dashboard()
            except Exception as e:
                logger.error(f"Error updating dashboard: {e}")
            
            # Wait for next update interval
            await asyncio.sleep(settings.dashboard_update_interval)
    
    async def _update_dashboard(self):
        """Update the dashboard message with current data."""
        if not self.dashboard_message or not self.dashboard_channel:
            return
        
        new_content = self._generate_dashboard_content()
        
        # Only edit if content changed (avoid rate limits)
        if new_content != self._last_content_hash:
            try:
                await self.dashboard_message.edit(content=new_content)
                self._last_content_hash = new_content
            except discord.NotFound:
                # Message was deleted, recreate
                logger.warning("Dashboard message not found, recreating...")
                await self._find_or_create_dashboard_message()
            except discord.HTTPException as e:
                if e.code == 50035:  # Rate limited
                    logger.warning("Rate limited editing dashboard, skipping update")
                else:
                    logger.error(f"Failed to edit dashboard: {e}")
    
    async def update_agent_status(self, agent_type: AgentType, status: AgentStatus, task: Optional[str] = None):
        """Update agent status and trigger dashboard refresh."""
        dashboard_data.update_agent(agent_type, status, task)
        # Force update on next loop iteration
    
    async def add_task(self, task: TaskInfo):
        """Add a new task to the dashboard."""
        dashboard_data.add_task(task)
    
    async def update_task(self, task_id: str, status: Optional[TaskStatus] = None, progress: Optional[int] = None):
        """Update a task's status/progress."""
        dashboard_data.update_task(task_id, status, progress)
    
    async def shutdown(self):
        """Shutdown the dashboard."""
        self.is_running = False
        if self._update_task:
            self._update_task.cancel()
            try:
                await self._update_task
            except asyncio.CancelledError:
                pass
        logger.info("Live dashboard shut down")
    
    async def send_status_update(self, message: str):
        """Send a temporary status update to the dashboard channel."""
        if self.dashboard_channel:
            try:
                await self.dashboard_channel.send(message)
            except Exception as e:
                logger.error(f"Failed to send status update: {e}")