#!/usr/bin/env python3
"""Test script to verify bot components work correctly."""

import asyncio
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

async def test_imports():
    """Test all imports work."""
    print("Testing imports...")
    
    try:
        from config import settings
        print("✓ config")
    except Exception as e:
        print(f"✗ config: {e}")
        return False
    
    try:
        from database import init_db, get_session, Task, AgentState
        print("✓ database")
    except Exception as e:
        print(f"✗ database: {e}")
        return False
    
    try:
        from dashboard import LiveDashboard, dashboard_data
        print("✓ dashboard")
    except Exception as e:
        print(f"✗ dashboard: {e}")
        return False
    
    try:
        from agents import (
            OrchestratorAgent, ScoutAgent, ScholarAgent,
            QuizMasterAgent, PlannerAgent, DevAgent, AgentType
        )
        print("✓ agents")
    except Exception as e:
        print(f"✗ agents: {e}")
        return False
    
    try:
        from handlers import FileHandler, VoiceHandler, ThreadHandler
        print("✓ handlers")
    except Exception as e:
        print(f"✗ handlers: {e}")
        return False
    
    try:
        from utils import (
            create_embed, format_duration, format_bytes,
            format_progress_bar, tts_manager
        )
        print("✓ utils")
    except Exception as e:
        print(f"✗ utils: {e}")
        return False
    
    try:
        import discord
        print("✓ discord.py")
    except Exception as e:
        print(f"✗ discord.py: {e}")
        return False
    
    return True


async def test_database():
    """Test database initialization."""
    print("\nTesting database...")
    
    try:
        from database import init_db
        await init_db()
        print("✓ Database initialized")
        return True
    except Exception as e:
        print(f"✗ Database: {e}")
        return False


async def test_agents():
    """Test agent creation."""
    print("\nTesting agents...")
    
    try:
        from agents import (
            OrchestratorAgent, ScoutAgent, ScholarAgent,
            QuizMasterAgent, PlannerAgent, DevAgent, AgentType
        )
        
        agents = {
            AgentType.ORCHESTRATOR: OrchestratorAgent,
            AgentType.SCOUT: ScoutAgent,
            AgentType.SCHOLAR: ScholarAgent,
            AgentType.QUIZMASTER: QuizMasterAgent,
            AgentType.PLANNER: PlannerAgent,
            AgentType.DEV: DevAgent,
        }
        
        for agent_type, agent_class in agents.items():
            agent = agent_class(agent_type)
            info = agent.get_status_info()
            print(f"✓ {info['name']}: {info['capabilities'][:2]}...")
        
        return True
    except Exception as e:
        print(f"✗ Agents: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_dashboard():
    """Test dashboard components."""
    print("\nTesting dashboard...")
    
    try:
        from dashboard.components import dashboard_data, SystemMetrics, AgentInfo, TaskInfo
        from database.models import AgentType, AgentStatus, TaskStatus
        
        # Test system metrics
        dashboard_data.update_system_metrics()
        print(f"✓ System metrics: CPU={dashboard_data.system_metrics.cpu_percent:.1f}%")
        
        # Test agent info
        agent = AgentInfo(AgentType.SCOUT, AgentStatus.IDLE)
        print(f"✓ Agent info: {agent.get_status_emoji()} {agent.agent_type.value}")
        
        # Test task info
        task = TaskInfo("test-1", "Test Task", AgentType.SCOUT, TaskStatus.IN_PROGRESS, 50)
        print(f"✓ Task info: {task.get_status_emoji()} {task.get_progress_bar()}")
        
        return True
    except Exception as e:
        print(f"✗ Dashboard: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_utils():
    """Test utility functions."""
    print("\nTesting utilities...")
    
    try:
        from utils.formatting import (
            format_duration, format_bytes, format_progress_bar,
            truncate, parse_time_string
        )
        from utils.embeds import create_embed, success_embed
        import discord
        
        # Test formatting
        assert format_duration(3661) == "1h 1m 1s"
        assert format_bytes(1024) == "1.0 KB"
        assert format_progress_bar(50) == "█████░░░░░"
        assert truncate("hello world", 8) == "hello..."
        assert parse_time_string("1h30m") == 5400
        
        # Test embeds
        embed = success_embed("Test", "Description")
        assert embed.title == "Test"
        assert embed.color == discord.Color.green()
        
        print("✓ All utility tests passed")
        return True
    except Exception as e:
        print(f"✗ Utilities: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests."""
    print("=" * 50)
    print("HERMES OMEGA - Component Tests")
    print("=" * 50)
    
    tests = [
        test_imports,
        test_database,
        test_agents,
        test_dashboard,
        test_utils,
    ]
    
    results = []
    for test in tests:
        try:
            result = await test()
            results.append(result)
        except Exception as e:
            print(f"✗ {test.__name__} failed with exception: {e}")
            results.append(False)
    
    print("\n" + "=" * 50)
    print("TEST SUMMARY")
    print("=" * 50)
    
    passed = sum(results)
    total = len(results)
    
    for i, (test, result) in enumerate(zip(tests, results)):
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {test.__name__}: {status}")
    
    print(f"\nTotal: {passed}/{total} passed")
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n❌ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)