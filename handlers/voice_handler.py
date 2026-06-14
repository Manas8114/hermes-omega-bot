import asyncio
import logging
import tempfile
import os
from typing import Optional, Set
from datetime import datetime

import discord
from discord.ext import commands
import edge_tts

from config import settings
from database.models import VoiceAnnouncement
from database import get_session

logger = logging.getLogger(__name__)


class VoiceHandler:
    """Handles voice channel monitoring and TTS announcements."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.voice_client: Optional[discord.VoiceClient] = None
        self.target_channel_id: Optional[int] = None
        self._announcement_queue: asyncio.Queue = asyncio.Queue()
        self._worker_task: Optional[asyncio.Task] = None
        self._running = False
        self._connected_channels: Set[int] = set()
    
    async def start(self):
        """Start the voice handler."""
        self._running = True
        self._worker_task = asyncio.create_task(self._announcement_worker())
        logger.info("Voice handler started")
    
    async def stop(self):
        """Stop the voice handler."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        await self.disconnect()
        logger.info("Voice handler stopped")
    
    async def connect_to_channel(self, channel: discord.VoiceChannel) -> bool:
        """Connect to a voice channel."""
        try:
            if self.voice_client and self.voice_client.is_connected():
                if self.voice_client.channel.id == channel.id:
                    return True
                await self.voice_client.move_to(channel)
            else:
                self.voice_client = await channel.connect()
            
            self.target_channel_id = channel.id
            self._connected_channels.add(channel.id)
            logger.info(f"Connected to voice channel: {channel.name} ({channel.id})")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to voice channel: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from voice channel."""
        if self.voice_client and self.voice_client.is_connected():
            await self.voice_client.disconnect()
            self.voice_client = None
            self.target_channel_id = None
            logger.info("Disconnected from voice channel")
    
    async def announce(self, text: str, voice: Optional[str] = None):
        """Queue a text announcement for TTS playback."""
        await self._announcement_queue.put({
            "text": text,
            "voice": voice or settings.tts_voice,
            "timestamp": datetime.utcnow(),
        })
    
    async def announce_agent_event(self, agent_name: str, event: str, details: str = ""):
        """Announce an agent event via TTS."""
        messages = {
            "task_started": f"{agent_name} started working on {details}",
            "task_completed": f"{agent_name} completed {details}",
            "task_failed": f"{agent_name} failed to complete {details}",
            "deployment_started": f"Deployment started for {details}",
            "deployment_completed": f"Deployment completed for {details}",
            "deployment_failed": f"Deployment failed for {details}",
            "file_uploaded": f"New file uploaded: {details}",
            "file_processed": f"File processed: {details}",
            "alert": f"Alert: {details}",
        }
        
        message = messages.get(event, f"{agent_name}: {event}. {details}")
        await self.announce(message)
    
    async def _announcement_worker(self):
        """Process TTS announcements from queue."""
        while self._running:
            try:
                announcement = await asyncio.wait_for(
                    self._announcement_queue.get(), timeout=1.0
                )
                await self._play_announcement(announcement)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error in announcement worker: {e}")
    
    async def _play_announcement(self, announcement: dict):
        """Generate and play TTS announcement."""
        if not self.voice_client or not self.voice_client.is_connected():
            logger.warning("Not connected to voice channel, skipping announcement")
            return
        
        text = announcement["text"]
        voice = announcement["voice"]
        
        try:
            # Generate TTS audio
            communicate = edge_tts.Communicate(text, voice)
            
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp_file:
                tmp_path = tmp_file.name
            
            await communicate.save(tmp_path)
            
            # Play audio
            if self.voice_client and self.voice_client.is_connected():
                source = discord.FFmpegPCMAudio(tmp_path)
                self.voice_client.play(source)
                
                # Wait for playback to finish
                while self.voice_client.is_playing():
                    await asyncio.sleep(0.1)
            
            # Cleanup
            try:
                os.unlink(tmp_path)
            except:
                pass
            
            # Log announcement
            await self._log_announcement(text, voice, True)
            
        except Exception as e:
            logger.error(f"Failed to play announcement: {e}")
            await self._log_announcement(text, voice, False, str(e))
    
    async def _log_announcement(
        self, 
        text: str, 
        voice: str, 
        success: bool,
        error: Optional[str] = None
    ):
        """Log voice announcement to database."""
        async for session in get_session():
            record = VoiceAnnouncement(
                channel_id=str(self.target_channel_id) if self.target_channel_id else "unknown",
                guild_id=str(self.voice_client.guild.id) if self.voice_client and self.voice_client.guild else "unknown",
                text=text,
                voice=voice,
                success=success,
            )
            session.add(record)
            await session.commit()
    
    async def handle_voice_state_update(
        self, 
        member: discord.Member, 
        before: discord.VoiceState, 
        after: discord.VoiceState
    ):
        """Handle voice state updates (join/leave/move)."""
        # Ignore bot's own voice state changes
        if member.bot:
            return
        
        # User joined a voice channel
        if before.channel is None and after.channel is not None:
            if after.channel.id in self._connected_channels:
                await self.announce(f"{member.display_name} joined {after.channel.name}")
        
        # User left a voice channel
        elif before.channel is not None and after.channel is None:
            if before.channel.id in self._connected_channels:
                await self.announce(f"{member.display_name} left {before.channel.name}")
        
        # User moved between voice channels
        elif before.channel != after.channel:
            if before.channel and before.channel.id in self._connected_channels:
                await self.announce(f"{member.display_name} left {before.channel.name}")
            if after.channel and after.channel.id in self._connected_channels:
                await self.announce(f"{member.display_name} joined {after.channel.name}")


async def setup_voice_handler(bot: commands.Bot) -> VoiceHandler:
    """Setup and return voice handler."""
    handler = VoiceHandler(bot)
    await handler.start()
    return handler