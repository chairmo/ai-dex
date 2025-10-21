"""
System Health Checker for trading bot components
"""

import asyncio
import socket
from typing import Dict, List
from datetime import datetime

from src.core.config import config
from src.utils.logger import setup_logger

class HealthChecker:
    """
    Comprehensive health checking for all bot components
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Health check intervals
        self.check_interval = 300  # 5 minutes
        self.last_health_check = None
        
        # Component status
        self.component_status = {}
        self.health_history = []
        
    async def start_health_monitoring(self, bot_instance):
        """
        Start continuous health monitoring
        
        Args:
            bot_instance: Trading bot instance
        """
        self.logger.info("Starting health monitoring...")
        
        while getattr(bot_instance, 'is_running', False):
            try:
                health_status = await self.perform_health_check(bot_instance)
                
                # Store health history
                self.health_history.append({
                    'timestamp': datetime.now(),
                    'status': health_status,
                    'overall_health': self.calculate_overall_health(health_status)
                })
                
                # Keep only last 100 records
                if len(self.health_history) > 100:
                    self.health_history = self.health_history[-100:]
                
                # Log health status
                if health_status['overall_status'] != 'HEALTHY':
                    self.logger.warning(f"System health issue: {health_status['overall_status']}")
                
                await asyncio.sleep(self.check_interval)
                
            except Exception as e:
                self.logger.error(f"Health monitoring error: {e}")
                await asyncio.sleep(60)  # Wait before retry
    
    async def perform_health_check(self, bot_instance) -> Dict:
        """
        Perform comprehensive health check
        
        Args:
            bot_instance: Trading bot instance
            
        Returns:
            Health status dictionary
        """
        try:
            health_checks = {}
            
            # System health checks
            health_checks['system'] = await self.check_system_health()
            
            # Network health checks
            health_checks['network'] = await self.check_network_connectivity()
            
            # API health checks
            health_checks['apis'] = await self.check_external_apis()
            
            # Bot component health checks
            health_checks['bot_components'] = await self.check_bot_components(bot_instance)
            
            # Database health checks
            health_checks['database'] = await self.check_database_health()
            
            # Overall status
            overall_status = self.determine_overall_status(health_checks)
            
            health_status = {
                'timestamp': datetime.now(),
                'health_checks': health_checks,
                'overall_status': overall_status,
                'details': await self.generate_health_details(health_checks)
            }
            
            self.last_health_check = datetime.now()
            
            return health_status
            
        except Exception as e:
            self.logger.error(f"Health check failed: {e}")
            return {
                'timestamp': datetime.now(),
                'health_checks': {},
                'overall_status': 'UNKNOWN',
                'details': f'Health check error: {str(e)}'
            }
    
    async def check_system_health(self) -> Dict:
        """Check system resource health"""
        try:
            import psutil
            
            checks = {}
            
            # CPU usage
            cpu_percent = psutil.cpu_percent(interval=1)
            checks['cpu'] = {
                'status': 'HEALTHY' if cpu_percent < 80 else 'WARNING' if cpu_percent < 95 else 'CRITICAL',
                'value': cpu_percent,
                'threshold': 80
            }
            
            # Memory usage
            memory = psutil.virtual_memory()
            memory_percent = memory.percent
            checks['memory'] = {
                'status': 'HEALTHY' if memory_percent < 85 else 'WARNING' if memory_percent < 95 else 'CRITICAL',
                'value': memory_percent,
                'threshold': 85
            }
            
            # Disk usage
            disk = psutil.disk_usage('/')
            disk_percent = disk.percent
            checks['disk'] = {
                'status': 'HEALTHY' if disk_percent < 90 else 'WARNING' if disk_percent < 98 else 'CRITICAL',
                'value': disk_percent,
                'threshold': 90
            }
            
            # Process count
            process_count = len(psutil.pids())
            checks['processes'] = {
                'status': 'HEALTHY' if process_count < 500 else 'WARNING',
                'value': process_count,
                'threshold': 500
            }
            
            return {
                'status': self.aggregate_status([check['status'] for check in checks.values()]),
                'checks': checks
            }
            
        except Exception as e:
            self.logger.error(f"System health check failed: {e}")
            return {'status': 'UNKNOWN', 'error': str(e)}
    
    async def check_network_connectivity(self) -> Dict:
        """Check network connectivity to essential services"""
        try:
            checks = {}
            
            # Test internet connectivity
            try:
                socket.create_connection(("8.8.8.8", 53), timeout=5)
                checks['internet'] = {'status': 'HEALTHY', 'latency': 'N/A'}
            except:
                checks['internet'] = {'status': 'CRITICAL', 'error': 'No internet connection'}
            
            # Test blockchain RPC connectivity
            rpc_url = config.get_rpc_url()
            try:
                import requests
                response = requests.post(rpc_url, json={
                    "jsonrpc": "2.0",
                    "method": "eth_blockNumber",
                    "params": [],
                    "id": 1
                }, timeout=10)
                if response.status_code == 200:
                    checks['blockchain_rpc'] = {'status': 'HEALTHY', 'response_time': response.elapsed.total_seconds()}
                else:
                    checks['blockchain_rpc'] = {'status': 'CRITICAL', 'error': f'HTTP {response.status_code}'}
            except Exception as e:
                checks['blockchain_rpc'] = {'status': 'CRITICAL', 'error': str(e)}
            
            # Test external API connectivity
            apis_to_check = [
                ('coingecko', 'https://api.coingecko.com/api/v3/ping'),
                ('thegraph', 'https://api.thegraph.com/subgraphs/name/uniswap/uniswap-v2')
            ]
            
            for api_name, api_url in apis_to_check:
                try:
                    response = requests.get(api_url, timeout=10)
                    if response.status_code == 200:
                        checks[api_name] = {'status': 'HEALTHY', 'response_time': response.elapsed.total_seconds()}
                    else:
                        checks[api_name] = {'status': 'WARNING', 'error': f'HTTP {response.status_code}'}
                except Exception as e:
                    checks[api_name] = {'status': 'WARNING', 'error': str(e)}
            
            return {
                'status': self.aggregate_status([check['status'] for check in checks.values()]),
                'checks': checks
            }
            
        except Exception as e:
            self.logger.error(f"Network health check failed: {e}")
            return {'status': 'UNKNOWN', 'error': str(e)}
    
    async def check_external_apis(self) -> Dict:
        """Check external API status and rate limits"""
        try:
            checks = {}
            import requests
            
            # CoinGecko API status
            try:
                response = requests.get('https://api.coingecko.com/api/v3/ping', timeout=10)
                if response.status_code == 200:
                    checks['coingecko'] = {'status': 'HEALTHY', 'message': 'API responsive'}
                else:
                    checks['coingecko'] = {'status': 'WARNING', 'error': f'HTTP {response.status_code}'}
            except Exception as e:
                checks['coingecko'] = {'status': 'WARNING', 'error': str(e)}
            
            # The Graph API status
            try:
                response = requests.post(
                    'https://api.thegraph.com/subgraphs/name/uniswap/uniswap-v2',
                    json={'query': '{ __schema { types { name } } }'},
                    timeout=10
                )
                if response.status_code == 200:
                    checks['thegraph'] = {'status': 'HEALTHY', 'message': 'API responsive'}
                else:
                    checks['thegraph'] = {'status': 'WARNING', 'error': f'HTTP {response.status_code}'}
            except Exception as e:
                checks['thegraph'] = {'status': 'WARNING', 'error': str(e)}
            
            return {
                'status': self.aggregate_status([check['status'] for check in checks.values()]),
                'checks': checks
            }
            
        except Exception as e:
            self.logger.error(f"External API check failed: {e}")
            return {'status': 'UNKNOWN', 'error': str(e)}
    
    async def check_bot_components(self, bot_instance) -> Dict:
        """Check health of bot components"""
        try:
            checks = {}
            
            # Check if bot is running
            checks['bot_running'] = {
                'status': 'HEALTHY' if getattr(bot_instance, 'is_running', False) else 'CRITICAL',
                'value': getattr(bot_instance, 'is_running', False)
            }
            
            # Check iteration count
            iteration_count = getattr(bot_instance, 'iteration_count', 0)
            checks['iterations'] = {
                'status': 'HEALTHY' if iteration_count > 0 else 'WARNING',
                'value': iteration_count
            }
            
            # Check portfolio manager
            try:
                portfolio_status = await bot_instance.portfolio.get_status()
                checks['portfolio'] = {
                    'status': 'HEALTHY',
                    'value': portfolio_status.get('portfolio_value', 0)
                }
            except Exception as e:
                checks['portfolio'] = {
                    'status': 'CRITICAL',
                    'error': str(e)
                }
            
            # Check risk manager
            try:
                risk_metrics = bot_instance.risk_manager.get_risk_metrics()
                checks['risk_manager'] = {
                    'status': 'HEALTHY',
                    'value': 'Operational'
                }
            except Exception as e:
                checks['risk_manager'] = {
                    'status': 'CRITICAL',
                    'error': str(e)
                }
            
            # Check data feeder
            try:
                market_data = await bot_instance.data_feeder.get_market_data()
                checks['data_feeder'] = {
                    'status': 'HEALTHY' if market_data else 'WARNING',
                    'value': 'Data available' if market_data else 'No data'
                }
            except Exception as e:
                checks['data_feeder'] = {
                    'status': 'CRITICAL',
                    'error': str(e)
                }
            
            return {
                'status': self.aggregate_status([check['status'] for check in checks.values()]),
                'checks': checks
            }
            
        except Exception as e:
            self.logger.error(f"Bot components check failed: {e}")
            return {'status': 'UNKNOWN', 'error': str(e)}
    
    async def check_database_health(self) -> Dict:
        """Check database connectivity and performance"""
        try:
            checks = {}
            
            # This would check actual database connections
            # For now, simulate checks
            
            checks['connection'] = {'status': 'HEALTHY', 'value': 'Simulated'}
            checks['performance'] = {'status': 'HEALTHY', 'value': 'Simulated'}
            
            return {
                'status': self.aggregate_status([check['status'] for check in checks.values()]),
                'checks': checks
            }
            
        except Exception as e:
            self.logger.error(f"Database health check failed: {e}")
            return {'status': 'UNKNOWN', 'error': str(e)}
    
    def aggregate_status(self, status_list: List[str]) -> str:
        """Aggregate multiple status checks into overall status"""
        if not status_list:
            return 'UNKNOWN'
        
        if 'CRITICAL' in status_list:
            return 'CRITICAL'
        elif 'WARNING' in status_list:
            return 'WARNING'
        elif all(status == 'HEALTHY' for status in status_list):
            return 'HEALTHY'
        else:
            return 'UNKNOWN'
    
    def determine_overall_status(self, health_checks: Dict) -> str:
        """Determine overall system health status"""
        component_statuses = [check.get('status', 'UNKNOWN') for check in health_checks.values()]
        return self.aggregate_status(component_statuses)
    
    async def generate_health_details(self, health_checks: Dict) -> str:
        """Generate detailed health report"""
        try:
            details = []
            
            for component, check in health_checks.items():
                status = check.get('status', 'UNKNOWN')
                details.append(f"{component.upper()}: {status}")
                
                # Add sub-check details for warnings and critical issues
                if status in ['WARNING', 'CRITICAL']:
                    sub_checks = check.get('checks', {})
                    for sub_name, sub_check in sub_checks.items():
                        if sub_check.get('status') in ['WARNING', 'CRITICAL']:
                            details.append(f"  - {sub_name}: {sub_check.get('status')} - {sub_check.get('error', 'No details')}")
            
            return '\n'.join(details)
            
        except Exception as e:
            return f"Error generating health details: {str(e)}"
    
    def calculate_overall_health(self, health_status: Dict) -> float:
        """Calculate overall health score (0-100)"""
        try:
            health_checks = health_status.get('health_checks', {})
            total_checks = 0
            healthy_checks = 0
            
            for component, check in health_checks.items():
                sub_checks = check.get('checks', {})
                for sub_check in sub_checks.values():
                    total_checks += 1
                    if sub_check.get('status') == 'HEALTHY':
                        healthy_checks += 1
            
            if total_checks == 0:
                return 0.0
            
            return (healthy_checks / total_checks) * 100
            
        except Exception as e:
            self.logger.error(f"Health score calculation failed: {e}")
            return 0.0
    
    async def get_health_summary(self) -> Dict:
        """Get current health summary"""
        try:
            if not self.health_history:
                return {'status': 'UNKNOWN', 'message': 'No health checks performed'}
            
            latest_health = self.health_history[-1]
            
            return {
                'overall_status': latest_health['status']['overall_status'],
                'health_score': latest_health['overall_health'],
                'last_check': latest_health['timestamp'],
                'component_status': latest_health['status']['health_checks']
            }
            
        except Exception as e:
            self.logger.error(f"Health summary failed: {e}")
            return {'status': 'UNKNOWN', 'error': str(e)}