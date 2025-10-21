# src/backtesting/performance_metrics.py
import numpy as np
import pandas as pd
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime, timedelta
from scipy import stats
from ..utils.logger import Logging

logger = Logging.get_logger(__name__)

@dataclass
class PerformanceMetrics:
    total_return: float
    annualized_return: float
    volatility: float
    sharpe_ratio: float
    sortino_ratio: float
    max_drawdown: float
    calmar_ratio: float
    win_rate: float
    profit_factor: float
    expectancy: float
    avg_trade: float
    trades_per_day: float
    recovery_factor: float
    tail_ratio: float
    value_at_risk: float
    conditional_var: float

class AdvancedPerformanceMetrics:
    """
    Comprehensive performance metrics for trading strategy evaluation
    """
    
    def __init__(self):
        self.metrics_history = []
    
    def calculate_advanced_metrics(self, 
                                 portfolio_values: List[float],
                                 returns: List[float],
                                 trades: List[Dict],
                                 benchmark_returns: Optional[List[float]] = None) -> PerformanceMetrics:
        """
        Calculate comprehensive performance metrics
        """
        if len(returns) < 2:
            return self._empty_metrics()
        
        # Convert to numpy arrays for calculations
        returns_array = np.array(returns)
        portfolio_array = np.array(portfolio_values)
        
        # Basic metrics
        total_return = (portfolio_array[-1] - portfolio_array[0]) / portfolio_array[0]
        annualized_return = self._annualize_return(total_return, len(returns))
        volatility = np.std(returns_array) * np.sqrt(252)
        
        # Risk-adjusted metrics
        sharpe_ratio = self._calculate_sharpe_ratio(returns_array)
        sortino_ratio = self._calculate_sortino_ratio(returns_array)
        max_drawdown = self._calculate_max_drawdown(portfolio_array)
        calmar_ratio = annualized_return / max_drawdown if max_drawdown > 0 else 0
        
        # Trading metrics
        win_rate, profit_factor, expectancy, avg_trade = self._calculate_trading_metrics(trades)
        trades_per_day = self._calculate_trades_per_day(trades, returns)
        
        # Advanced risk metrics
        recovery_factor = total_return / max_drawdown if max_drawdown > 0 else 0
        tail_ratio = self._calculate_tail_ratio(returns_array)
        var_95, cvar_95 = self._calculate_var_cvar(returns_array)
        
        return PerformanceMetrics(
            total_return=total_return,
            annualized_return=annualized_return,
            volatility=volatility,
            sharpe_ratio=sharpe_ratio,
            sortino_ratio=sortino_ratio,
            max_drawdown=max_drawdown,
            calmar_ratio=calmar_ratio,
            win_rate=win_rate,
            profit_factor=profit_factor,
            expectancy=expectancy,
            avg_trade=avg_trade,
            trades_per_day=trades_per_day,
            recovery_factor=recovery_factor,
            tail_ratio=tail_ratio,
            value_at_risk=var_95,
            conditional_var=cvar_95
        )
    
    def _calculate_sharpe_ratio(self, returns: np.ndarray, risk_free_rate: float = 0.02) -> float:
        """Calculate annualized Sharpe ratio"""
        excess_returns = returns - (risk_free_rate / 252)
        if len(excess_returns) < 2 or np.std(excess_returns) == 0:
            return 0.0
        return np.mean(excess_returns) / np.std(excess_returns) * np.sqrt(252)
    
    def _calculate_sortino_ratio(self, returns: np.ndarray, risk_free_rate: float = 0.02) -> float:
        """Calculate Sortino ratio (downside deviation only)"""
        excess_returns = returns - (risk_free_rate / 252)
        downside_returns = excess_returns[excess_returns < 0]
        
        if len(downside_returns) == 0 or np.std(downside_returns) == 0:
            return 0.0
            
        return np.mean(excess_returns) / np.std(downside_returns) * np.sqrt(252)
    
    def _calculate_max_drawdown(self, portfolio_values: np.ndarray) -> float:
        """Calculate maximum drawdown"""
        peak = np.maximum.accumulate(portfolio_values)
        drawdown = (peak - portfolio_values) / peak
        return np.max(drawdown)
    
    def _calculate_trading_metrics(self, trades: List[Dict]) -> Tuple[float, float, float, float]:
        """Calculate trading-specific metrics"""
        if not trades:
            return 0.0, 0.0, 0.0, 0.0
        
        profitable_trades = []
        losing_trades = []
        
        for trade in trades:
            if 'revenue' in trade and 'cost' in trade:
                pnl = trade['revenue'] - trade['cost']
                if pnl > 0:
                    profitable_trades.append(pnl)
                else:
                    losing_trades.append(pnl)
        
        win_rate = len(profitable_trades) / len(trades) if trades else 0
        
        total_profit = sum(profitable_trades)
        total_loss = abs(sum(losing_trades))
        profit_factor = total_profit / total_loss if total_loss > 0 else float('inf')
        
        avg_win = np.mean(profitable_trades) if profitable_trades else 0
        avg_loss = np.mean(losing_trades) if losing_trades else 0
        expectancy = (win_rate * avg_win) + ((1 - win_rate) * avg_loss)
        
        avg_trade = (total_profit + sum(losing_trades)) / len(trades)
        
        return win_rate, profit_factor, expectancy, avg_trade
    
    def _calculate_trades_per_day(self, trades: List[Dict], returns: List[float]) -> float:
        """Calculate average number of trades per day"""
        if not trades or len(returns) < 2:
            return 0.0
        
        trading_days = len(returns)
        return len(trades) / trading_days
    
    def _calculate_tail_ratio(self, returns: np.ndarray) -> float:
        """Calculate tail ratio (95th percentile / 5th percentile)"""
        if len(returns) < 10:
            return 1.0
        
        positive_tail = np.percentile(returns, 95)
        negative_tail = abs(np.percentile(returns, 5))
        
        if negative_tail == 0:
            return float('inf')
            
        return positive_tail / negative_tail
    
    def _calculate_var_cvar(self, returns: np.ndarray, confidence: float = 0.95) -> Tuple[float, float]:
        """Calculate Value at Risk and Conditional Value at Risk"""
        if len(returns) < 10:
            return 0.0, 0.0
        
        var = np.percentile(returns, (1 - confidence) * 100)
        cvar = returns[returns <= var].mean()
        
        return abs(var), abs(cvar)
    
    def _annualize_return(self, total_return: float, periods: int) -> float:
        """Annualize return based on number of periods"""
        if periods <= 0:
            return 0.0
        return (1 + total_return) ** (252 / periods) - 1
    
    def _empty_metrics(self) -> PerformanceMetrics:
        """Return empty metrics for edge cases"""
        return PerformanceMetrics(
            total_return=0.0, annualized_return=0.0, volatility=0.0,
            sharpe_ratio=0.0, sortino_ratio=0.0, max_drawdown=0.0,
            calmar_ratio=0.0, win_rate=0.0, profit_factor=0.0,
            expectancy=0.0, avg_trade=0.0, trades_per_day=0.0,
            recovery_factor=0.0, tail_ratio=0.0, value_at_risk=0.0,
            conditional_var=0.0
        )
    
    def generate_performance_report(self, metrics: PerformanceMetrics) -> Dict:
        """Generate comprehensive performance report"""
        return {
            'summary': {
                'total_return': f"{metrics.total_return:.2%}",
                'annualized_return': f"{metrics.annualized_return:.2%}",
                'sharpe_ratio': f"{metrics.sharpe_ratio:.2f}",
                'max_drawdown': f"{metrics.max_drawdown:.2%}",
                'win_rate': f"{metrics.win_rate:.2%}"
            },
            'risk_metrics': {
                'volatility': f"{metrics.volatility:.2%}",
                'sortino_ratio': f"{metrics.sortino_ratio:.2f}",
                'calmar_ratio': f"{metrics.calmar_ratio:.2f}",
                'value_at_risk_95': f"{metrics.value_at_risk:.2%}",
                'conditional_var_95': f"{metrics.conditional_var:.2%}",
                'tail_ratio': f"{metrics.tail_ratio:.2f}"
            },
            'trading_metrics': {
                'profit_factor': f"{metrics.profit_factor:.2f}",
                'expectancy': f"${metrics.expectancy:.2f}",
                'avg_trade': f"${metrics.avg_trade:.2f}",
                'trades_per_day': f"{metrics.trades_per_day:.2f}",
                'recovery_factor': f"{metrics.recovery_factor:.2f}"
            }
        }