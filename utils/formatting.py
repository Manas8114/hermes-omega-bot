import re
from typing import List, Optional
from datetime import timedelta


def format_duration(seconds: float) -> str:
    """Format duration in human readable format."""
    td = timedelta(seconds=int(seconds))
    days = td.days
    hours, remainder = divmod(td.seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    if seconds or not parts:
        parts.append(f"{seconds}s")
    
    return " ".join(parts)


def format_bytes(bytes_val: int) -> str:
    """Format bytes in human readable format."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} PB"


def format_number(num: int) -> str:
    """Format number with commas."""
    return f"{num:,}"


def truncate(text: str, max_length: int = 100, suffix: str = "...") -> str:
    """Truncate text to max length."""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for safe storage."""
    # Remove invalid characters
    filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
    # Remove control characters
    filename = re.sub(r'[\x00-\x1f\x7f]', '', filename)
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        max_name = 255 - len(ext) - 1
        filename = name[:max_name] + ('.' + ext if ext else '')
    return filename


def parse_time_string(time_str: str) -> Optional[int]:
    """Parse time string (e.g., '1h30m', '45m', '2h') to seconds."""
    time_str = time_str.lower().strip()
    
    # Match patterns like 1h30m, 45m, 2h, 90s
    pattern = r'(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?'
    match = re.fullmatch(pattern, time_str)
    
    if not match:
        return None
    
    hours = int(match.group(1)) if match.group(1) else 0
    minutes = int(match.group(2)) if match.group(2) else 0
    seconds = int(match.group(3)) if match.group(3) else 0
    
    return hours * 3600 + minutes * 60 + seconds


def format_progress_bar(progress: int, width: int = 10, filled_char: str = "█", empty_char: str = "░") -> str:
    """Format a progress bar."""
    progress = max(0, min(100, progress))
    filled = int(progress / 100 * width)
    return filled_char * filled + empty_char * (width - filled)


def code_block(content: str, language: str = "") -> str:
    """Wrap content in Discord code block."""
    return f"```{language}\n{content}\n```"


def inline_code(content: str) -> str:
    """Wrap content in inline code."""
    return f"`{content}`"


def bold(text: str) -> str:
    """Bold text."""
    return f"**{text}**"


def italic(text: str) -> str:
    """Italic text."""
    return f"*{text}*"


def strikethrough(text: str) -> str:
    """Strikethrough text."""
    return f"~~{text}~~"


def quote(text: str) -> str:
    """Quote text."""
    return f"> {text}"


def spoiler(text: str) -> str:
    """Spoiler text."""
    return f"||{text}||"


def mention_user(user_id: int) -> str:
    """Create user mention."""
    return f"<@{user_id}>"


def mention_role(role_id: int) -> str:
    """Create role mention."""
    return f"<@&{role_id}>"


def mention_channel(channel_id: int) -> str:
    """Create channel mention."""
    return f"<#{channel_id}>"


def timestamp(dt, style: str = "f") -> str:
    """Create Discord timestamp."""
    # style: f (short time), F (long time), d (short date), D (long date), R (relative)
    unix_ts = int(dt.timestamp())
    return f"<t:{unix_ts}:{style}>"


def split_message(text: str, max_length: int = 2000) -> List[str]:
    """Split long message into chunks."""
    if len(text) <= max_length:
        return [text]
    
    chunks = []
    current = ""
    
    for line in text.split("\n"):
        if len(current) + len(line) + 1 > max_length:
            if current:
                chunks.append(current)
            current = line
        else:
            current += ("\n" if current else "") + line
    
    if current:
        chunks.append(current)
    
    return chunks