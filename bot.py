import asyncio
import logging
import sys
from pathlib import Path
from typing import Optional, Dict

import discord
from discord.ext import commands

from config import settings
from database import init_db, get_session
from dashboard import LiveDashboard
from agents import (
    OrchestratorAgent,
    ScoutAgent,
    ScholarAgent,
    QuizMasterAgent,
    PlannerAgent,
    DevAgent,
    AgentType,
)
from handlers import (
    FileHandler,
    setup_file_handler,
    VoiceHandler,
    setup_voice_handler,
    ThreadHandler,
    setup_thread_handler,
)
from commands import setup_agent_commands
from utils import setup_logging

# Setup logging
logger = setup_logging(__name__)


class HermesBot(commands.Bot):
    """Main Hermes Omega Discord Bot."""
    
    def __init__(self):
        # Setup intents
        intents = discord.Intents.default()
        intents.message_content = True
        intents.voice_states = True
        intents.members = True
        intents.guilds = True
        intents.messages = True
        intents.reactions = True
        
        super().__init__(
            command_prefix=settings.bot_prefix,
            intents=intents,
            help_command=None,
            activity=self._get_activity(),
            status=discord.Status.online,
        )
        
        # Core components
        self.dashboard: Optional[LiveDashboard] = None
        self.agents: Dict[AgentType, object] = {}
        self.file_handler: Optional[FileHandler] = None
        self.voice_handler: Optional[VoiceHandler] = None
        self.thread_handler: Optional[ThreadHandler] = None
        self._startup_complete = False
    
    def _get_activity(self) -> discord.Activity:
        """Get bot activity."""
        activity_types = {
            "playing": discord.ActivityType.playing,
            "watching": discord.ActivityType.watching,
            "listening": discord.ActivityType.listening,
            "streaming": discord.ActivityType.streaming,
        }
        activity_type = activity_types.get(settings.bot_activity_type.lower(), discord.ActivityType.watching)
        return discord.Activity(type=activity_type, name=settings.bot_status)
    
    async def setup_hook(self):
        """Async setup hook called before login."""
        logger.info("Starting Hermes Omega bot setup...")
        
        # Initialize database
        await init_db()
        logger.info("Database initialized")
        
        # Initialize agents
        await self._init_agents()
        logger.info(f"Initialized {len(self.agents)} agents")
        
        # Initialize handlers
        await self._init_handlers()
        logger.info("Handlers initialized")
        
        # Load command cogs
        await setup_agent_commands(self)
        logger.info("Commands loaded")
        
        # Sync slash commands
        if settings.discord_guild_id:
            guild = discord.Object(id=settings.discord_guild_id)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info(f"Synced commands to guild {settings.discord_guild_id}")
        else:
            await self.tree.sync()
            logger.info("Synced global commands")
        
        self._startup_complete = True
        logger.info("Hermes Omega bot setup complete")
    
    async def _init_agents(self):
        """Initialize all agents."""
        agent_classes = {
            AgentType.ORCHESTRATOR: OrchestratorAgent,
            AgentType.SCOUT: ScoutAgent,
            AgentType.SCHOLAR: ScholarAgent,
            AgentType.QUIZMASTER: QuizMasterAgent,
            AgentType.PLANNER: PlannerAgent,
            AgentType.DEV: DevAgent,
        }
        
        for agent_type, agent_class in agent_classes.items():
            agent = agent_class(agent_type, bot=self)
            await agent.start()
            self.agents[agent_type] = agent
    
    async def _init_handlers(self):
        """Initialize handlers."""
        self.file_handler = await setup_file_handler(self)
        self.voice_handler = await setup_voice_handler(self)
        self.thread_handler = await setup_thread_handler(self)
    
    async def on_ready(self):
        """Called when bot is ready."""
        logger.info(f"Logged in as {self.user} (ID: {self.user.id})")
        logger.info(f"Connected to {len(self.guilds)} guilds")
        
        # Initialize dashboard if enabled
        if settings.enable_live_dashboard:
            await self._init_dashboard()
        
        # Connect to voice channel if enabled
        if settings.enable_voice_monitoring:
            await self._init_voice_monitoring()
        
        logger.info("Hermes Omega is online and ready!")
    
    async def _init_dashboard(self):
        """Initialize live dashboard."""
        # Find or create dashboard channel
        dashboard_channel = None
        
        for guild in self.guilds:
            # Look for existing channel
            for channel in guild.text_channels:
                if channel.name == settings.dashboard_channel_name:
                    dashboard_channel = channel
                    break
            
            # Create if not found
            if not dashboard_channel:
                try:
                    category = self._get_or_create_category(guild, "📊 MISSION CONTROL")
                    dashboard_channel = await guild.create_text_channel(
                        settings.dashboard_channel_name,
                        category=category,
                        topic="Live system dashboard - automatically updated",
                    )
                except Exception as e:
                    logger.warning(f"Could not create dashboard channel: {e}")
                    # Use first available channel
                    dashboard_channel = guild.text_channels[0] if guild.text_channels else None
            
            if dashboard_channel:
                break
        
        if dashboard_channel:
            self.dashboard = LiveDashboard(self)
            await self.dashboard.initialize(dashboard_channel)
            logger.info(f"Dashboard initialized in #{dashboard_channel.name}")
        else:
            logger.warning("No suitable channel found for dashboard")
    
    async def _init_voice_monitoring(self):
        """Initialize voice channel monitoring."""
        for guild in self.guilds:
            # Look for existing voice channel
            voice_channel = None
            for channel in guild.voice_channels:
                if channel.name == settings.voice_channel_name:
                    voice_channel = channel
                    break
            
            # Create if not found
            if not voice_channel:
                try:
                    category = self._get_or_create_category(guild, "🎮 CONTROL ROOM")
                    voice_channel = await guild.create_voice_channel(
                        settings.voice_channel_name,
                        category=category,
                    )
                except Exception as e:
                    logger.warning(f"Could not create voice channel: {e}")
                    voice_channel = guild.voice_channels[0] if guild.voice_channels else None
            
            if voice_channel:
                success = await self.voice_handler.connect_to_channel(voice_channel)
                if success:
                    logger.info(f"Voice monitoring connected to {voice_channel.name}")
                    await self.voice_handler.announce("Hermes Omega voice monitoring online")
                else:
                    logger.warning("Failed to connect to voice channel")
            break  # Only first guild for now
    
    def _get_or_create_category(self, guild: discord.Guild, name: str) -> Optional[discord.CategoryChannel]:
        """Get or create a category channel."""
        # Check existing
        for category in guild.categories:
            if category.name == name:
                return category
        
        # Create new
        try:
            return asyncio.run_coroutine_threadsafe(
                guild.create_category(name),
                self.loop
            ).result(timeout=10)
        except Exception as e:
            logger.warning(f"Could not create category {name}: {e}")
            return None
    
    async def on_message(self, message: discord.Message):
        """Handle incoming messages."""
        # Ignore bot messages
        if message.author.bot:
            return
        
        # Handle file attachments
        if message.attachments and settings.enable_file_processing:
            for attachment in message.attachments:
                if self.file_handler:
                    await self.file_handler.handle_upload(message, attachment)
        
        # Process commands
        await self.process_commands(message)
    
    async def on_voice_state_update(
        self, 
        member: discord.Member, 
        before: discord.VoiceState, 
        after: discord.VoiceState
    ):
        """Handle voice state updates."""
        if self.voice_handler and settings.enable_voice_monitoring:
            await self.voice_handler.handle_voice_state_update(member, before, after)
    
    async def on_thread_create(self, thread: discord.Thread):
        """Handle thread creation."""
        logger.debug(f"Thread created: {thread.name} ({thread.id})")
    
    async def on_thread_delete(self, thread: discord.Thread):
        """Handle thread deletion."""
        logger.debug(f"Thread deleted: {thread.name} ({thread.id})")
    
    async def close(self):
        """Cleanup on shutdown."""
        logger.info("Shutting down Hermes Omega...")
        
        # Stop agents
        for agent in self.agents.values():
            if hasattr(agent, 'stop'):
                await agent.stop()
        
        # Stop handlers
        if self.file_handler:
            await self.file_handler.stop()
        if self.voice_handler:
            await self.voice_handler.stop()
        if self.thread_handler:
            await self.thread_handler.stop()
        
        # Stop dashboard
        if self.dashboard:
            await self.dashboard.shutdown()
        
        await super().close()
        logger.info("Hermes Omega shutdown complete")


def setup_logging(name: str) -> logging.Logger:
    """Setup logging configuration."""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    logger = logging.getLogger(name)
    logger.setLevel(log_level)
    
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(log_level)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # File handler if configured
        if settings.log_file:
            file_handler = logging.FileHandler(settings.log_file)
            file_handler.setLevel(log_level)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
    
    return logger


async def main():
    """Main entry point."""
    # Validate token
    if not settings.discord_token or settings.discord_token == "your_discord_bot_token_here":
        logger.error("DISCORD_TOKEN not set in .env file")
        sys.exit(1)
    
    # Create and run bot
    bot = HermesBot()
    
    try:
        await bot.start(settings.discord_token)
    except KeyboardInterrupt:
        logger.info("Received shutdown signal")
    except Exception as e:
        logger.error(f"Bot error: {e}")
        raise
    finally:
        await bot.close()


if __name__ == "__main__":
    asyncio.run(main())