"""
Monitoring Dashboard for real-time bot visualization
"""

from typing import Dict, List
from datetime import datetime
import json

from src.utils.logger import setup_logger

class MonitoringDashboard:
    """
    Real-time monitoring dashboard for trading bot
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Dashboard state
        self.dashboard_data = {}
        self.update_callbacks = []
        
    async def initialize_dashboard(self, bot_instance):
        """Initialize the monitoring dashboard"""
        self.logger.info("Initializing monitoring dashboard...")
        
        # Initial dashboard setup
        self.dashboard_data = {
            'last_updated': datetime.now(),
            'bot_status': {},
            'portfolio_overview': {},
            'trading_metrics': {},
            'system_metrics': {},
            'alerts': [],
            'health_status': {}
        }
    
    async def update_dashboard(self, bot_instance, monitor_instance, health_checker):
        """Update dashboard with latest data"""
        try:
            # Get latest data from components
            bot_status = bot_instance.get_status()
            portfolio_status = await bot_instance.portfolio.get_status()
            monitoring_summary = await monitor_instance.get_monitoring_summary()
            health_summary = await health_checker.get_health_summary()
            
            # Update dashboard data
            self.dashboard_data.update({
                'last_updated': datetime.now(),
                'bot_status': {
                    'is_running': getattr(bot_instance, 'is_running', False),
                    'iteration_count': getattr(bot_instance, 'iteration_count', 0),
                    'start_time': getattr(bot_instance, 'start_time'),
                    'open_positions': len(getattr(bot_instance, 'open_positions', [])),
                    'total_trades': len(getattr(bot_instance, 'trade_history', []))
                },
                'portfolio_overview': {
                    'current_value': portfolio_status.get('portfolio_value', 0),
                    'cash_balance': portfolio_status.get('cash_balance', 0),
                    'total_return': portfolio_status.get('total_return', 0),
                    'total_return_percentage': portfolio_status.get('total_return_percentage', 0),
                    'open_positions': portfolio_status.get('open_positions', 0)
                },
                'trading_metrics': {
                    'win_rate': portfolio_status.get('win_rate', 0),
                    'sharpe_ratio': getattr(bot_instance, 'performance_metrics', {}).get('sharpe_ratio', 0),
                    'max_drawdown': getattr(bot_instance, 'performance_metrics', {}).get('max_drawdown', 0),
                    'daily_pnl': getattr(bot_instance, 'risk_manager', {}).get_risk_metrics().get('daily_pnl', 0)
                },
                'system_metrics': monitoring_summary.get('system_metrics', {}),
                'alerts': monitoring_summary.get('active_alerts', []),
                'health_status': health_summary
            })
            
            # Notify update callbacks
            await self.notify_update_callbacks()
            
        except Exception as e:
            self.logger.error(f"Dashboard update failed: {e}")
    
    async def notify_update_callbacks(self):
        """Notify registered callbacks of dashboard updates"""
        for callback in self.update_callbacks:
            try:
                await callback(self.dashboard_data)
            except Exception as e:
                self.logger.error(f"Dashboard callback failed: {e}")
    
    def register_update_callback(self, callback):
        """Register callback for dashboard updates"""
        self.update_callbacks.append(callback)
    
    async def get_dashboard_data(self) -> Dict:
        """Get current dashboard data"""
        return self.dashboard_data
    
    async def generate_dashboard_report(self) -> Dict:
        """Generate comprehensive dashboard report"""
        try:
            report = {
                'timestamp': datetime.now(),
                'summary': await self.generate_summary(),
                'detailed_metrics': self.dashboard_data,
                'recommendations': await self.generate_recommendations()
            }
            
            return report
            
        except Exception as e:
            self.logger.error(f"Dashboard report generation failed: {e}")
            return {'error': str(e)}
    
    async def generate_summary(self) -> Dict:
        """Generate executive summary"""
        try:
            data = self.dashboard_data
            
            return {
                'bot_status': 'ACTIVE' if data['bot_status'].get('is_running') else 'INACTIVE',
                'portfolio_value': data['portfolio_overview'].get('current_value', 0),
                'total_return_percentage': data['portfolio_overview'].get('total_return_percentage', 0),
                'health_status': data['health_status'].get('overall_status', 'UNKNOWN'),
                'active_alerts': len(data['alerts']),
                'system_health': data['health_status'].get('health_score', 0),
                'trading_performance': self.assess_trading_performance(data)
            }
            
        except Exception as e:
            self.logger.error(f"Summary generation failed: {e}")
            return {}
    
    def assess_trading_performance(self, data: Dict) -> str:
        """Assess overall trading performance"""
        try:
            return_percentage = data['portfolio_overview'].get('total_return_percentage', 0)
            win_rate = data['trading_metrics'].get('win_rate', 0)
            sharpe_ratio = data['trading_metrics'].get('sharpe_ratio', 0)
            
            if return_percentage > 10 and win_rate > 60 and sharpe_ratio > 1.0:
                return 'EXCELLENT'
            elif return_percentage > 5 and win_rate > 55 and sharpe_ratio > 0.5:
                return 'GOOD'
            elif return_percentage > 0 and win_rate > 50:
                return 'FAIR'
            else:
                return 'POOR'
                
        except Exception as e:
            self.logger.error(f"Performance assessment failed: {e}")
            return 'UNKNOWN'
    
    async def generate_recommendations(self) -> List[Dict]:
        """Generate recommendations based on current state"""
        recommendations = []
        
        try:
            data = self.dashboard_data
            
            # Check portfolio concentration
            open_positions = data['bot_status'].get('open_positions', 0)
            if open_positions > 10:
                recommendations.append({
                    'type': 'PORTFOLIO',
                    'priority': 'MEDIUM',
                    'message': 'Consider reducing position count for better risk management',
                    'action': 'REVIEW_POSITIONS'
                })
            
            # Check system health
            health_score = data['health_status'].get('health_score', 0)
            if health_score < 80:
                recommendations.append({
                    'type': 'SYSTEM',
                    'priority': 'HIGH',
                    'message': f'System health score is low: {health_score:.1f}%',
                    'action': 'CHECK_SYSTEM'
                })
            
            # Check active alerts
            active_alerts = len(data['alerts'])
            if active_alerts > 5:
                recommendations.append({
                    'type': 'ALERTS',
                    'priority': 'HIGH',
                    'message': f'High number of active alerts: {active_alerts}',
                    'action': 'REVIEW_ALERTS'
                })
            
            # Check trading performance
            performance = self.assess_trading_performance(data)
            if performance in ['POOR', 'FAIR']:
                recommendations.append({
                    'type': 'TRADING',
                    'priority': 'MEDIUM',
                    'message': f'Trading performance is {performance}. Consider strategy review',
                    'action': 'REVIEW_STRATEGY'
                })
            
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Recommendations generation failed: {e}")
            return []
    
    async def export_dashboard_data(self, format: str = 'json') -> str:
        """Export dashboard data in specified format"""
        try:
            if format == 'json':
                return json.dumps(self.dashboard_data, default=str, indent=2)
            else:
                raise ValueError(f"Unsupported format: {format}")
                
        except Exception as e:
            self.logger.error(f"Dashboard export failed: {e}")
            return f"Export error: {str(e)}"