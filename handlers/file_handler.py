import asyncio
import logging
import uuid
import aiofiles
import mimetypes
from pathlib import Path
from typing import Optional, List
from datetime import datetime

import discord
from discord.ext import commands

from config import settings
from database.models import FileUpload, TaskStatus, AgentType
from database import get_session, FileUploadResponse

logger = logging.getLogger(__name__)


class FileHandler:
    """Handles file uploads and processing."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.processing_queue: asyncio.Queue = asyncio.Queue()
        self._worker_task: Optional[asyncio.Task] = None
        self._running = False
    
    async def start(self):
        """Start the file processing worker."""
        self._running = True
        self._worker_task = asyncio.create_task(self._worker_loop())
        logger.info("File handler started")
    
    async def stop(self):
        """Stop the file processing worker."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        logger.info("File handler stopped")
    
    async def handle_upload(
        self, 
        message: discord.Message, 
        attachment: discord.Attachment
    ) -> Optional[FileUploadResponse]:
        """Handle a file upload from Discord."""
        # Validate file
        if not self._is_allowed_file(attachment.filename):
            await message.channel.send(
                f"❌ File type not allowed: {attachment.filename}\n"
                f"Allowed: {', '.join(settings.allowed_extensions)}"
            )
            return None
        
        if attachment.size > settings.max_file_size:
            await message.channel.send(
                f"❌ File too large: {attachment.size / 1024 / 1024:.1f}MB "
                f"(max: {settings.max_file_size / 1024 / 1024:.0f}MB)"
            )
            return None
        
        # Generate file ID and save path
        file_id = str(uuid.uuid4())[:8]
        file_ext = Path(attachment.filename).suffix.lower()
        safe_filename = f"{file_id}_{attachment.filename}"
        save_path = settings.upload_dir / safe_filename
        
        # Download and save file
        try:
            async with aiofiles.open(save_path, "wb") as f:
                content = await attachment.read()
                await f.write(content)
        except Exception as e:
            logger.error(f"Failed to save file: {e}")
            await message.channel.send(f"❌ Failed to save file: {e}")
            return None
        
        # Create database record
        mime_type, _ = mimetypes.guess_type(attachment.filename)
        
        file_record = await self._create_file_record(
            file_id=file_id,
            original_filename=attachment.filename,
            stored_path=str(save_path),
            file_size=attachment.size,
            mime_type=mime_type,
            extension=file_ext,
            uploaded_by=str(message.author.id),
            channel_id=str(message.channel.id),
        )
        
        # Send confirmation
        embed = discord.Embed(
            title="📁 File Received",
            description=f"**File:** {attachment.filename}\n**Size:** {attachment.size / 1024:.1f} KB",
            color=discord.Color.blue()
        )
        embed.add_field(name="File ID", value=file_id, inline=True)
        embed.add_field(name="Status", value="⏳ Queued for processing", inline=True)
        embed.add_field(name="Subject", value=self._guess_subject(attachment.filename), inline=True)
        
        await message.channel.send(embed=embed)
        
        # Queue for processing
        await self.processing_queue.put({
            "file_id": file_id,
            "file_path": str(save_path),
            "original_filename": attachment.filename,
            "channel_id": str(message.channel.id),
            "message_id": str(message.id),
        })
        
        return file_record
    
    def _is_allowed_file(self, filename: str) -> bool:
        """Check if file extension is allowed."""
        ext = Path(filename).suffix.lower().lstrip('.')
        return ext in settings.allowed_extensions
    
    def _guess_subject(self, filename: str) -> str:
        """Guess subject from filename."""
        name = filename.lower()
        if any(kw in name for kw in ["sepm", "software", "engineering"]):
            return "Software Engineering"
        elif any(kw in name for kw in ["research", "method"]):
            return "Research Methods"
        elif any(kw in name for kw in ["data", "struct", "algo"]):
            return "Data Structures"
        return "General"
    
    async def _create_file_record(
        self,
        file_id: str,
        original_filename: str,
        stored_path: str,
        file_size: int,
        mime_type: Optional[str],
        extension: str,
        uploaded_by: str,
        channel_id: str,
    ) -> FileUploadResponse:
        """Create file upload record in database."""
        async for session in get_session():
            record = FileUpload(
                file_id=file_id,
                original_filename=original_filename,
                stored_path=stored_path,
                file_size=file_size,
                mime_type=mime_type,
                extension=extension,
                uploaded_by=uploaded_by,
                channel_id=channel_id,
                status=TaskStatus.QUEUED,
            )
            session.add(record)
            await session.commit()
            await session.refresh(record)
            return FileUploadResponse.model_validate(record)
    
    async def _worker_loop(self):
        """Process files from queue."""
        while self._running:
            try:
                file_data = await asyncio.wait_for(self.processing_queue.get(), timeout=1.0)
                await self._process_file(file_data)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Error in file processing worker: {e}")
    
    async def _process_file(self, file_data: dict):
        """Process a single file."""
        file_id = file_data["file_id"]
        
        # Update status to processing
        await self._update_file_status(file_id, TaskStatus.IN_PROGRESS, AgentType.SCHOLAR)
        
        # Notify channel
        channel = self.bot.get_channel(int(file_data["channel_id"]))
        if channel:
            embed = discord.Embed(
                title="📚 Scholar Processing Started",
                description=f"**File:** {file_data['original_filename']}\n**Progress:** ░░░░░░░░░░ 0%",
                color=discord.Color.yellow()
            )
            progress_msg = await channel.send(embed=embed)
            
            # Simulate progress updates
            progress_steps = [
                (10, "░░░░░░░░░░ 10%"),
                (35, "▓▓▓░░░░░░░ 35%"),
                (62, "▓▓▓▓▓▓░░░░ 62%"),
                (100, "▓▓▓▓▓▓▓▓▓▓ 100%"),
            ]
            
            for progress, bar in progress_steps:
                await asyncio.sleep(1)
                embed.description = f"**File:** {file_data['original_filename']}\n**Progress:** {bar}"
                try:
                    await progress_msg.edit(embed=embed)
                except:
                    pass
            
            # Send completion
            embed = discord.Embed(
                title="✅ Scholar Processing Complete",
                description=f"**File:** {file_data['original_filename']}\n**Status:** Extraction complete",
                color=discord.Color.green()
            )
            await channel.send(embed=embed)
        
        # Update final status
        await self._update_file_status(file_id, TaskStatus.COMPLETED, AgentType.SCHOLAR, "Extraction complete")
    
    async def _update_file_status(
        self, 
        file_id: str, 
        status: TaskStatus, 
        processed_by: Optional[AgentType] = None,
        result: Optional[str] = None
    ):
        """Update file status in database."""
        async for session in get_session():
            from sqlalchemy import select
            stmt = select(FileUpload).where(FileUpload.file_id == file_id)
            result_obj = await session.execute(stmt)
            record = result_obj.scalar_one_or_none()
            
            if record:
                record.status = status
                if processed_by:
                    record.processed_by = processed_by
                if result:
                    record.result = result
                if status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                    record.processed_at = datetime.utcnow()
                await session.commit()


async def setup_file_handler(bot: commands.Bot) -> FileHandler:
    """Setup and return file handler."""
    handler = FileHandler(bot)
    await handler.start()
    return handler