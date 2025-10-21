"""
Real-time Trading Monitor
"""

import asyncio
import time
from typing import Dict, List
from datetime import datetime, timedelta
import psutil
import GPUtil

from src.core.config import config
from src.utils.logger import setup_logger

class TradingMonitor:
    """
    Real-time monitoring of trading bot performance and system health
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Monitoring state
        self.metrics_history = []
        self.alert_history = []
        self.performance_metrics = {}
        self.system_metrics = {}
        
        # Monitoring intervals
        self.metrics_interval = 30  # seconds
        self.health_check_interval = 60  # seconds
        
        # Thresholds for alerts
        self.alert_thresholds = {
            'cpu_usage': 80,  # %
            'memory_usage': 85,  # %
            'disk_usage': 90,  # %
            'response_time': 5,  # seconds
            'error_rate': 5,  # % of requests
            'portfolio_drawdown': 10,  # %
            'position_risk': 15,  # %
        }
        
    async def real_time_monitoring(self, bot_instance):
        """
        Start real-time monitoring of the trading bot
        
        Args:
            bot_instance: The trading bot instance to monitor
        """
        self.logger.info("Starting real-time monitoring...")
        
        while getattr(bot_instance, 'is_running', False):
            try:
                # Collect metrics
                await self.collect_metrics(bot_instance)
                
                # Check system health
                await self.check_system_health()
                
                # Check trading performance
                await self.check_trading_performance(bot_instance)
                
                # Generate alerts if needed
                await self.generate_alerts()
                
                # Store metrics history
                await self.store_metrics()
                
                await asyncio.sleep(self.metrics_interval)
                
            except Exception as e:
                self.logger.error(f"Monitoring error: {e}")
                await asyncio.sleep(10)  # Wait before retry
    
    async def collect_metrics(self, bot_instance):
        """Collect comprehensive metrics from bot and system"""
        try:
            # System metrics
            self.system_metrics = await self.get_system_metrics()
            
            # Bot metrics
            bot_status = bot_instance.get_status()
            portfolio_status = await bot_instance.portfolio.get_status()
            risk_metrics = bot_instance.risk_manager.get_risk_metrics()
            
            # Trading metrics
            trading_metrics = {
                'bot_status': bot_status,
                'portfolio_status': portfolio_status,
                'risk_metrics': risk_metrics,
                'timestamp': datetime.now(),
                'iteration_count': getattr(bot_instance, 'iteration_count', 0),
                'open_positions': len(getattr(bot_instance, 'open_positions', [])),
                'total_trades': len(getattr(bot_instance, 'trade_history', []))
            }
            
            # Combine all metrics
            self.performance_metrics = {
                'system': self.system_metrics,
                'trading': trading_metrics,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Metrics collection failed: {e}")
    
    async def get_system_metrics(self) -> Dict:
        """Collect system performance metrics"""
        try:
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = disk.percent
            
            # Network I/O
            net_io = psutil.net_io_counters()
            
            # GPU metrics (if available)
            gpu_metrics = await self.get_gpu_metrics()
            
            return {
                'cpu_usage_percent': cpu_percent,
                'memory_usage_percent': memory_percent,
                'disk_usage_percent': disk_percent,
                'network_bytes_sent': net_io.bytes_sent,
                'network_bytes_recv': net_io.bytes_recv,
                'gpu_metrics': gpu_metrics,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.warning(f"System metrics collection failed: {e}")
            return {}
    
    async def get_gpu_metrics(self) -> Dict:
        """Get GPU metrics if available"""
        try:
            gpus = GPUtil.getGPUs()
            if gpus:
                gpu = gpus[0]  # Use first GPU
                return {
                    'gpu_usage_percent': gpu.load * 100,
                    'gpu_memory_percent': gpu.memoryUtil * 100,
                    'gpu_temperature': gpu.temperature
                }
            return {}
        except:
            return {}  # GPU metrics not available
    
    async def check_system_health(self):
        """Check system health and generate alerts if needed"""
        try:
            system_metrics = self.system_metrics
            
            # Check CPU usage
            if system_metrics.get('cpu_usage_percent', 0) > self.alert_thresholds['cpu_usage']:
                await self.trigger_alert(
                    'HIGH_CPU_USAGE',
                    f"CPU usage is high: {system_metrics['cpu_usage_percent']:.1f}%",
                    'SYSTEM'
                )
            
            # Check memory usage
            if system_metrics.get('memory_usage_percent', 0) > self.alert_thresholds['memory_usage']:
                await self.trigger_alert(
                    'HIGH_MEMORY_USAGE',
                    f"Memory usage is high: {system_metrics['memory_usage_percent']:.1f}%",
                    'SYSTEM'
                )
            
            # Check disk usage
            if system_metrics.get('disk_usage_percent', 0) > self.alert_thresholds['disk_usage']:
                await self.trigger_alert(
                    'HIGH_DISK_USAGE',
                    f"Disk usage is high: {system_metrics['disk_usage_percent']:.1f}%",
                    'SYSTEM'
                )
                
        except Exception as e:
            self.logger.error(f"System health check failed: {e}")
    
    async def check_trading_performance(self, bot_instance):
        """Check trading performance and generate alerts"""
        try:
            portfolio_status = await bot_instance.portfolio.get_status()
            risk_metrics = bot_instance.risk_manager.get_risk_metrics()
            
            # Check portfolio drawdown
            current_value = portfolio_status.get('portfolio_value', 0)
            initial_balance = portfolio_status.get('initial_balance', current_value)
            
            if initial_balance > 0:
                drawdown = (initial_balance - current_value) / initial_balance * 100
                if drawdown > self.alert_thresholds['portfolio_drawdown']:
                    await self.trigger_alert(
                        'HIGH_DRAWDOWN',
                        f"Portfolio drawdown: {drawdown:.1f}%",
                        'TRADING'
                    )
            
            # Check daily loss limit
            daily_pnl = risk_metrics.get('daily_pnl', 0)
            if daily_pnl < -0.05:  # 5% daily loss
                await self.trigger_alert(
                    'DAILY_LOSS_LIMIT',
                    f"Approaching daily loss limit: {daily_pnl:.2%}",
                    'RISK'
                )
            
            # Check position concentration
            open_positions = len(getattr(bot_instance, 'open_positions', []))
            if open_positions > config.get('trading.max_open_positions', 5) * 0.8:
                await self.trigger_alert(
                    'HIGH_POSITION_COUNT',
                    f"High number of open positions: {open_positions}",
                    'RISK'
                )
                
        except Exception as e:
            self.logger.error(f"Trading performance check failed: {e}")
    
    async def trigger_alert(self, alert_type: str, message: str, category: str):
        """Trigger an alert"""
        try:
            alert = {
                'id': f"alert_{len(self.alert_history)}_{int(time.time())}",
                'type': alert_type,
                'message': message,
                'category': category,
                'timestamp': datetime.now(),
                'severity': self.determine_alert_severity(alert_type),
                'acknowledged': False
            }
            
            self.alert_history.append(alert)
            
            # Log alert
            self.logger.warning(f"ALERT [{category}] {alert_type}: {message}")
            
            # Send to alert system (would integrate with email/telegram/etc.)
            await self.send_alert_notification(alert)
            
        except Exception as e:
            self.logger.error(f"Alert triggering failed: {e}")
    
    def determine_alert_severity(self, alert_type: str) -> str:
        """Determine alert severity based on type"""
        critical_alerts = ['HIGH_DRAWDOWN', 'DAILY_LOSS_LIMIT', 'SYSTEM_FAILURE']
        warning_alerts = ['HIGH_CPU_USAGE', 'HIGH_MEMORY_USAGE', 'HIGH_POSITION_COUNT']
        
        if alert_type in critical_alerts:
            return 'CRITICAL'
        elif alert_type in warning_alerts:
            return 'WARNING'
        else:
            return 'INFO'
    
    async def send_alert_notification(self, alert: Dict):
        """Send alert notification through configured channels"""
        try:
            # This would integrate with various notification systems
            # For now, just log to console and file
            
            if alert['severity'] in ['CRITICAL', 'WARNING']:
                # In production, this would send emails, Telegram messages, etc.
                self.logger.critical(f"NOTIFICATION REQUIRED: {alert['message']}")
                
        except Exception as e:
            self.logger.error(f"Alert notification failed: {e}")
    
    async def generate_alerts(self):
        """Generate alerts based on current metrics"""
        # Additional alert generation logic can be added here
        pass
    
    async def store_metrics(self):
        """Store metrics history"""
        try:
            if self.performance_metrics:
                self.metrics_history.append(self.performance_metrics.copy())
                
                # Keep only last 1000 records
                if len(self.metrics_history) > 1000:
                    self.metrics_history = self.metrics_history[-1000:]
                    
        except Exception as e:
            self.logger.error(f"Metrics storage failed: {e}")
    
    async def get_monitoring_summary(self) -> Dict:
        """Get current monitoring summary"""
        try:
            return {
                'system_metrics': self.system_metrics,
                'performance_metrics': self.performance_metrics.get('trading', {}),
                'active_alerts': [alert for alert in self.alert_history if not alert.get('acknowledged', False)],
                'metrics_history_count': len(self.metrics_history),
                'alert_history_count': len(self.alert_history)
            }
        except Exception as e:
            self.logger.error(f"Monitoring summary failed: {e}")
            return {}
    
    async def acknowledge_alert(self, alert_id: str):
        """Acknowledge an alert"""
        for alert in self.alert_history:
            if alert['id'] == alert_id:
                alert['acknowledged'] = True
                alert['acknowledged_at'] = datetime.now()
                break
    
    async def cleanup(self):
        """Cleanup monitoring resources"""
        self.logger.info("Monitoring system cleaned up")