"""
Main AI DEX Trading Bot class
"""

import asyncio
import signal
import sys
import time
from typing import Dict, List, Optional
from datetime import datetime

from .config import config
from .constants import TradingAction, RiskLevel
from src.ai.analyzer import AITradingAnalyzer
from src.dex.smart_router import SmartOrderRouter
from src.risk.risk_manager import AdvancedRiskManager
from src.portfolio.portfolio_manager import PortfolioManager
from src.data.data_feeder import MarketDataFeeder
from src.monitoring.monitor import TradingMonitor
from src.utils.logger import setup_logger

class AIDEXTradingBot:
    """
    Main AI-powered DEX Trading Bot
    """
    
    def __init__(self, config_path: Optional[str] = None):
        self.logger = setup_logger(__name__)
        self.config = config
        self.is_running = False
        self.iteration_count = 0
        self.start_time = None
        
        # Initialize components
        self.setup_components()
        
        # Setup signal handlers
        self.setup_signal_handlers()
    
    def setup_components(self):
        """Initialize all bot components"""
        self.logger.info("Initializing trading bot components...")
        
        # Core components
        self.data_feeder = MarketDataFeeder()
        self.analyzer = AITradingAnalyzer()
        self.router = SmartOrderRouter(self.config.get_rpc_url())
        self.risk_manager = AdvancedRiskManager()
        self.portfolio = PortfolioManager()
        self.monitor = TradingMonitor()
        
        # Trading state
        self.open_positions = []
        self.trade_history = []
        self.performance_metrics = {}
        
        self.logger.info("✅ Trading bot components initialized")
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        asyncio.create_task(self.stop())
    
    async def start(self):
        """Start the trading bot"""
        if self.is_running:
            self.logger.warning("Bot is already running")
            return
        
        self.logger.info("🚀 Starting AI DEX Trading Bot...")
        self.is_running = True
        self.start_time = datetime.now()
        self.iteration_count = 0
        
        try:
            # Initialize components
            await self.data_feeder.initialize()
            await self.portfolio.initialize()
            
            # Start monitoring
            asyncio.create_task(self.monitor.real_time_monitoring(self))
            
            # Main trading loop
            await self.trading_loop()
            
        except Exception as e:
            self.logger.error(f"Error in bot startup: {e}")
            await self.stop()
    
    async def trading_loop(self):
        """Main trading loop"""
        self.logger.info("Starting main trading loop...")
        
        while self.is_running:
            try:
                start_iteration = time.time()
                
                # Execute trading cycle
                await self.execute_trading_cycle()
                
                # Calculate iteration duration
                iteration_duration = time.time() - start_iteration
                sleep_time = max(1, self.config.get('trading.check_interval', 60) - iteration_duration)
                
                # Log iteration info
                self.iteration_count += 1
                if self.iteration_count % 10 == 0:
                    self.logger.info(f"Iteration {self.iteration_count} completed in {iteration_duration:.2f}s")
                
                await asyncio.sleep(sleep_time)
                
            except Exception as e:
                self.logger.error(f"Error in trading loop: {e}")
                await asyncio.sleep(60)  # Wait before retry
    
    async def execute_trading_cycle(self):
        """Execute a single trading cycle"""
        try:
            # 1. Fetch market data
            market_data = await self.data_feeder.get_market_data()
            
            # 2. AI Analysis
            analysis_result = await self.analyzer.analyze_market_data(market_data)
            
            # 3. Portfolio check
            portfolio_status = await self.portfolio.get_status()
            
            # 4. Risk management check
            risk_assessment = await self.risk_manager.assess_trade_risk(
                analysis_result, portfolio_status
            )
            
            # 5. Execute trading decision
            if risk_assessment['approved'] and analysis_result['action'] != TradingAction.HOLD:
                await self.execute_trade(analysis_result, risk_assessment)
            
            # 6. Update performance metrics
            await self.update_performance_metrics()
            
        except Exception as e:
            self.logger.error(f"Error in trading cycle: {e}")
            raise
    
    async def execute_trade(self, signal: Dict, risk_assessment: Dict):
        """Execute a trade based on AI signal and risk assessment"""
        try:
            self.logger.info(f"Executing trade: {signal['action']} with size {risk_assessment['position_size']}")
            
            if self.config.get('trading.paper_trading', True):
                # Paper trading - simulate execution
                trade_result = await self.simulate_trade_execution(signal, risk_assessment)
            else:
                # Real trading
                trade_result = await self.router.execute_trade(signal, risk_assessment)
            
            # Update portfolio
            await self.portfolio.update_position(trade_result)
            
            # Log trade
            self.trade_history.append(trade_result)
            self.logger.info(f"Trade executed: {trade_result}")
            
            return trade_result
            
        except Exception as e:
            self.logger.error(f"Error executing trade: {e}")
            return None
    
    async def simulate_trade_execution(self, signal: Dict, risk_assessment: Dict) -> Dict:
        """Simulate trade execution for paper trading"""
        # Get current prices
        market_data = await self.data_feeder.get_market_data()
        
        # Simulate execution with slippage
        slippage = self.config.get('trading.default_slippage', 0.5) / 100
        execution_price = market_data['price'] * (1 + slippage if signal['action'] == TradingAction.BUY else 1 - slippage)
        
        trade_result = {
            'id': f"paper_{int(time.time())}",
            'timestamp': datetime.now(),
            'action': signal['action'],
            'symbol': signal['symbol'],
            'quantity': risk_assessment['position_size'],
            'price': execution_price,
            'slippage': slippage,
            'fees': risk_assessment['position_size'] * 0.003,  # 0.3% fees
            'status': 'COMPLETED',
            'paper_trading': True
        }
        
        return trade_result
    
    async def update_performance_metrics(self):
        """Update performance metrics"""
        portfolio_value = await self.portfolio.get_current_value()
        
        self.performance_metrics = {
            'portfolio_value': portfolio_value,
            'total_trades': len(self.trade_history),
            'open_positions': len(self.open_positions),
            'win_rate': await self.calculate_win_rate(),
            'sharpe_ratio': await self.calculate_sharpe_ratio(),
            'max_drawdown': await self.calculate_max_drawdown(),
            'uptime': (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
        }
    
    async def calculate_win_rate(self) -> float:
        """Calculate trading win rate"""
        if not self.trade_history:
            return 0.0
        
        profitable_trades = [t for t in self.trade_history if t.get('pnl', 0) > 0]
        return len(profitable_trades) / len(self.trade_history)
    
    async def calculate_sharpe_ratio(self) -> float:
        """Calculate Sharpe ratio"""
        # Simplified implementation
        if len(self.trade_history) < 2:
            return 0.0
        
        returns = [t.get('return_pct', 0) for t in self.trade_history if t.get('return_pct')]
        if not returns:
            return 0.0
        
        avg_return = sum(returns) / len(returns)
        std_dev = (sum((r - avg_return) ** 2 for r in returns) / len(returns)) ** 0.5
        
        return avg_return / std_dev if std_dev != 0 else 0.0
    
    async def calculate_max_drawdown(self) -> float:
        """Calculate maximum drawdown"""
        # Simplified implementation
        portfolio_values = [t.get('portfolio_value', 0) for t in self.trade_history[-100:]]  # Last 100 trades
        if len(portfolio_values) < 2:
            return 0.0
        
        peak = portfolio_values[0]
        max_drawdown = 0.0
        
        for value in portfolio_values[1:]:
            if value > peak:
                peak = value
            drawdown = (peak - value) / peak
            max_drawdown = max(max_drawdown, drawdown)
        
        return max_drawdown
    
    async def stop(self):
        """Gracefully stop the trading bot"""
        if not self.is_running:
            return
        
        self.logger.info("🛑 Stopping AI DEX Trading Bot...")
        self.is_running = False
        
        try:
            # Close all open positions if in real trading
            if not self.config.get('trading.paper_trading', True):
                await self.portfolio.close_all_positions()
            
            # Cleanup resources
            await self.data_feeder.cleanup()
            await self.monitor.cleanup()
            
            # Log shutdown
            uptime = (datetime.now() - self.start_time).total_seconds() if self.start_time else 0
            self.logger.info(f"Bot stopped. Uptime: {uptime:.2f} seconds, Iterations: {self.iteration_count}")
            
        except Exception as e:
            self.logger.error(f"Error during bot shutdown: {e}")
        
        finally:
            sys.exit(0)
    
    def get_status(self) -> Dict:
        """Get current bot status"""
        return {
            'is_running': self.is_running,
            'iteration_count': self.iteration_count,
            'start_time': self.start_time,
            'open_positions': len(self.open_positions),
            'total_trades': len(self.trade_history),
            'performance_metrics': self.performance_metrics
        }