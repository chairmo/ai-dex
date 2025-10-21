"""
Backtesting Engine for Strategy Validation
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import asyncio

from src.core.constants import TradingAction
from src.utils.logger import setup_logger

class BacktestEngine:
    """
    Comprehensive backtesting engine for trading strategies
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Backtest state
        self.initial_balance = 10000.0
        self.commission = 0.001  # 0.1% commission
        self.slippage = 0.001   # 0.1% slippage
        
        # Results storage
        self.trades = []
        self.portfolio_history = []
        self.performance_metrics = {}
        
    async def run_backtest(self, strategy, historical_data: Dict, 
                         start_date: datetime, end_date: datetime) -> Dict:
        """
        Run backtest for a strategy
        
        Args:
            strategy: Trading strategy to test
            historical_data: Historical market data
            start_date: Backtest start date
            end_date: Backtest end date
            
        Returns:
            Backtest results
        """
        try:
            self.logger.info(f"Starting backtest from {start_date} to {end_date}")
            
            # Initialize backtest state
            portfolio_value = self.initial_balance
            cash = self.initial_balance
            positions = {}
            current_date = start_date
            
            # Filter historical data for backtest period
            filtered_data = await self.filter_historical_data(historical_data, start_date, end_date)
            
            if not filtered_data:
                self.logger.error("No historical data available for backtest period")
                return {}
            
            # Main backtest loop
            for timestamp, data in filtered_data.items():
                current_date = timestamp
                
                # Generate trading signal
                signal = await strategy.generate_signal(data)
                
                # Execute trade if signal is valid
                if signal and signal['action'] != TradingAction.HOLD:
                    trade_result = await self.execute_trade(
                        signal, data, cash, positions, portfolio_value
                    )
                    
                    if trade_result:
                        self.trades.append(trade_result)
                        
                        # Update portfolio state
                        cash = trade_result['cash_after']
                        positions = trade_result['positions_after']
                        portfolio_value = trade_result['portfolio_value_after']
                
                # Record portfolio snapshot
                portfolio_snapshot = {
                    'timestamp': timestamp,
                    'portfolio_value': portfolio_value,
                    'cash': cash,
                    'positions': positions.copy(),
                    'signal': signal
                }
                self.portfolio_history.append(portfolio_snapshot)
            
            # Calculate performance metrics
            self.performance_metrics = await self.calculate_performance_metrics()
            
            return {
                'trades': self.trades,
                'portfolio_history': self.portfolio_history,
                'performance_metrics': self.performance_metrics,
                'initial_balance': self.initial_balance,
                'final_balance': portfolio_value,
                'total_return': portfolio_value - self.initial_balance
            }
            
        except Exception as e:
            self.logger.error(f"Backtest execution failed: {e}")
            return {}
    
    async def execute_trade(self, signal: Dict, market_data: Dict, 
                          cash: float, positions: Dict, portfolio_value: float) -> Optional[Dict]:
        """
        Execute a trade in backtest
        """
        try:
            symbol = signal['symbol']
            action = signal['action']
            confidence = signal.get('confidence', 0.5)
            current_price = market_data.get('price', 0)
            
            if current_price <= 0:
                return None
            
            # Calculate position size based on confidence and risk management
            position_size = await self.calculate_position_size(confidence, portfolio_value)
            trade_value = portfolio_value * position_size
            
            # Apply slippage and commission
            execution_price = current_price * (1 + self.slippage) if action == TradingAction.BUY else current_price * (1 - self.slippage)
            commission_cost = trade_value * self.commission
            
            if action == TradingAction.BUY:
                # Check if we have enough cash
                total_cost = trade_value + commission_cost
                if total_cost > cash:
                    self.logger.warning(f"Insufficient cash for buy: ${total_cost:.2f} > ${cash:.2f}")
                    return None
                
                # Execute buy
                quantity = trade_value / execution_price
                cash -= total_cost
                
                if symbol in positions:
                    positions[symbol] += quantity
                else:
                    positions[symbol] = quantity
                    
            elif action == TradingAction.SELL:
                # Check if we have the position
                if symbol not in positions or positions[symbol] <= 0:
                    self.logger.warning(f"No position to sell for {symbol}")
                    return None
                
                # Execute sell
                quantity = min(positions[symbol], trade_value / execution_price)
                proceeds = quantity * execution_price - commission_cost
                cash += proceeds
                positions[symbol] -= quantity
                
                # Remove position if zero
                if positions[symbol] <= 0:
                    del positions[symbol]
            
            # Calculate new portfolio value
            new_portfolio_value = cash + sum(
                quantity * execution_price for symbol, quantity in positions.items()
            )
            
            trade_record = {
                'timestamp': datetime.now(),
                'symbol': symbol,
                'action': action,
                'quantity': quantity,
                'price': execution_price,
                'commission': commission_cost,
                'slippage': self.slippage,
                'trade_value': trade_value,
                'cash_before': cash,
                'cash_after': cash,
                'positions_before': positions.copy(),
                'positions_after': positions.copy(),
                'portfolio_value_before': portfolio_value,
                'portfolio_value_after': new_portfolio_value,
                'signal_confidence': confidence
            }
            
            return trade_record
            
        except Exception as e:
            self.logger.error(f"Trade execution failed: {e}")
            return None
    
    async def calculate_position_size(self, confidence: float, portfolio_value: float) -> float:
        """
        Calculate position size for backtest
        """
        # Base position size (2% of portfolio)
        base_size = 0.02
        
        # Adjust based on confidence
        confidence_multiplier = confidence
        
        # Apply risk management limits
        max_position_size = 0.1  # 10% maximum
        min_position_size = 0.005  # 0.5% minimum
        
        position_size = base_size * confidence_multiplier
        return max(min_position_size, min(position_size, max_position_size))
    
    async def filter_historical_data(self, historical_data: Dict, 
                                   start_date: datetime, end_date: datetime) -> Dict:
        """
        Filter historical data for backtest period
        """
        try:
            filtered_data = {}
            
            for timestamp, data in historical_data.items():
                if start_date <= timestamp <= end_date:
                    filtered_data[timestamp] = data
            
            return filtered_data
            
        except Exception as e:
            self.logger.error(f"Historical data filtering failed: {e}")
            return {}
    
    async def calculate_performance_metrics(self) -> Dict:
        """
        Calculate comprehensive performance metrics
        """
        try:
            if not self.portfolio_history:
                return {}
            
            # Extract portfolio values
            portfolio_values = [entry['portfolio_value'] for entry in self.portfolio_history]
            initial_value = portfolio_values[0]
            final_value = portfolio_values[-1]
            
            # Basic metrics
            total_return = final_value - initial_value
            total_return_pct = (total_return / initial_value) * 100
            
            # Calculate returns
            returns = []
            for i in range(1, len(portfolio_values)):
                ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
                returns.append(ret)
            
            returns_array = np.array(returns)
            
            # Risk metrics
            volatility = np.std(returns_array) * np.sqrt(252) * 100  # Annualized
            sharpe_ratio = (np.mean(returns_array) * 252) / (np.std(returns_array) * np.sqrt(252)) if np.std(returns_array) > 0 else 0
            
            # Drawdown analysis
            max_drawdown = await self.calculate_max_drawdown(portfolio_values)
            
            # Trade analysis
            trade_analysis = await self.analyze_trades()
            
            return {
                'total_return': total_return,
                'total_return_percentage': total_return_pct,
                'annualized_return': ((final_value / initial_value) ** (252/len(portfolio_values)) - 1) * 100,
                'volatility_annual_percent': volatility,
                'sharpe_ratio': sharpe_ratio,
                'max_drawdown_percent': max_drawdown * 100,
                'total_trades': len(self.trades),
                'winning_trades': trade_analysis['winning_trades'],
                'losing_trades': trade_analysis['losing_trades'],
                'win_rate': trade_analysis['win_rate'],
                'profit_factor': trade_analysis['profit_factor'],
                'avg_trade_return': trade_analysis['avg_trade_return']
            }
            
        except Exception as e:
            self.logger.error(f"Performance metrics calculation failed: {e}")
            return {}
    
    async def calculate_max_drawdown(self, portfolio_values: List[float]) -> float:
        """Calculate maximum drawdown"""
        peak = portfolio_values[0]
        max_dd = 0
        
        for value in portfolio_values:
            if value > peak:
                peak = value
            dd = (peak - value) / peak
            max_dd = max(max_dd, dd)
        
        return max_dd
    
    async def analyze_trades(self) -> Dict:
        """Analyze trade performance"""
        try:
            if not self.trades:
                return {
                    'winning_trades': 0,
                    'losing_trades': 0,
                    'win_rate': 0,
                    'profit_factor': 0,
                    'avg_trade_return': 0
                }
            
            # Calculate trade P&L (simplified)
            trade_returns = []
            winning_trades = 0
            total_trades = len(self.trades)
            
            for trade in self.trades:
                # Simplified P&L calculation
                if trade['action'] == TradingAction.BUY:
                    # Assume we'll calculate actual P&L from portfolio history
                    trade_returns.append(0.01)  # Placeholder
                else:
                    trade_returns.append(-0.005)  # Placeholder
            
            # Count winning trades (positive returns)
            winning_trades = sum(1 for ret in trade_returns if ret > 0)
            win_rate = (winning_trades / total_trades) * 100 if total_trades > 0 else 0
            
            # Profit factor (gross profits / gross losses)
            gross_profits = sum(ret for ret in trade_returns if ret > 0)
            gross_losses = abs(sum(ret for ret in trade_returns if ret < 0))
            profit_factor = gross_profits / gross_losses if gross_losses > 0 else float('inf')
            
            return {
                'winning_trades': winning_trades,
                'losing_trades': total_trades - winning_trades,
                'win_rate': win_rate,
                'profit_factor': profit_factor,
                'avg_trade_return': np.mean(trade_returns) if trade_returns else 0
            }
            
        except Exception as e:
            self.logger.error(f"Trade analysis failed: {e}")
            return {
                'winning_trades': 0,
                'losing_trades': 0,
                'win_rate': 0,
                'profit_factor': 0,
                'avg_trade_return': 0
            }
    
    async def generate_report(self) -> Dict:
        """Generate comprehensive backtest report"""
        return {
            'summary': {
                'initial_balance': self.initial_balance,
                'final_balance': self.portfolio_history[-1]['portfolio_value'] if self.portfolio_history else self.initial_balance,
                'total_return_percentage': self.performance_metrics.get('total_return_percentage', 0),
                'total_trades': len(self.trades),
                'backtest_period': f"{self.portfolio_history[0]['timestamp']} to {self.portfolio_history[-1]['timestamp']}" if self.portfolio_history else "N/A"
            },
            'performance_metrics': self.performance_metrics,
            'trade_analysis': await self.analyze_trades(),
            'risk_metrics': {
                'max_drawdown': self.performance_metrics.get('max_drawdown_percent', 0),
                'volatility': self.performance_metrics.get('volatility_annual_percent', 0),
                'sharpe_ratio': self.performance_metrics.get('sharpe_ratio', 0)
            }
        }