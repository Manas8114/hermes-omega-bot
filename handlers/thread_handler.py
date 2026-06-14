import asyncio
import logging
from typing import Optional, Dict
from datetime import datetime

import discord
from discord.ext import commands

from config import settings
from database.models import TaskStatus, AgentType
from database import get_session, Task

logger = logging.getLogger(__name__)


class ThreadHandler:
    """Manages agent task threads in Discord."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.active_threads: Dict[str, discord.Thread] = {}  # task_id -> thread
        self._cleanup_task: Optional[asyncio.Task] = None
        self._running = False
    
    async def start(self):
        """Start the thread handler."""
        self._running = True
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info("Thread handler started")
    
    async def stop(self):
        """Stop the thread handler."""
        self._running = False
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        logger.info("Thread handler stopped")
    
    async def create_task_thread(
        self,
        channel: discord.TextChannel,
        task_id: str,
        title: str,
        agent_type: AgentType,
        user: discord.User,
    ) -> Optional[discord.Thread]:
        """Create a new thread for a task."""
        try:
            # Create thread name
            thread_name = f"{agent_type.value.title()}: {title[:50]}"
            if len(thread_name) > 100:
                thread_name = thread_name[:97] + "..."
            
            # Create thread
            thread = await channel.create_thread(
                name=thread_name,
                type=discord.ChannelType.public_thread,
                auto_archive_duration=60,  # 1 hour
                reason=f"Task {task_id} for {agent_type.value}"
            )
            
            # Send initial message in thread
            embed = discord.Embed(
                title=f"🧵 Task Thread: {title}",
                description=f"**Task ID:** {task_id}\n**Agent:** {agent_type.value.title()}\n**Status:** 📋 Queued",
                color=discord.Color.blue()
            )
            embed.add_field(name="Requested by", value=user.mention, inline=True)
            embed.add_field(name="Channel", value=channel.mention, inline=True)
            
            await thread.send(embed=embed)
            
            # Store reference
            self.active_threads[task_id] = thread
            
            logger.info(f"Created thread for task {task_id}: {thread.name}")
            return thread
            
        except Exception as e:
            logger.error(f"Failed to create task thread: {e}")
            return None
    
    async def update_thread_status(
        self,
        task_id: str,
        status: TaskStatus,
        progress: Optional[int] = None,
        message: Optional[str] = None,
    ):
        """Update thread with task status."""
        thread = self.active_threads.get(task_id)
        if not thread:
            return
        
        try:
            status_emojis = {
                TaskStatus.PENDING: "⏳",
                TaskStatus.QUEUED: "📋",
                TaskStatus.IN_PROGRESS: "🔄",
                TaskStatus.COMPLETED: "✅",
                TaskStatus.FAILED: "❌",
                TaskStatus.CANCELLED: "🚫",
            }
            
            emoji = status_emojis.get(status, "❓")
            status_text = status.value.replace("_", " ").title()
            
            if progress is not None:
                status_text += f" ({progress}%)"
            
            embed = discord.Embed(
                title=f"{emoji} Task Update",
                description=f"**Status:** {status_text}",
                color=self._get_status_color(status)
            )
            
            if message:
                embed.add_field(name="Details", value=message, inline=False)
            
            await thread.send(embed=embed)
            
            # If completed/failed, mark thread for archival
            if status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED):
                await self._archive_thread(task_id, delay=300)  # 5 minutes
                
        except Exception as e:
            logger.error(f"Failed to update thread {task_id}: {e}")
    
    async def add_thread_message(self, task_id: str, content: str, embed: Optional[discord.Embed] = None):
        """Add a message to the task thread."""
        thread = self.active_threads.get(task_id)
        if not thread:
            return
        
        try:
            if embed:
                await thread.send(content=content, embed=embed)
            else:
                await thread.send(content=content)
        except Exception as e:
            logger.error(f"Failed to send message to thread {task_id}: {e}")
    
    async def _archive_thread(self, task_id: str, delay: int = 300):
        """Archive thread after delay."""
        await asyncio.sleep(delay)
        
        thread = self.active_threads.get(task_id)
        if thread and not thread.archived:
            try:
                await thread.edit(archived=True)
                logger.info(f"Archived thread for task {task_id}")
            except Exception as e:
                logger.error(f"Failed to archive thread {task_id}: {e}")
    
    def _get_status_color(self, status: TaskStatus) -> discord.Color:
        """Get color for status."""
        colors = {
            TaskStatus.PENDING: discord.Color.light_gray(),
            TaskStatus.QUEUED: discord.Color.blue(),
            TaskStatus.IN_PROGRESS: discord.Color.gold(),
            TaskStatus.COMPLETED: discord.Color.green(),
            TaskStatus.FAILED: discord.Color.red(),
            TaskStatus.CANCELLED: discord.Color.dark_gray(),
        }
        return colors.get(status, discord.Color.default())
    
    async def _cleanup_loop(self):
        """Periodic cleanup of old thread references."""
        while self._running:
            await asyncio.sleep(3600)  # Every hour
            
            # Remove references to archived/deleted threads
            to_remove = []
            for task_id, thread in self.active_threads.items():
                try:
                    # Fetch to check if still exists
                    await thread._channel.guild.fetch_channel(thread.id)
                    if thread.archived:
                        to_remove.append(task_id)
                except discord.NotFound:
                    to_remove.append(task_id)
                except Exception:
                    pass
            
            for task_id in to_remove:
                del self.active_threads[task_id]
            
            if to_remove:
                logger.info(f"Cleaned up {len(to_remove)} archived thread references")
    
    async def get_thread(self, task_id: str) -> Optional[discord.Thread]:
        """Get thread for task ID."""
        return self.active_threads.get(task_id)
    
    async def close_thread(self, task_id: str, reason: str = "Task completed"):
        """Close and archive a thread."""
        thread = self.active_threads.get(task_id)
        if thread:
            try:
                await thread.edit(archived=True, locked=True)
                del self.active_threads[task_id]
                logger.info(f"Closed thread for task {task_id}: {reason}")
            except Exception as e:
                logger.error(f"Failed to close thread {task_id}: {e}")


async def setup_thread_handler(bot: commands.Bot) -> ThreadHandler:
    """Setup and return thread handler."""
    handler = ThreadHandler(bot)
    await handler.start()
    return handler