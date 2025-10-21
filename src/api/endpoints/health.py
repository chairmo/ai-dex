# src/api/endpoints/health.py
from datetime import datetime
from typing import Dict, Any

class HealthEndpoints:
    """Health check API endpoints"""
    
    @staticmethod
    def health_check(bot) -> Dict[str, Any]:
        return {
            "status": "healthy" if bot.is_running else "stopped",
            "timestamp": datetime.now().isoformat(),
            "version": "1.0.0"
        }
    
    @staticmethod
    def detailed_health(bot) -> Dict[str, Any]:
        return {
            "bot_status": "running" if bot.is_running else "stopped",
            "uptime": bot.get_uptime() if hasattr(bot, 'get_uptime') else "unknown",
            "memory_usage": "TODO",  # Would implement actual memory monitoring
            "active_strategies": len(bot.strategy_runner.strategies) if hasattr(bot, 'strategy_runner') else 0,
            "last_trade_time": "TODO",  # Would track last trade timestamp
            "system_load": "TODO",  # Would implement system monitoring
            "timestamp": datetime.now().isoformat()
        }