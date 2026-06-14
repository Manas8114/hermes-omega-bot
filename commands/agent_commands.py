import discord
from discord import app_commands
from discord.ext import commands
from typing import Optional, Literal
import logging

from config import settings
from database.models import AgentType, TaskStatus
from agents.base import BaseAgent
from dashboard.components import TaskInfo

logger = logging.getLogger(__name__)


class AgentCommands(commands.Cog):
    """Slash commands for interacting with Hermes agents."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
    
    @app_commands.command(name="scout", description="Research a topic using the Scout agent")
    @app_commands.describe(
        topic="The topic to research",
        depth="Research depth: quick, standard, or deep",
        sources="Comma-separated sources: web,academic,news"
    )
    @app_commands.choices(depth=[
        app_commands.Choice(name="Quick", value="quick"),
        app_commands.Choice(name="Standard", value="standard"),
        app_commands.Choice(name="Deep", value="deep"),
    ])
    async def scout_command(
        self,
        interaction: discord.Interaction,
        topic: str,
        depth: Literal["quick", "standard", "deep"] = "standard",
        sources: str = "web,academic,news"
    ):
        """Research a topic."""
        await interaction.response.defer(thinking=True)
        
        agent = self.bot.agents.get(AgentType.SCOUT)
        if not agent:
            await interaction.followup.send("❌ Scout agent not available")
            return
        
        source_list = [s.strip() for s in sources.split(",")]
        
        task_data = {
            "title": f"Research: {topic}",
            "topic": topic,
            "depth": depth,
            "sources": source_list,
            "user_id": str(interaction.user.id),
            "channel_id": str(interaction.channel_id),
        }
        
        if isinstance(interaction.channel, discord.Thread):
            task_data["thread_id"] = str(interaction.channel.id)
        
        task_id = await agent.queue_task(task_data)
        
        embed = discord.Embed(
            title="🔍 Research Started",
            description=f"**Topic:** {topic}\n**Depth:** {depth}\n**Sources:** {', '.join(source_list)}",
            color=discord.Color.blue()
        )
        embed.add_field(name="Task ID", value=task_id, inline=True)
        embed.add_field(name="Status", value="📋 Queued", inline=True)
        embed.set_footer(text="Check scout-briefs channel for results")
        
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="scholar", description="Process a PDF/document with the Scholar agent")
    @app_commands.describe(
        operation="Operation to perform",
        file="The file to process (attach a PDF, DOCX, TXT, etc.)"
    )
    @app_commands.choices(operation=[
        app_commands.Choice(name="Extract & Summarize", value="extract_and_summarize"),
        app_commands.Choice(name="Create Notes", value="create_notes"),
        app_commands.Choice(name="Extract Key Concepts", value="extract_key_concepts"),
    ])
    async def scholar_command(
        self,
        interaction: discord.Interaction,
        operation: Literal["extract_and_summarize", "create_notes", "extract_key_concepts"],
        file: discord.Attachment
    ):
        """Process a document."""
        await interaction.response.defer(thinking=True)
        
        agent = self.bot.agents.get(AgentType.SCHOLAR)
        if not agent:
            await interaction.followup.send("❌ Scholar agent not available")
            return
        
        # Validate file
        allowed_extensions = {".pdf", ".txt", ".md", ".docx", ".pptx"}
        file_ext = "." + file.filename.split(".")[-1].lower()
        if file_ext not in allowed_extensions:
            await interaction.followup.send(
                f"❌ Unsupported file type. Allowed: {', '.join(allowed_extensions)}"
            )
            return
        
        if file.size > settings.max_file_size:
            await interaction.followup.send(
                f"❌ File too large. Max size: {settings.max_file_size / 1024 / 1024:.0f}MB"
            )
            return
        
        # Save file
        import aiofiles
        import uuid
        file_id = str(uuid.uuid4())[:8]
        save_path = settings.upload_dir / f"{file_id}_{file.filename}"
        
        async with aiofiles.open(save_path, "wb") as f:
            content = await file.read()
            await f.write(content)
        
        task_data = {
            "title": f"Process: {file.filename}",
            "file_path": str(save_path),
            "file_id": file_id,
            "operation": operation,
            "user_id": str(interaction.user.id),
            "channel_id": str(interaction.channel_id),
        }
        
        if isinstance(interaction.channel, discord.Thread):
            task_data["thread_id"] = str(interaction.channel.id)
        
        task_id = await agent.queue_task(task_data)
        
        embed = discord.Embed(
            title="📚 Document Processing Started",
            description=f"**File:** {file.filename}\n**Operation:** {operation.replace('_', ' ').title()}",
            color=discord.Color.green()
        )
        embed.add_field(name="Task ID", value=task_id, inline=True)
        embed.add_field(name="Status", value="📋 Queued", inline=True)
        embed.set_footer(text="Check scholar-notes channel for results")
        
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="quiz", description="Generate a quiz using the Quizmaster agent")
    @app_commands.describe(
        topic="Topic for the quiz",
        source="Source material (optional)",
        count="Number of questions (default: 10)",
        difficulty="Difficulty level",
        types="Question types (comma-separated: multiple_choice,true_false,short_answer)"
    )
    @app_commands.choices(difficulty=[
        app_commands.Choice(name="Easy", value="easy"),
        app_commands.Choice(name="Medium", value="medium"),
        app_commands.Choice(name="Hard", value="hard"),
    ])
    async def quiz_command(
        self,
        interaction: discord.Interaction,
        topic: str,
        source: str = "",
        count: int = 10,
        difficulty: Literal["easy", "medium", "hard"] = "medium",
        types: str = "multiple_choice,true_false"
    ):
        """Generate a quiz."""
        await interaction.response.defer(thinking=True)
        
        agent = self.bot.agents.get(AgentType.QUIZMASTER)
        if not agent:
            await interaction.followup.send("❌ Quizmaster agent not available")
            return
        
        type_list = [t.strip() for t in types.split(",")]
        
        task_data = {
            "title": f"Quiz: {topic}",
            "topic": topic,
            "source": source,
            "question_count": min(max(count, 1), 50),
            "difficulty": difficulty,
            "question_types": type_list,
            "user_id": str(interaction.user.id),
            "channel_id": str(interaction.channel_id),
        }
        
        if isinstance(interaction.channel, discord.Thread):
            task_data["thread_id"] = str(interaction.channel.id)
        
        task_id = await agent.queue_task(task_data)
        
        embed = discord.Embed(
            title="🎯 Quiz Generation Started",
            description=f"**Topic:** {topic}\n**Questions:** {count}\n**Difficulty:** {difficulty}\n**Types:** {', '.join(type_list)}",
            color=discord.Color.purple()
        )
        embed.add_field(name="Task ID", value=task_id, inline=True)
        embed.add_field(name="Status", value="📋 Queued", inline=True)
        embed.set_footer(text="Check quizmaster-quizzes channel for results")
        
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="planner", description="Manage schedule with the Planner agent")
    @app_commands.describe(
        action="Action to perform",
        exam_name="Exam name (for add_exam/create_study_plan)",
        exam_date="Exam date (YYYY-MM-DD)",
        exam_time="Exam time (HH:MM)",
        days_until="Days until exam (for study plan)",
        hours_per_day="Study hours per day"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Show Schedule", value="show_schedule"),
        app_commands.Choice(name="Add Exam", value="add_exam"),
        app_commands.Choice(name="Create Study Plan", value="create_study_plan"),
        app_commands.Choice(name="Show Exams", value="show_exams"),
    ])
    async def planner_command(
        self,
        interaction: discord.Interaction,
        action: Literal["show_schedule", "add_exam", "create_study_plan", "show_exams"],
        exam_name: str = "",
        exam_date: str = "",
        exam_time: str = "",
        days_until: int = 14,
        hours_per_day: int = 2
    ):
        """Manage schedule and exams."""
        await interaction.response.defer(thinking=True)
        
        agent = self.bot.agents.get(AgentType.PLANNER)
        if not agent:
            await interaction.followup.send("❌ Planner agent not available")
            return
        
        task_data = {
            "title": f"Planner: {action.replace('_', ' ').title()}",
            "action": action,
            "user_id": str(interaction.user.id),
            "channel_id": str(interaction.channel_id),
        }
        
        if action == "add_exam":
            if not exam_name or not exam_date:
                await interaction.followup.send("❌ Exam name and date required for add_exam")
                return
            task_data.update({
                "exam_name": exam_name,
                "exam_date": exam_date,
                "exam_time": exam_time,
            })
        elif action == "create_study_plan":
            if not exam_name:
                await interaction.followup.send("❌ Exam name required for create_study_plan")
                return
            task_data.update({
                "exam_name": exam_name,
                "days_until": days_until,
                "hours_per_day": hours_per_day,
            })
        
        if isinstance(interaction.channel, discord.Thread):
            task_data["thread_id"] = str(interaction.channel.id)
        
        task_id = await agent.queue_task(task_data)
        
        embed = discord.Embed(
            title="📅 Planner Task Started",
            description=f"**Action:** {action.replace('_', ' ').title()}",
            color=discord.Color.orange()
        )
        embed.add_field(name="Task ID", value=task_id, inline=True)
        embed.add_field(name="Status", value="📋 Queued", inline=True)
        embed.set_footer(text="Check planner-schedule channel for results")
        
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="dev", description="Development operations with the Dev agent")
    @app_commands.describe(
        action="Action to perform",
        service="Service name (for logs/health_check)",
        lines="Number of log lines to retrieve"
    )
    @app_commands.choices(action=[
        app_commands.Choice(name="Deploy Dashboard", value="deploy_dashboard"),
        app_commands.Choice(name="Check Build", value="check_build"),
        app_commands.Choice(name="View Logs", value="view_logs"),
        app_commands.Choice(name="Health Check", value="health_check"),
    ])
    async def dev_command(
        self,
        interaction: discord.Interaction,
        action: Literal["deploy_dashboard", "check_build", "view_logs", "health_check"],
        service: str = "dashboard",
        lines: int = 50
    ):
        """Development and deployment operations."""
        await interaction.response.defer(thinking=True)
        
        agent = self.bot.agents.get(AgentType.DEV)
        if not agent:
            await interaction.followup.send("❌ Dev agent not available")
            return
        
        task_data = {
            "title": f"Dev: {action.replace('_', ' ').title()}",
            "action": action,
            "user_id": str(interaction.user.id),
            "channel_id": str(interaction.channel_id),
        }
        
        if action in ["view_logs", "health_check"]:
            task_data["service"] = service
        if action == "view_logs":
            task_data["lines"] = lines
        
        if isinstance(interaction.channel, discord.Thread):
            task_data["thread_id"] = str(interaction.channel.id)
        
        task_id = await agent.queue_task(task_data)
        
        embed = discord.Embed(
            title="⚙️ Dev Task Started",
            description=f"**Action:** {action.replace('_', ' ').title()}",
            color=discord.Color.dark_gray()
        )
        embed.add_field(name="Task ID", value=task_id, inline=True)
        embed.add_field(name="Status", value="📋 Queued", inline=True)
        embed.set_footer(text="Check dev-build/deployments/logs channels for results")
        
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="status", description="Get system status from Orchestrator")
    async def status_command(self, interaction: discord.Interaction):
        """Get overall system status."""
        await interaction.response.defer(thinking=True)
        
        agent = self.bot.agents.get(AgentType.ORCHESTRATOR)
        if not agent:
            await interaction.followup.send("❌ Orchestrator not available")
            return
        
        task_data = {
            "title": "System Status Check",
            "task_type": "status",
            "user_id": str(interaction.user.id),
            "channel_id": str(interaction.channel_id),
        }
        
        task_id = await agent.queue_task(task_data)
        
        embed = discord.Embed(
            title="📊 System Status Requested",
            description="Retrieving current system status...",
            color=discord.Color.blue()
        )
        embed.add_field(name="Task ID", value=task_id, inline=True)
        
        await interaction.followup.send(embed=embed)
    
    @app_commands.command(name="dashboard", description="Control the live dashboard")
    @app_commands.describe(action="Dashboard action")
    @app_commands.choices(action=[
        app_commands.Choice(name="Show", value="show"),
        app_commands.Choice(name="Refresh", value="refresh"),
    ])
    async def dashboard_command(
        self,
        interaction: discord.Interaction,
        action: Literal["show", "refresh"]
    ):
        """Control live dashboard."""
        if action == "refresh" and hasattr(self.bot, 'dashboard'):
            await self.bot.dashboard._update_dashboard()
            await interaction.response.send_message("🔄 Dashboard refresh triggered", ephemeral=True)
        else:
            await interaction.response.send_message(
                "📊 Dashboard is running in the live-dashboard channel", 
                ephemeral=True
            )


async def setup(bot: commands.Bot):
    await bot.add_cog(AgentCommands(bot))