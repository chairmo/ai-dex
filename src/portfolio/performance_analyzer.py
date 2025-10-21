"""
Portfolio Performance Analyzer
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
from scipy import stats

from src.utils.logger import setup_logger

class PerformanceAnalyzer:
    """
    Comprehensive portfolio performance analysis
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
    async def analyze_performance(self, trade_history: List[Dict], 
                                portfolio_history: List[Dict],
                                risk_free_rate: float = 0.02) -> Dict:
        """
        Comprehensive portfolio performance analysis
        
        Args:
            trade_history: History of all trades
            portfolio_history: History of portfolio values
            risk_free_rate: Annual risk-free rate for calculations
            
        Returns:
            Performance analysis results
        """
        try:
            analysis = {}
            
            # Basic performance metrics
            analysis['basic_metrics'] = await self.calculate_basic_metrics(portfolio_history, trade_history)
            
            # Risk-adjusted returns
            analysis['risk_metrics'] = await self.calculate_risk_metrics(portfolio_history, risk_free_rate)
            
            # Trade analysis
            analysis['trade_analysis'] = await self.analyze_trades(trade_history)
            
            # Drawdown analysis
            analysis['drawdown_analysis'] = await self.analyze_drawdowns(portfolio_history)
            
            # Period performance
            analysis['period_performance'] = await self.analyze_period_performance(portfolio_history)
            
            # Benchmark comparison (simplified)
            analysis['benchmark_comparison'] = await self.compare_to_benchmark(portfolio_history)
            
            # Overall rating
            analysis['performance_rating'] = await self.calculate_performance_rating(analysis)
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Performance analysis failed: {e}")
            return self.get_empty_analysis()
    
    async def calculate_basic_metrics(self, portfolio_history: List[Dict], 
                                    trade_history: List[Dict]) -> Dict:
        """Calculate basic performance metrics"""
        try:
            if not portfolio_history:
                return self.get_empty_basic_metrics()
            
            # Extract portfolio values and dates
            values = [entry['portfolio_value'] for entry in portfolio_history]
            dates = [entry['timestamp'] for entry in portfolio_history]
            
            initial_value = values[0] if values else 0
            final_value = values[-1] if values else 0
            
            # Total return
            total_return = final_value - initial_value
            total_return_pct = (total_return / initial_value) * 100 if initial_value > 0 else 0
            
            # CAGR
            days_elapsed = (dates[-1] - dates[0]).days if len(dates) > 1 else 1
            years_elapsed = max(days_elapsed / 365.25, 0.00274)  # Minimum 1 day
            
            cagr = ((final_value / initial_value) ** (1 / years_elapsed) - 1) * 100 if initial_value > 0 else 0
            
            # Trade statistics
            total_trades = len(trade_history)
            winning_trades = len([t for t in trade_history if t.get('pnl', 0) > 0])
            win_rate = (winning_trades / total_trades) * 100 if total_trades > 0 else 0
            
            return {
                'initial_value': initial_value,
                'final_value': final_value,
                'total_return': total_return,
                'total_return_percentage': total_return_pct,
                'cagr': cagr,
                'period_days': days_elapsed,
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'win_rate': win_rate,
                'avg_trade_pnl': sum(t.get('pnl', 0) for t in trade_history) / total_trades if total_trades > 0 else 0
            }
            
        except Exception as e:
            self.logger.warning(f"Basic metrics calculation failed: {e}")
            return self.get_empty_basic_metrics()
    
    async def calculate_risk_metrics(self, portfolio_history: List[Dict], 
                                   risk_free_rate: float) -> Dict:
        """Calculate risk-adjusted performance metrics"""
        try:
            if len(portfolio_history) < 2:
                return self.get_empty_risk_metrics()
            
            values = [entry['portfolio_value'] for entry in portfolio_history]
            
            # Calculate daily returns
            returns = []
            for i in range(1, len(values)):
                daily_return = (values[i] - values[i-1]) / values[i-1] if values[i-1] > 0 else 0
                returns.append(daily_return)
            
            if not returns:
                return self.get_empty_risk_metrics()
            
            returns_array = np.array(returns)
            
            # Basic risk metrics
            volatility_annual = np.std(returns_array) * np.sqrt(252) * 100  # Annualized in %
            avg_daily_return = np.mean(returns_array)
            avg_annual_return = avg_daily_return * 252 * 100
            
            # Sharpe Ratio
            excess_return = avg_annual_return - risk_free_rate * 100
            sharpe_ratio = excess_return / volatility_annual if volatility_annual > 0 else 0
            
            # Sortino Ratio (only downside volatility)
            downside_returns = returns_array[returns_array < 0]
            downside_volatility = np.std(downside_returns) * np.sqrt(252) * 100 if len(downside_returns) > 0 else 0
            sortino_ratio = excess_return / downside_volatility if downside_volatility > 0 else 0
            
            # Maximum drawdown
            max_drawdown = await self.calculate_max_drawdown(values)
            
            # Calmar Ratio
            calmar_ratio = (avg_annual_return / 100) / abs(max_drawdown) if max_drawdown < 0 else 0
            
            # Value at Risk (95% confidence)
            var_95 = np.percentile(returns_array, 5) * 100
            
            return {
                'volatility_annual_percent': volatility_annual,
                'sharpe_ratio': sharpe_ratio,
                'sortino_ratio': sortino_ratio,
                'calmar_ratio': calmar_ratio,
                'max_drawdown_percent': max_drawdown * 100,
                'var_95_percent': var_95,
                'avg_annual_return_percent': avg_annual_return
            }
            
        except Exception as e:
            self.logger.warning(f"Risk metrics calculation failed: {e}")
            return self.get_empty_risk_metrics()
    
    async def analyze_trades(self, trade_history: List[Dict]) -> Dict:
        """Analyze trading performance"""
        try:
            if not trade_history:
                return self.get_empty_trade_analysis()
            
            # Filter only sell trades (completed trades)
            sell_trades = [t for t in trade_history if t.get('action') == 'SELL']
            
            if not sell_trades:
                return self.get_empty_trade_analysis()
            
            # Trade metrics
            pnls = [t.get('pnl', 0) for t in sell_trades]
            pnl_percentages = [t.get('pnl_percentage', 0) for t in sell_trades]
            
            winning_trades = [p for p in pnls if p > 0]
            losing_trades = [p for p in pnls if p < 0]
            
            avg_win = np.mean(winning_trades) if winning_trades else 0
            avg_loss = np.mean(losing_trades) if losing_trades else 0
            win_loss_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else 0
            
            # Profit factor
            gross_profit = sum(winning_trades)
            gross_loss = abs(sum(losing_trades))
            profit_factor = gross_profit / gross_loss if gross_loss > 0 else float('inf')
            
            # Expectancy
            win_probability = len(winning_trades) / len(sell_trades)
            loss_probability = len(losing_trades) / len(sell_trades)
            expectancy = (win_probability * avg_win) + (loss_probability * avg_loss)
            
            return {
                'total_completed_trades': len(sell_trades),
                'win_rate_percent': (len(winning_trades) / len(sell_trades)) * 100,
                'avg_profit_per_trade': np.mean(pnls),
                'avg_profit_percent_per_trade': np.mean(pnl_percentages),
                'largest_win': max(pnls) if pnls else 0,
                'largest_loss': min(pnls) if pnls else 0,
                'avg_win': avg_win,
                'avg_loss': avg_loss,
                'win_loss_ratio': win_loss_ratio,
                'profit_factor': profit_factor,
                'expectancy': expectancy,
                'expectancy_percent': (expectancy / np.mean([t.get('price', 1) for t in sell_trades])) * 100 if sell_trades else 0
            }
            
        except Exception as e:
            self.logger.warning(f"Trade analysis failed: {e}")
            return self.get_empty_trade_analysis()
    
    async def analyze_drawdowns(self, portfolio_history: List[Dict]) -> Dict:
        """Analyze portfolio drawdowns"""
        try:
            if not portfolio_history:
                return self.get_empty_drawdown_analysis()
            
            values = [entry['portfolio_value'] for entry in portfolio_history]
            
            # Calculate drawdown series
            peak = values[0]
            drawdowns = []
            max_drawdown = 0
            current_drawdown = 0
            
            for value in values:
                if value > peak:
                    peak = value
                    current_drawdown = 0
                else:
                    current_drawdown = (peak - value) / peak
                    max_drawdown = max(max_drawdown, current_drawdown)
                
                drawdowns.append(current_drawdown)
            
            # Drawdown statistics
            drawdown_array = np.array(drawdowns)
            avg_drawdown = np.mean(drawdown_array[drawdown_array > 0]) if np.any(drawdown_array > 0) else 0
            
            # Recovery analysis
            recovery_analysis = await self.analyze_drawdown_recovery(drawdowns, portfolio_history)
            
            return {
                'max_drawdown_percent': max_drawdown * 100,
                'avg_drawdown_percent': avg_drawdown * 100,
                'current_drawdown_percent': drawdowns[-1] * 100,
                'drawdown_count': len([d for d in drawdowns if d > 0.05]),  # >5% drawdowns
                'recovery_analysis': recovery_analysis
            }
            
        except Exception as e:
            self.logger.warning(f"Drawdown analysis failed: {e}")
            return self.get_empty_drawdown_analysis()
    
    async def analyze_drawdown_recovery(self, drawdowns: List[float], 
                                      portfolio_history: List[Dict]) -> Dict:
        """Analyze drawdown recovery patterns"""
        try:
            if len(drawdowns) < 2:
                return {}
            
            # Find recovery periods
            in_drawdown = False
            drawdown_start = None
            recoveries = []
            
            for i, drawdown in enumerate(drawdowns):
                if drawdown > 0.05 and not in_drawdown:  # 5% threshold
                    in_drawdown = True
                    drawdown_start = i
                elif drawdown <= 0.01 and in_drawdown:  # Recovered to 1%
                    in_drawdown = False
                    recovery_days = (portfolio_history[i]['timestamp'] - portfolio_history[drawdown_start]['timestamp']).days
                    recoveries.append({
                        'drawdown_depth': drawdowns[drawdown_start] * 100,
                        'recovery_days': recovery_days,
                        'start_date': portfolio_history[drawdown_start]['timestamp'],
                        'end_date': portfolio_history[i]['timestamp']
                    })
            
            if recoveries:
                avg_recovery_days = np.mean([r['recovery_days'] for r in recoveries])
                max_recovery_days = max([r['recovery_days'] for r in recoveries])
            else:
                avg_recovery_days = 0
                max_recovery_days = 0
            
            return {
                'total_recoveries': len(recoveries),
                'avg_recovery_days': avg_recovery_days,
                'max_recovery_days': max_recovery_days,
                'recovery_details': recoveries
            }
            
        except Exception as e:
            self.logger.warning(f"Drawdown recovery analysis failed: {e}")
            return {}
    
    async def analyze_period_performance(self, portfolio_history: List[Dict]) -> Dict:
        """Analyze performance by time periods"""
        try:
            if len(portfolio_history) < 2:
                return {}
            
            # Group by periods
            daily_performance = await self.calculate_period_returns(portfolio_history, 'daily')
            weekly_performance = await self.calculate_period_returns(portfolio_history, 'weekly')
            monthly_performance = await self.calculate_period_returns(portfolio_history, 'monthly')
            
            return {
                'daily': daily_performance,
                'weekly': weekly_performance,
                'monthly': monthly_performance
            }
            
        except Exception as e:
            self.logger.warning(f"Period performance analysis failed: {e}")
            return {}
    
    async def calculate_period_returns(self, portfolio_history: List[Dict], period: str) -> Dict:
        """Calculate returns for specific periods"""
        try:
            # Convert to DataFrame for easier manipulation
            df = pd.DataFrame(portfolio_history)
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df.set_index('timestamp', inplace=True)
            
            # Resample based on period
            if period == 'daily':
                resampled = df['portfolio_value'].resample('D').last()
            elif period == 'weekly':
                resampled = df['portfolio_value'].resample('W').last()
            elif period == 'monthly':
                resampled = df['portfolio_value'].resample('M').last()
            else:
                return {}
            
            # Calculate returns
            period_returns = resampled.pct_change().dropna()
            
            return {
                'positive_periods': len(period_returns[period_returns > 0]),
                'negative_periods': len(period_returns[period_returns < 0]),
                'best_period_percent': period_returns.max() * 100,
                'worst_period_percent': period_returns.min() * 100,
                'avg_period_return_percent': period_returns.mean() * 100,
                'consistency_score': (len(period_returns[period_returns > 0]) / len(period_returns)) * 100 if len(period_returns) > 0 else 0
            }
            
        except Exception as e:
            self.logger.warning(f"Period returns calculation failed: {e}")
            return {}
    
    async def compare_to_benchmark(self, portfolio_history: List[Dict]) -> Dict:
        """Compare portfolio performance to benchmark (simplified)"""
        try:
            if len(portfolio_history) < 2:
                return {}
            
            # Simplified benchmark (S&P 500-like returns)
            # In production, this would use actual benchmark data
            portfolio_returns = await self.calculate_portfolio_returns(portfolio_history)
            benchmark_returns = await self.generate_benchmark_returns(len(portfolio_returns))
            
            # Calculate alpha and beta
            alpha, beta = await self.calculate_alpha_beta(portfolio_returns, benchmark_returns)
            
            # Information ratio
            active_returns = portfolio_returns - benchmark_returns
            information_ratio = np.mean(active_returns) / np.std(active_returns) if np.std(active_returns) > 0 else 0
            
            # Tracking error
            tracking_error = np.std(active_returns) * np.sqrt(252) * 100
            
            return {
                'alpha_percent': alpha * 100,
                'beta': beta,
                'information_ratio': information_ratio,
                'tracking_error_percent': tracking_error,
                'outperformance_percent': (np.mean(active_returns)) * 100 * 252  # Annualized
            }
            
        except Exception as e:
            self.logger.warning(f"Benchmark comparison failed: {e}")
            return {}
    
    async def calculate_portfolio_returns(self, portfolio_history: List[Dict]) -> np.ndarray:
        """Calculate portfolio returns from history"""
        values = [entry['portfolio_value'] for entry in portfolio_history]
        returns = []
        
        for i in range(1, len(values)):
            ret = (values[i] - values[i-1]) / values[i-1] if values[i-1] > 0 else 0
            returns.append(ret)
        
        return np.array(returns)
    
    async def generate_benchmark_returns(self, n_periods: int) -> np.ndarray:
        """Generate benchmark returns (simplified)"""
        # Simulate market returns (8% annual with 15% volatility)
        daily_return = 0.08 / 252
        daily_volatility = 0.15 / np.sqrt(252)
        
        return np.random.normal(daily_return, daily_volatility, n_periods)
    
    async def calculate_alpha_beta(self, portfolio_returns: np.ndarray, 
                                 benchmark_returns: np.ndarray) -> Tuple[float, float]:
        """Calculate alpha and beta relative to benchmark"""
        try:
            if len(portfolio_returns) != len(benchmark_returns) or len(portfolio_returns) < 2:
                return 0.0, 1.0
            
            # Calculate beta (covariance / variance)
            covariance = np.cov(portfolio_returns, benchmark_returns)[0, 1]
            benchmark_variance = np.var(benchmark_returns)
            beta = covariance / benchmark_variance if benchmark_variance > 0 else 1.0
            
            # Calculate alpha (average excess return)
            alpha = np.mean(portfolio_returns) - beta * np.mean(benchmark_returns)
            
            return alpha, beta
            
        except Exception as e:
            self.logger.warning(f"Alpha/beta calculation failed: {e}")
            return 0.0, 1.0
    
    async def calculate_performance_rating(self, analysis: Dict) -> Dict:
        """Calculate overall performance rating"""
        try:
            score_components = []
            
            # Return score (40% weight)
            cagr = analysis['basic_metrics'].get('cagr', 0)
            return_score = min(100, max(0, (cagr + 20) * 2.5))  # Map to 0-100 scale
            score_components.append(('returns', return_score, 0.4))
            
            # Risk score (30% weight)
            sharpe = analysis['risk_metrics'].get('sharpe_ratio', 0)
            risk_score = min(100, max(0, (sharpe + 1) * 33.33))  # Map to 0-100 scale
            score_components.append(('risk', risk_score, 0.3))
            
            # Consistency score (20% weight)
            win_rate = analysis['basic_metrics'].get('win_rate', 0)
            consistency = analysis['period_performance'].get('daily', {}).get('consistency_score', 50)
            consistency_score = (win_rate + consistency) / 2
            score_components.append(('consistency', consistency_score, 0.2))
            
            # Drawdown score (10% weight)
            max_dd = analysis['drawdown_analysis'].get('max_drawdown_percent', 0)
            drawdown_score = max(0, 100 - (max_dd * 2))  # Penalize large drawdowns
            score_components.append(('drawdown', drawdown_score, 0.1))
            
            # Calculate weighted score
            total_score = sum(score * weight for _, score, weight in score_components)
            
            # Determine rating
            if total_score >= 90:
                rating = 'EXCELLENT'
            elif total_score >= 80:
                rating = 'VERY_GOOD'
            elif total_score >= 70:
                rating = 'GOOD'
            elif total_score >= 60:
                rating = 'FAIR'
            elif total_score >= 50:
                rating = 'POOR'
            else:
                rating = 'VERY_POOR'
            
            return {
                'overall_score': total_score,
                'rating': rating,
                'component_scores': {name: score for name, score, _ in score_components}
            }
            
        except Exception as e:
            self.logger.warning(f"Performance rating calculation failed: {e}")
            return {'overall_score': 50, 'rating': 'UNKNOWN', 'component_scores': {}}
    
    async def calculate_max_drawdown(self, values: List[float]) -> float:
        """Calculate maximum drawdown from peak"""
        peak = values[0]
        max_dd = 0
        
        for value in values:
            if value > peak:
                peak = value
            dd = (peak - value) / peak
            max_dd = max(max_dd, dd)
        
        return max_dd
    
    def get_empty_analysis(self) -> Dict:
        return {
            'basic_metrics': self.get_empty_basic_metrics(),
            'risk_metrics': self.get_empty_risk_metrics(),
            'trade_analysis': self.get_empty_trade_analysis(),
            'drawdown_analysis': self.get_empty_drawdown_analysis(),
            'period_performance': {},
            'benchmark_comparison': {},
            'performance_rating': {'overall_score': 0, 'rating': 'UNKNOWN', 'component_scores': {}}
        }
    
    def get_empty_basic_metrics(self) -> Dict:
        return {
            'initial_value': 0,
            'final_value': 0,
            'total_return': 0,
            'total_return_percentage': 0,
            'cagr': 0,
            'period_days': 0,
            'total_trades': 0,
            'winning_trades': 0,
            'win_rate': 0,
            'avg_trade_pnl': 0
        }
    
    def get_empty_risk_metrics(self) -> Dict:
        return {
            'volatility_annual_percent': 0,
            'sharpe_ratio': 0,
            'sortino_ratio': 0,
            'calmar_ratio': 0,
            'max_drawdown_percent': 0,
            'var_95_percent': 0,
            'avg_annual_return_percent': 0
        }
    
    def get_empty_trade_analysis(self) -> Dict:
        return {
            'total_completed_trades': 0,
            'win_rate_percent': 0,
            'avg_profit_per_trade': 0,
            'avg_profit_percent_per_trade': 0,
            'largest_win': 0,
            'largest_loss': 0,
            'avg_win': 0,
            'avg_loss': 0,
            'win_loss_ratio': 0,
            'profit_factor': 0,
            'expectancy': 0,
            'expectancy_percent': 0
        }
    
    def get_empty_drawdown_analysis(self) -> Dict:
        return {
            'max_drawdown_percent': 0,
            'avg_drawdown_percent': 0,
            'current_drawdown_percent': 0,
            'drawdown_count': 0,
            'recovery_analysis': {}
        }