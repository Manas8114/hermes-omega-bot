# Hermes Omega Discord Bot

A comprehensive Discord bot implementing the Hermes Omega server structure with live dashboard, agent commands, file processing, and voice monitoring.

## Features

### 🎯 Mission Control
- **live-dashboard**: Continuously updating dashboard message showing system status, running tasks, agents, CPU/RAM
- **alerts**: Critical system alerts and notifications
- **activity-feed**: Real-time activity log
- **memory-log**: Persistent memory and decision logging

### 🎓 Student Companion
- **vault-files**: File upload handling with automatic processing queue
- **scholar-notes**: PDF extraction and note generation with progress tracking
- **quizmaster-quizzes**: Quiz generation from uploaded content
- **planner-schedule**: Exam and schedule management

### 🔬 Research
- **scout-briefs**: Research briefs with source tracking and confidence scores
- **market-intelligence**: Market research and intelligence gathering
- **trends**: Trend analysis and reporting

### ⚙️ Engineering
- **dev-build**: Build status and CI/CD monitoring
- **deployments**: Deployment tracking and status
- **logs**: System and application logs

### 🎮 Control Room
- **voice-monitoring**: Voice channel join/leave announcements with TTS

## Agent Commands

- `/scout <topic>` - Research a topic
- `/scholar <pdf>` - Create notes from uploaded PDF
- `/quiz <topic>` - Generate quiz from content
- `/planner <query>` - Show schedule/exams
- `/dev <action>` - Deploy dashboard or manage builds

## Architecture

```
hermes-omega/
├── bot.py                 # Main entry point
├── config.py              # Configuration management
├── dashboard/
│   ├── __init__.py
│   ├── live_dashboard.py  # Live updating dashboard
│   └── components.py      # Dashboard UI components
├── agents/
│   ├── __init__.py
│   ├── base.py            # Base agent class
│   ├── orchestrator.py    # Task orchestration
│   ├── scout.py           # Research agent
│   ├── scholar.py         # PDF processing agent
│   ├── quizmaster.py      # Quiz generation agent
│   ├── planner.py         # Schedule management agent
│   └── dev.py             # Deployment agent
├── commands/
│   ├── __init__.py
│   ├── slash_commands.py  # Discord slash commands
│   └── agent_commands.py  # Agent-specific commands
├── handlers/
│   ├── __init__.py
│   ├── file_handler.py    # File upload processing
│   ├── voice_handler.py   # Voice channel monitoring
│   └── thread_handler.py  # Agent thread management
├── utils/
│   ├── __init__.py
│   ├── embeds.py          # Discord embed builders
│   ├── formatting.py      # Text formatting utilities
│   └── tts.py             # Text-to-speech utilities
└── database/
    ├── __init__.py
    └── models.py          # Data models
```

## Setup

1. Copy `.env.example` to `.env` and fill in your Discord bot token
2. Install dependencies: `pip install -r requirements.txt`
3. Run: `python bot.py`

## Requirements

- Python 3.10+
- discord.py 2.3+
- PyMuPDF (fitz) for PDF processing
- edge-tts for voice announcements
- asyncio for async operations