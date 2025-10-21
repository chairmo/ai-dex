"""
Portfolio Risk Analysis and Monitoring
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
from datetime import datetime, timedelta

from src.core.constants import RiskLevel
from src.utils.logger import setup_logger

class PortfolioRiskAnalyzer:
    """
    Comprehensive portfolio risk analysis and monitoring
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Risk parameters
        self.var_confidence_level = 0.95  # 95% VaR
        self.cvar_confidence_level = 0.95  # 95% CVaR
        self.correlation_threshold = 0.7   # High correlation threshold
        
    async def analyze_portfolio_risk(self, positions: List[Dict], 
                                   historical_data: Dict) -> Dict:
        """
        Comprehensive portfolio risk analysis
        
        Args:
            positions: List of current positions
            historical_data: Historical price data
            
        Returns:
            Portfolio risk analysis results
        """
        try:
            if not positions:
                return self.get_empty_portfolio_analysis()
            
            risk_metrics = {}
            
            # Calculate basic risk metrics
            risk_metrics['value_at_risk'] = await self.calculate_var(positions, historical_data)
            risk_metrics['conditional_var'] = await self.calculate_cvar(positions, historical_data)
            risk_metrics['expected_shortfall'] = risk_metrics['conditional_var']
            
            # Correlation analysis
            risk_metrics['correlation_analysis'] = await self.analyze_correlations(positions, historical_data)
            
            # Concentration analysis
            risk_metrics['concentration_analysis'] = await self.analyze_concentration(positions)
            
            # Liquidity analysis
            risk_metrics['liquidity_analysis'] = await self.analyze_liquidity(positions, historical_data)
            
            # Stress testing
            risk_metrics['stress_test'] = await self.perform_stress_test(positions, historical_data)
            
            # Overall risk assessment
            risk_metrics['overall_risk_score'] = await self.calculate_overall_risk_score(risk_metrics)
            risk_metrics['risk_level'] = await self.determine_portfolio_risk_level(risk_metrics)
            
            self.logger.debug(f"Portfolio risk analysis completed. Score: {risk_metrics['overall_risk_score']:.2f}")
            
            return risk_metrics
            
        except Exception as e:
            self.logger.error(f"Portfolio risk analysis error: {e}")
            return self.get_empty_portfolio_analysis()
    
    async def calculate_var(self, positions: List[Dict], historical_data: Dict, 
                          time_horizon: int = 1) -> Dict:
        """
        Calculate Value at Risk using historical simulation
        
        Args:
            positions: Current portfolio positions
            historical_data: Historical price data
            time_horizon: Time horizon in days
            
        Returns:
            VaR analysis results
        """
        try:
            if not positions or not historical_data:
                return {'var_absolute': 0, 'var_relative': 0, 'confidence_level': self.var_confidence_level}
            
            # Calculate portfolio returns
            portfolio_returns = await self.calculate_portfolio_returns(positions, historical_data)
            
            if len(portfolio_returns) < 10:  # Need sufficient data
                return {'var_absolute': 0, 'var_relative': 0, 'confidence_level': self.var_confidence_level}
            
            # Calculate VaR
            var_percentile = 1 - self.var_confidence_level
            var_relative = np.percentile(portfolio_returns, var_percentile * 100)
            
            # Convert to absolute value
            portfolio_value = sum(pos.get('value', 0) for pos in positions)
            var_absolute = abs(var_relative * portfolio_value)
            
            return {
                'var_absolute': var_absolute,
                'var_relative': var_relative,
                'confidence_level': self.var_confidence_level,
                'time_horizon': time_horizon,
                'method': 'historical_simulation'
            }
            
        except Exception as e:
            self.logger.warning(f"VaR calculation failed: {e}")
            return {'var_absolute': 0, 'var_relative': 0, 'confidence_level': self.var_confidence_level}
    
    async def calculate_cvar(self, positions: List[Dict], historical_data: Dict) -> Dict:
        """
        Calculate Conditional Value at Risk (Expected Shortfall)
        """
        try:
            portfolio_returns = await self.calculate_portfolio_returns(positions, historical_data)
            
            if len(portfolio_returns) < 10:
                return {'cvar_absolute': 0, 'cvar_relative': 0, 'confidence_level': self.cvar_confidence_level}
            
            # Calculate CVaR
            var_cutoff = np.percentile(portfolio_returns, (1 - self.cvar_confidence_level) * 100)
            tail_returns = portfolio_returns[portfolio_returns <= var_cutoff]
            
            if len(tail_returns) == 0:
                cvar_relative = var_cutoff
            else:
                cvar_relative = np.mean(tail_returns)
            
            portfolio_value = sum(pos.get('value', 0) for pos in positions)
            cvar_absolute = abs(cvar_relative * portfolio_value)
            
            return {
                'cvar_absolute': cvar_absolute,
                'cvar_relative': cvar_relative,
                'confidence_level': self.cvar_confidence_level,
                'method': 'historical_simulation'
            }
            
        except Exception as e:
            self.logger.warning(f"CVaR calculation failed: {e}")
            return {'cvar_absolute': 0, 'cvar_relative': 0, 'confidence_level': self.cvar_confidence_level}
    
    async def analyze_correlations(self, positions: List[Dict], historical_data: Dict) -> Dict:
        """
        Analyze correlations between portfolio assets
        """
        try:
            if len(positions) < 2:
                return {'high_correlation_pairs': [], 'avg_correlation': 0, 'diversification_score': 100}
            
            # Extract symbols and calculate correlation matrix
            symbols = [pos.get('symbol', f'asset_{i}') for i, pos in enumerate(positions)]
            correlation_matrix = await self.calculate_correlation_matrix(symbols, historical_data)
            
            # Find high correlation pairs
            high_corr_pairs = []
            for i in range(len(correlation_matrix)):
                for j in range(i + 1, len(correlation_matrix)):
                    if abs(correlation_matrix.iloc[i, j]) > self.correlation_threshold:
                        high_corr_pairs.append({
                            'asset1': symbols[i],
                            'asset2': symbols[j],
                            'correlation': correlation_matrix.iloc[i, j]
                        })
            
            # Calculate average correlation
            avg_correlation = correlation_matrix.values[np.triu_indices_from(correlation_matrix.values, k=1)].mean()
            
            # Calculate diversification score (0-100, higher is better)
            diversification_score = max(0, 100 * (1 - abs(avg_correlation)))
            
            return {
                'high_correlation_pairs': high_corr_pairs,
                'avg_correlation': avg_correlation,
                'diversification_score': diversification_score,
                'correlation_matrix': correlation_matrix.to_dict() if not correlation_matrix.empty else {}
            }
            
        except Exception as e:
            self.logger.warning(f"Correlation analysis failed: {e}")
            return {'high_correlation_pairs': [], 'avg_correlation': 0, 'diversification_score': 100}
    
    async def analyze_concentration(self, positions: List[Dict]) -> Dict:
        """
        Analyze portfolio concentration risk
        """
        try:
            if not positions:
                return {'herfindahl_index': 0, 'top_holdings_concentration': 0, 'concentration_level': 'LOW'}
            
            position_values = [pos.get('value', 0) for pos in positions]
            total_value = sum(position_values)
            
            if total_value == 0:
                return {'herfindahl_index': 0, 'top_holdings_concentration': 0, 'concentration_level': 'LOW'}
            
            # Calculate Herfindahl-Hirschman Index (HHI)
            weights = [value / total_value for value in position_values]
            herfindahl_index = sum(weight ** 2 for weight in weights)
            
            # Calculate top 3 holdings concentration
            sorted_weights = sorted(weights, reverse=True)
            top_3_concentration = sum(sorted_weights[:3])
            
            # Determine concentration level
            if herfindahl_index > 0.25:
                concentration_level = 'VERY_HIGH'
            elif herfindahl_index > 0.18:
                concentration_level = 'HIGH'
            elif herfindahl_index > 0.10:
                concentration_level = 'MEDIUM'
            else:
                concentration_level = 'LOW'
            
            return {
                'herfindahl_index': herfindahl_index,
                'top_holdings_concentration': top_3_concentration,
                'concentration_level': concentration_level,
                'position_count': len(positions)
            }
            
        except Exception as e:
            self.logger.warning(f"Concentration analysis failed: {e}")
            return {'herfindahl_index': 0, 'top_holdings_concentration': 0, 'concentration_level': 'LOW'}
    
    async def analyze_liquidity(self, positions: List[Dict], historical_data: Dict) -> Dict:
        """
        Analyze portfolio liquidity risk
        """
        try:
            if not positions:
                return {'liquidity_score': 100, 'estimated_exit_time': 0, 'slippage_estimate': 0}
            
            # Simplified liquidity analysis
            # In production, this would use actual market depth data
            
            liquidity_scores = []
            exit_times = []
            slippage_estimates = []
            
            for position in positions:
                symbol = position.get('symbol', '')
                value = position.get('value', 0)
                
                # Estimate liquidity based on symbol and position size
                asset_liquidity = await self.estimate_asset_liquidity(symbol, value, historical_data)
                
                liquidity_scores.append(asset_liquidity['liquidity_score'])
                exit_times.append(asset_liquidity['estimated_exit_time'])
                slippage_estimates.append(asset_liquidity['slippage_estimate'])
            
            # Portfolio-level liquidity metrics
            avg_liquidity_score = np.mean(liquidity_scores) if liquidity_scores else 100
            max_exit_time = max(exit_times) if exit_times else 0
            avg_slippage = np.mean(slippage_estimates) if slippage_estimates else 0
            
            return {
                'liquidity_score': avg_liquidity_score,
                'estimated_exit_time': max_exit_time,
                'slippage_estimate': avg_slippage,
                'liquidity_level': self.liquidity_score_to_level(avg_liquidity_score)
            }
            
        except Exception as e:
            self.logger.warning(f"Liquidity analysis failed: {e}")
            return {'liquidity_score': 100, 'estimated_exit_time': 0, 'slippage_estimate': 0}
    
    async def perform_stress_test(self, positions: List[Dict], historical_data: Dict) -> Dict:
        """
        Perform portfolio stress testing under various scenarios
        """
        try:
            if not positions:
                return {'max_drawdown': 0, 'crash_scenario_loss': 0, 'volatility_shock_loss': 0}
            
            portfolio_value = sum(pos.get('value', 0) for pos in positions)
            
            # Historical stress test (using worst historical period)
            historical_drawdown = await self.calculate_historical_drawdown(positions, historical_data)
            
            # Crash scenario (20% market drop)
            crash_loss = portfolio_value * 0.20
            
            # Volatility shock scenario (volatility increases by 50%)
            volatility_shock_loss = portfolio_value * 0.15
            
            # Liquidity crisis scenario
            liquidity_crisis_loss = portfolio_value * 0.10
            
            return {
                'max_drawdown': historical_drawdown,
                'crash_scenario_loss': crash_loss,
                'volatility_shock_loss': volatility_shock_loss,
                'liquidity_crisis_loss': liquidity_crisis_loss,
                'worst_case_loss': max(historical_drawdown, crash_loss, volatility_shock_loss, liquidity_crisis_loss)
            }
            
        except Exception as e:
            self.logger.warning(f"Stress test failed: {e}")
            return {'max_drawdown': 0, 'crash_scenario_loss': 0, 'volatility_shock_loss': 0}
    
    async def calculate_portfolio_returns(self, positions: List[Dict], historical_data: Dict) -> np.ndarray:
        """Calculate historical portfolio returns"""
        try:
            # Simplified implementation
            # In production, this would use actual historical returns for each asset
            
            # Generate mock returns for demonstration
            days = 252  # One year of trading days
            mock_returns = np.random.normal(0.0005, 0.02, days)  # 0.05% daily return, 2% volatility
            
            return mock_returns
            
        except Exception as e:
            self.logger.warning(f"Portfolio returns calculation failed: {e}")
            return np.array([])
    
    async def calculate_correlation_matrix(self, symbols: List[str], historical_data: Dict) -> pd.DataFrame:
        """Calculate correlation matrix for portfolio assets"""
        try:
            # Simplified implementation
            # In production, this would use actual historical correlations
            
            n_assets = len(symbols)
            if n_assets == 0:
                return pd.DataFrame()
            
            # Generate mock correlation matrix
            np.random.seed(42)  # For reproducible results
            random_correlations = np.random.uniform(-0.3, 0.8, (n_assets, n_assets))
            correlation_matrix = (random_correlations + random_correlations.T) / 2
            np.fill_diagonal(correlation_matrix, 1.0)
            
            return pd.DataFrame(correlation_matrix, index=symbols, columns=symbols)
            
        except Exception as e:
            self.logger.warning(f"Correlation matrix calculation failed: {e}")
            return pd.DataFrame()
    
    async def estimate_asset_liquidity(self, symbol: str, position_value: float, historical_data: Dict) -> Dict:
        """Estimate liquidity for a specific asset"""
        try:
            # Simplified liquidity estimation
            # In production, this would use actual market depth and volume data
            
            if position_value < 10000:
                # Small position - high liquidity
                return {
                    'liquidity_score': 90,
                    'estimated_exit_time': 1,  # minutes
                    'slippage_estimate': 0.001  # 0.1%
                }
            elif position_value < 50000:
                # Medium position - medium liquidity
                return {
                    'liquidity_score': 70,
                    'estimated_exit_time': 5,
                    'slippage_estimate': 0.003  # 0.3%
                }
            else:
                # Large position - low liquidity
                return {
                    'liquidity_score': 40,
                    'estimated_exit_time': 15,
                    'slippage_estimate': 0.01  # 1%
                }
                
        except Exception as e:
            self.logger.warning(f"Asset liquidity estimation failed: {e}")
            return {'liquidity_score': 50, 'estimated_exit_time': 10, 'slippage_estimate': 0.005}
    
    async def calculate_historical_drawdown(self, positions: List[Dict], historical_data: Dict) -> float:
        """Calculate maximum historical drawdown"""
        try:
            # Simplified implementation
            portfolio_value = sum(pos.get('value', 0) for pos in positions)
            
            # Mock historical drawdown (20% for demonstration)
            return portfolio_value * 0.20
            
        except Exception as e:
            self.logger.warning(f"Historical drawdown calculation failed: {e}")
            return 0
    
    async def calculate_overall_risk_score(self, risk_metrics: Dict) -> float:
        """Calculate overall portfolio risk score (0-100, higher is riskier)"""
        try:
            score_components = []
            
            # VaR component (25% weight)
            var_relative = abs(risk_metrics.get('value_at_risk', {}).get('var_relative', 0))
            var_score = min(100, var_relative * 1000)  # Scale appropriately
            score_components.append(('var', var_score, 0.25))
            
            # Concentration component (25% weight)
            herfindahl = risk_metrics.get('concentration_analysis', {}).get('herfindahl_index', 0)
            concentration_score = min(100, herfindahl * 400)  # Scale to 0-100
            score_components.append(('concentration', concentration_score, 0.25))
            
            # Correlation component (20% weight)
            diversification_score = risk_metrics.get('correlation_analysis', {}).get('diversification_score', 100)
            correlation_score = 100 - diversification_score  # Invert so higher = riskier
            score_components.append(('correlation', correlation_score, 0.20))
            
            # Liquidity component (15% weight)
            liquidity_score = risk_metrics.get('liquidity_analysis', {}).get('liquidity_score', 100)
            liquidity_risk_score = 100 - liquidity_score  # Invert
            score_components.append(('liquidity', liquidity_risk_score, 0.15))
            
            # Stress test component (15% weight)
            worst_case_loss_pct = risk_metrics.get('stress_test', {}).get('worst_case_loss', 0)
            portfolio_value = 1  # Normalized
            stress_score = min(100, (worst_case_loss_pct / portfolio_value) * 500)
            score_components.append(('stress', stress_score, 0.15))
            
            # Calculate weighted average
            overall_score = sum(score * weight for _, score, weight in score_components)
            
            return min(100, max(0, overall_score))
            
        except Exception as e:
            self.logger.warning(f"Overall risk score calculation failed: {e}")
            return 50  # Medium risk as default
    
    async def determine_portfolio_risk_level(self, risk_metrics: Dict) -> RiskLevel:
        """Determine overall portfolio risk level"""
        try:
            risk_score = risk_metrics.get('overall_risk_score', 50)
            
            if risk_score >= 80:
                return RiskLevel.VERY_HIGH
            elif risk_score >= 60:
                return RiskLevel.HIGH
            elif risk_score >= 40:
                return RiskLevel.MEDIUM
            elif risk_score >= 20:
                return RiskLevel.LOW
            else:
                return RiskLevel.LOW
                
        except Exception as e:
            self.logger.warning(f"Risk level determination failed: {e}")
            return RiskLevel.MEDIUM
    
    def liquidity_score_to_level(self, score: float) -> str:
        """Convert liquidity score to level description"""
        if score >= 80:
            return 'VERY_HIGH'
        elif score >= 60:
            return 'HIGH'
        elif score >= 40:
            return 'MEDIUM'
        elif score >= 20:
            return 'LOW'
        else:
            return 'VERY_LOW'
    
    def get_empty_portfolio_analysis(self) -> Dict:
        """Return empty portfolio analysis results"""
        return {
            'value_at_risk': {'var_absolute': 0, 'var_relative': 0, 'confidence_level': self.var_confidence_level},
            'conditional_var': {'cvar_absolute': 0, 'cvar_relative': 0, 'confidence_level': self.cvar_confidence_level},
            'correlation_analysis': {'high_correlation_pairs': [], 'avg_correlation': 0, 'diversification_score': 100},
            'concentration_analysis': {'herfindahl_index': 0, 'top_holdings_concentration': 0, 'concentration_level': 'LOW'},
            'liquidity_analysis': {'liquidity_score': 100, 'estimated_exit_time': 0, 'slippage_estimate': 0},
            'stress_test': {'max_drawdown': 0, 'crash_scenario_loss': 0, 'volatility_shock_loss': 0},
            'overall_risk_score': 0,
            'risk_level': RiskLevel.LOW
        }