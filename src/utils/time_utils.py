# src/utils/time_utils.py
from datetime import datetime, timedelta
import time
import asyncio
from typing import Callable, Optional
from .logger import Logging

logger = Logging.get_logger(__name__)

class TimeUtils:
    """
    Utility functions for time-related operations
    """
    
    @staticmethod
    def get_current_timestamp() -> int:
        """Get current timestamp in milliseconds"""
        return int(time.time() * 1000)
    
    @staticmethod
    def timestamp_to_datetime(timestamp: int) -> datetime:
        """Convert timestamp to datetime object"""
        return datetime.fromtimestamp(timestamp / 1000)
    
    @staticmethod
    def datetime_to_timestamp(dt: datetime) -> int:
        """Convert datetime to timestamp in milliseconds"""
        return int(dt.timestamp() * 1000)
    
    @staticmethod
    def format_duration(seconds: int) -> str:
        """Format duration in seconds to human readable string"""
        if seconds < 60:
            return f"{seconds}s"
        elif seconds < 3600:
            minutes = seconds // 60
            return f"{minutes}m {seconds % 60}s"
        elif seconds < 86400:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{hours}h {minutes}m"
        else:
            days = seconds // 86400
            hours = (seconds % 86400) // 3600
            return f"{days}d {hours}h"
    
    @staticmethod
    def is_market_hours() -> bool:
        """
        Check if current time is during crypto market hours
        Crypto markets are 24/7, but we might want to avoid low liquidity periods
        """
        now = datetime.utcnow()
        hour = now.hour
        
        # Avoid low liquidity periods (varies by exchange)
        # This is a simplified check
        low_liquidity_hours = {2, 3, 4}  # 2-5 AM UTC often has lower liquidity
        
        return hour not in low_liquidity_hours
    
    @staticmethod
    def get_next_interval(interval: str) -> datetime:
        """
        Get the next interval boundary time
        Supports: 1m, 5m, 15m, 1h, 4h, 1d
        """
        now = datetime.utcnow()
        
        if interval.endswith('m'):
            minutes = int(interval[:-1])
            current_minute = now.minute
            next_minute = ((current_minute // minutes) + 1) * minutes
            if next_minute >= 60:
                next_time = now.replace(hour=now.hour + 1, minute=0, second=0, microsecond=0)
            else:
                next_time = now.replace(minute=next_minute, second=0, microsecond=0)
                
        elif interval.endswith('h'):
            hours = int(interval[:-1])
            current_hour = now.hour
            next_hour = ((current_hour // hours) + 1) * hours
            if next_hour >= 24:
                next_time = now.replace(day=now.day + 1, hour=0, minute=0, second=0, microsecond=0)
            else:
                next_time = now.replace(hour=next_hour, minute=0, second=0, microsecond=0)
                
        elif interval == '1d':
            next_time = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
            
        else:
            raise ValueError(f"Unsupported interval: {interval}")
        
        return next_time
    
    @staticmethod
    async def wait_until(target_time: datetime):
        """Wait until a specific target time"""
        now = datetime.utcnow()
        wait_seconds = (target_time - now).total_seconds()
        
        if wait_seconds > 0:
            logger.debug(f"Waiting {wait_seconds:.1f} seconds until {target_time}")
            await asyncio.sleep(wait_seconds)
    
    @staticmethod
    def calculate_time_window(periods: int, interval: str) -> timedelta:
        """Calculate time window for given number of periods and interval"""
        if interval.endswith('m'):
            minutes = int(interval[:-1])
            return timedelta(minutes=periods * minutes)
        elif interval.endswith('h'):
            hours = int(interval[:-1])
            return timedelta(hours=periods * hours)
        elif interval.endswith('d'):
            days = int(interval[:-1])
            return timedelta(days=periods * days)
        else:
            raise ValueError(f"Unsupported interval: {interval}")

class Scheduler:
    """
    Advanced task scheduler for periodic operations
    """
    
    def __init__(self):
        self.tasks = []
    
    async def schedule_periodic(self, 
                              func: Callable, 
                              interval: int,
                              initial_delay: int = 0,
                              name: Optional[str] = None):
        """
        Schedule a function to run periodically
        interval: seconds between executions
        """
        if initial_delay > 0:
            await asyncio.sleep(initial_delay)
        
        task_name = name or func.__name__
        
        while True:
            try:
                start_time = time.time()
                await func()
                execution_time = time.time() - start_time
                
                # Adjust sleep time to maintain exact interval
                sleep_time = max(0, interval - execution_time)
                await asyncio.sleep(sleep_time)
                
            except asyncio.CancelledError:
                logger.info(f"Scheduled task {task_name} cancelled")
                break
            except Exception as e:
                logger.error(f"Error in scheduled task {task_name}: {e}")
                await asyncio.sleep(interval)  # Wait full interval on error
    
    async def schedule_daily(self, 
                           func: Callable, 
                           hour: int, 
                           minute: int = 0,
                           name: Optional[str] = None):
        """Schedule a function to run daily at specific time (UTC)"""
        while True:
            try:
                now = datetime.utcnow()
                target_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
                
                if now > target_time:
                    target_time += timedelta(days=1)
                
                await TimeUtils.wait_until(target_time)
                await func()
                
                # Wait until next day
                await asyncio.sleep(86400)  # 24 hours
                
            except asyncio.CancelledError:
                logger.info(f"Daily scheduled task {name or func.__name__} cancelled")
                break
            except Exception as e:
                logger.error(f"Error in daily scheduled task: {e}")
                await asyncio.sleep(3600)  # Wait 1 hour on error
    
    def stop_all(self):
        """Stop all scheduled tasks"""
        for task in self.tasks:
            if not task.done():
                task.cancel()