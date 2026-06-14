import discord
from typing import Optional, List, Dict, Any
from datetime import datetime


def create_embed(
    title: str,
    description: str = "",
    color: discord.Color = discord.Color.default(),
    fields: Optional[List[Dict[str, Any]]] = None,
    footer: Optional[str] = None,
    thumbnail: Optional[str] = None,
    image: Optional[str] = None,
) -> discord.Embed:
    """Create a standardized embed."""
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.utcnow()
    )
    
    if fields:
        for field in fields:
            embed.add_field(
                name=field.get("name", ""),
                value=field.get("value", ""),
                inline=field.get("inline", True)
            )
    
    if footer:
        embed.set_footer(text=footer)
    
    if thumbnail:
        embed.set_thumbnail(url=thumbnail)
    
    if image:
        embed.set_image(url=image)
    
    return embed


def success_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    """Create a success embed."""
    return create_embed(title, description, discord.Color.green(), **kwargs)


def error_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    """Create an error embed."""
    return create_embed(title, description, discord.Color.red(), **kwargs)


def info_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    """Create an info embed."""
    return create_embed(title, description, discord.Color.blue(), **kwargs)


def warning_embed(title: str, description: str = "", **kwargs) -> discord.Embed:
    """Create a warning embed."""
    return create_embed(title, description, discord.Color.gold(), **kwargs)


def agent_embed(
    agent_name: str,
    status: str,
    details: str = "",
    color: discord.Color = discord.Color.blue()
) -> discord.Embed:
    """Create an agent status embed."""
    status_emojis = {
        "idle": "🟢",
        "active": "🔵",
        "processing": "🟡",
        "error": "🔴",
        "completed": "✅",
        "failed": "❌",
    }
    
    emoji = status_emojis.get(status.lower(), "⚪")
    
    return create_embed(
        title=f"{emoji} {agent_name}",
        description=f"**Status:** {status.title()}",
        color=color,
        fields=[
            {"name": "Details", "value": details, "inline": False}
        ] if details else None
    )


def task_embed(
    task_id: str,
    title: str,
    agent_type: str,
    status: str,
    progress: int = 0,
    details: str = "",
) -> discord.Embed:
    """Create a task status embed."""
    status_emojis = {
        "pending": "⏳",
        "queued": "📋",
        "in_progress": "🔄",
        "completed": "✅",
        "failed": "❌",
        "cancelled": "🚫",
    }
    
    status_colors = {
        "pending": discord.Color.light_gray(),
        "queued": discord.Color.blue(),
        "in_progress": discord.Color.gold(),
        "completed": discord.Color.green(),
        "failed": discord.Color.red(),
        "cancelled": discord.Color.dark_gray(),
    }
    
    emoji = status_emojis.get(status.lower(), "❓")
    color = status_colors.get(status.lower(), discord.Color.default())
    
    # Progress bar
    bar_width = 10
    filled = int(progress / 100 * bar_width)
    progress_bar = "█" * filled + "░" * (bar_width - filled)
    
    return create_embed(
        title=f"{emoji} Task: {title}",
        description=f"**Task ID:** {task_id}\n**Agent:** {agent_type}\n**Progress:** {progress_bar} {progress}%",
        color=color,
        fields=[
            {"name": "Status", "value": status.title().replace("_", " "), "inline": True},
            {"name": "Progress", "value": f"{progress}%", "inline": True},
        ] + (
            [{"name": "Details", "value": details, "inline": False}] if details else []
        )
    )


def dashboard_embed(
    title: str,
    metrics: Dict[str, Any],
    agents: Dict[str, Dict[str, Any]],
    tasks: List[Dict[str, Any]],
) -> discord.Embed:
    """Create a dashboard embed."""
    embed = create_embed(
        title=title,
        color=discord.Color.dark_blue()
    )
    
    # System metrics
    if metrics:
        metrics_text = "\n".join([
            f"**{k.replace('_', ' ').title()}:** {v}"
            for k, v in metrics.items()
        ])
        embed.add_field(name="📊 System Metrics", value=metrics_text, inline=True)
    
    # Agents
    if agents:
        agent_text = "\n".join([
            f"{data.get('emoji', '⚪')} {name}: {data.get('status', 'unknown')}"
            for name, data in agents.items()
        ])
        embed.add_field(name="🤖 Agents", value=agent_text, inline=True)
    
    # Running tasks
    if tasks:
        task_text = "\n".join([
            f"• {t.get('title', 'Unknown')} ({t.get('progress', 0)}%)"
            for t in tasks[:5]
        ])
        embed.add_field(name="🔄 Running Tasks", value=task_text, inline=False)
    
    return embed