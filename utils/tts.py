import asyncio
import logging
import tempfile
import os
from typing import Optional, List
from pathlib import Path

import edge_tts

logger = logging.getLogger(__name__)


class TTSManager:
    """Manages text-to-speech generation and playback."""
    
    def __init__(self, default_voice: str = "en-US-AriaNeural", default_rate: str = "+0%"):
        self.default_voice = default_voice
        self.default_rate = default_rate
        self._cache_dir = Path(tempfile.gettempdir()) / "hermes_tts_cache"
        self._cache_dir.mkdir(exist_ok=True)
    
    async def generate_speech(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[str] = None,
        output_path: Optional[str] = None,
    ) -> str:
        """Generate speech audio file."""
        voice = voice or self.default_voice
        rate = rate or self.default_rate
        
        if output_path is None:
            import hashlib
            text_hash = hashlib.md5(f"{text}{voice}{rate}".encode()).hexdigest()[:12]
            output_path = str(self._cache_dir / f"tts_{text_hash}.mp3")
        
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            await communicate.save(output_path)
            logger.debug(f"Generated TTS: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Failed to generate TTS: {e}")
            raise
    
    async def generate_speech_bytes(
        self,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[str] = None,
    ) -> bytes:
        """Generate speech as bytes."""
        voice = voice or self.default_voice
        rate = rate or self.default_rate
        
        try:
            communicate = edge_tts.Communicate(text, voice, rate=rate)
            audio_data = b""
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data += chunk["data"]
            return audio_data
        except Exception as e:
            logger.error(f"Failed to generate TTS bytes: {e}")
            raise
    
    async def speak_in_voice_channel(
        self,
        voice_client,
        text: str,
        voice: Optional[str] = None,
        rate: Optional[str] = None,
    ) -> bool:
        """Play TTS in a voice channel."""
        if not voice_client or not voice_client.is_connected():
            logger.warning("Voice client not connected")
            return False
        
        try:
            # Generate audio file
            audio_path = await self.generate_speech(text, voice, rate)
            
            # Play audio
            source = discord.FFmpegPCMAudio(audio_path)
            voice_client.play(source)
            
            # Wait for playback
            while voice_client.is_playing():
                await asyncio.sleep(0.1)
            
            # Cleanup
            try:
                os.unlink(audio_path)
            except:
                pass
            
            return True
        except Exception as e:
            logger.error(f"Failed to play TTS in voice channel: {e}")
            return False
    
    @staticmethod
    async def list_voices() -> List[dict]:
        """List available voices."""
        voices = await edge_tts.list_voices()
        return [
            {
                "name": v["ShortName"],
                "gender": v["Gender"],
                "locale": v["Locale"],
                "friendly_name": f"{v['ShortName']} ({v['Locale']}, {v['Gender']})",
            }
            for v in voices
        ]
    
    @staticmethod
    def get_recommended_voices() -> List[str]:
        """Get recommended voices for different use cases."""
        return [
            "en-US-AriaNeural",      # Default, natural female
            "en-US-GuyNeural",       # Male voice
            "en-US-JennyNeural",     # Conversational female
            "en-GB-SoniaNeural",     # British female
            "en-GB-RyanNeural",      # British male
            "en-AU-NatashaNeural",   # Australian female
            "en-CA-ClaraNeural",     # Canadian female
        ]


# Global instance
tts_manager = TTSManager()