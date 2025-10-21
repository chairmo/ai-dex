"""
Advanced Position Sizing Algorithms
"""

import numpy as np
from typing import Dict
from scipy.optimize import minimize

from src.core.constants import RiskLevel, SignalStrength
from src.utils.logger import setup_logger

class PositionSizer:
    """
    Advanced position sizing using various risk management techniques
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Position sizing parameters
        self.kelly_fraction = 0.5  # Half-Kelly for conservative sizing
        self.min_position_size = 0.005  # 0.5% minimum
        self.max_position_size = 0.1    # 10% maximum
        
    async def calculate_position_size(self, signal: Dict, portfolio_value: float, 
                                    risk_params: Dict) -> float:
        """
        Calculate optimal position size using multiple methods
        
        Args:
            signal: Trading signal
            portfolio_value: Current portfolio value
            risk_params: Risk management parameters
            
        Returns:
            Position size as fraction of portfolio
        """
        try:
            sizing_methods = {}
            
            # Kelly Criterion
            sizing_methods['kelly'] = await self.kelly_criterion_size(signal, risk_params)
            
            # Volatility-adjusted sizing
            sizing_methods['volatility'] = await self.volatility_adjusted_size(signal, risk_params)
            
            # Risk Parity sizing
            sizing_methods['risk_parity'] = await self.risk_parity_size(signal, risk_params)
            
            # Fixed Fractional sizing
            sizing_methods['fixed_fraction'] = await self.fixed_fractional_size(signal, risk_params)
            
            # Combine methods with weights
            final_size = await self.combine_sizing_methods(sizing_methods, signal)
            
            # Apply constraints
            final_size = self.apply_constraints(final_size, signal, risk_params)
            
            self.logger.debug(
                f"Position sizing: Kelly={sizing_methods['kelly']:.4f}, "
                f"Vol={sizing_methods['volatility']:.4f}, "
                f"Final={final_size:.4f}"
            )
            
            return final_size
            
        except Exception as e:
            self.logger.error(f"Position sizing error: {e}")
            return self.min_position_size
    
    async def kelly_criterion_size(self, signal: Dict, risk_params: Dict) -> float:
        """Calculate position size using Kelly Criterion"""
        try:
            # Get win rate and win/loss ratio from historical data or estimates
            win_rate = risk_params.get('win_rate', 0.55)
            win_loss_ratio = risk_params.get('win_loss_ratio', 1.5)
            
            # Kelly formula: f* = (bp - q) / b
            # where b = win/loss ratio, p = win rate, q = loss rate
            kelly_fraction = (win_rate * win_loss_ratio - (1 - win_rate)) / win_loss_ratio
            
            # Apply fractional Kelly for conservative sizing
            fractional_kelly = max(0.0, kelly_fraction * self.kelly_fraction)
            
            # Adjust based on signal confidence and strength
            confidence_adjustment = signal.get('confidence', 0.5)
            strength_adjustment = self.strength_to_multiplier(signal.get('strength', SignalStrength.NEUTRAL))
            
            adjusted_size = fractional_kelly * confidence_adjustment * strength_adjustment
            
            return adjusted_size
            
        except Exception as e:
            self.logger.warning(f"Kelly criterion calculation failed: {e}")
            return 0.02  # Default 2%
    
    async def volatility_adjusted_size(self, signal: Dict, risk_params: Dict) -> float:
        """Calculate volatility-adjusted position size"""
        try:
            base_size = 0.02  # Base 2% position
            
            # Get volatility from signal or use default
            volatility = signal.get('volatility', risk_params.get('avg_volatility', 0.02))
            
            # Volatility scaling - reduce size in high volatility
            if volatility > 0.15:  # >15% volatility
                vol_multiplier = 0.3
            elif volatility > 0.10:  # >10% volatility
                vol_multiplier = 0.5
            elif volatility > 0.05:  # >5% volatility
                vol_multiplier = 0.8
            elif volatility > 0.02:  # >2% volatility
                vol_multiplier = 1.0
            else:
                vol_multiplier = 1.2  # Increase size in low volatility
            
            # Adjust for market regime
            regime_multiplier = await self.market_regime_adjustment(signal, risk_params)
            
            vol_adjusted_size = base_size * vol_multiplier * regime_multiplier
            
            return vol_adjusted_size
            
        except Exception as e:
            self.logger.warning(f"Volatility adjustment failed: {e}")
            return 0.02
    
    async def risk_parity_size(self, signal: Dict, risk_params: Dict) -> float:
        """Calculate position size using risk parity principles"""
        try:
            # Get correlation matrix and volatilities (simplified)
            correlations = risk_params.get('correlation_matrix', np.eye(1))
            volatilities = risk_params.get('asset_volatilities', [0.02])
            
            # Calculate risk contributions (simplified)
            if len(volatilities) > 0:
                avg_volatility = np.mean(volatilities)
                target_volatility = 0.02  # 2% target volatility per position
                
                # Size inversely proportional to volatility
                size = target_volatility / avg_volatility
            else:
                size = 0.02
            
            # Adjust for portfolio concentration
            concentration_penalty = await self.concentration_penalty(risk_params)
            
            risk_parity_size = size * concentration_penalty
            
            return min(risk_parity_size, 0.05)  # Cap at 5% for risk parity
            
        except Exception as e:
            self.logger.warning(f"Risk parity calculation failed: {e}")
            return 0.02
    
    async def fixed_fractional_size(self, signal: Dict, risk_params: Dict) -> float:
        """Calculate position size using fixed fractional method"""
        try:
            # Base size from risk parameters
            base_fraction = risk_params.get('base_position_fraction', 0.02)
            
            # Adjust for account size (larger accounts use smaller fractions)
            account_size = risk_params.get('portfolio_value', 10000)
            if account_size > 1000000:  # > $1M
                size_multiplier = 0.7
            elif account_size > 100000:  # > $100K
                size_multiplier = 0.8
            elif account_size > 10000:   # > $10K
                size_multiplier = 1.0
            else:                       # < $10K
                size_multiplier = 1.2
            
            # Adjust for drawdown
            drawdown_multiplier = await self.drawdown_adjustment(risk_params)
            
            fixed_size = base_fraction * size_multiplier * drawdown_multiplier
            
            return fixed_size
            
        except Exception as e:
            self.logger.warning(f"Fixed fractional calculation failed: {e}")
            return 0.02
    
    async def combine_sizing_methods(self, sizing_methods: Dict, signal: Dict) -> float:
        """Combine multiple sizing methods with intelligent weighting"""
        try:
            # Weight methods based on market conditions and signal quality
            weights = {
                'kelly': 0.4,
                'volatility': 0.3,
                'risk_parity': 0.2,
                'fixed_fraction': 0.1
            }
            
            # Adjust weights based on signal strength
            strength = signal.get('strength', SignalStrength.NEUTRAL)
            if strength == SignalStrength.VERY_STRONG:
                # Favor Kelly in strong signals
                weights = {'kelly': 0.6, 'volatility': 0.2, 'risk_parity': 0.1, 'fixed_fraction': 0.1}
            elif strength == SignalStrength.VERY_WEAK:
                # Favor conservative methods in weak signals
                weights = {'kelly': 0.1, 'volatility': 0.3, 'risk_parity': 0.4, 'fixed_fraction': 0.2}
            
            # Calculate weighted average
            weighted_size = 0
            for method, size in sizing_methods.items():
                weighted_size += size * weights.get(method, 0)
            
            return weighted_size
            
        except Exception as e:
            self.logger.warning(f"Method combination failed: {e}")
            # Fallback to simple average
            return np.mean(list(sizing_methods.values()))
    
    def apply_constraints(self, size: float, signal: Dict, risk_params: Dict) -> float:
        """Apply position sizing constraints"""
        # Minimum size constraint
        size = max(self.min_position_size, size)
        
        # Maximum size constraint
        size = min(self.max_position_size, size)
        
        # Risk level constraint
        risk_level = signal.get('risk_level', RiskLevel.MEDIUM)
        risk_multiplier = {
            RiskLevel.LOW: 1.2,
            RiskLevel.MEDIUM: 1.0,
            RiskLevel.HIGH: 0.7,
            RiskLevel.VERY_HIGH: 0.3
        }.get(risk_level, 1.0)
        
        size *= risk_multiplier
        
        # Portfolio concentration constraint
        current_concentration = risk_params.get('current_concentration', 0)
        max_concentration = risk_params.get('max_concentration', 0.3)  # 30% max in one asset
        
        available_concentration = max(0, max_concentration - current_concentration)
        size = min(size, available_concentration)
        
        return size
    
    def strength_to_multiplier(self, strength: SignalStrength) -> float:
        """Convert signal strength to position size multiplier"""
        multiplier_map = {
            SignalStrength.VERY_WEAK: 0.25,
            SignalStrength.WEAK: 0.5,
            SignalStrength.NEUTRAL: 0.75,
            SignalStrength.STRONG: 1.0,
            SignalStrength.VERY_STRONG: 1.25
        }
        return multiplier_map.get(strength, 0.5)
    
    async def market_regime_adjustment(self, signal: Dict, risk_params: Dict) -> float:
        """Adjust position size based on market regime"""
        try:
            regime = risk_params.get('market_regime', 'NORMAL')
            
            regime_multipliers = {
                'HIGH_VOLATILITY': 0.5,
                'CRASH': 0.2,
                'NORMAL': 1.0,
                'LOW_VOLATILITY': 1.2,
                'BULL_MARKET': 1.1,
                'BEAR_MARKET': 0.6
            }
            
            return regime_multipliers.get(regime, 1.0)
            
        except Exception as e:
            self.logger.warning(f"Market regime adjustment failed: {e}")
            return 1.0
    
    async def concentration_penalty(self, risk_params: Dict) -> float:
        """Apply penalty for portfolio concentration"""
        try:
            current_concentration = risk_params.get('current_concentration', 0)
            max_concentration = risk_params.get('max_concentration', 0.3)
            
            # Linear penalty as concentration approaches maximum
            if current_concentration >= max_concentration:
                return 0.1  # Very small positions if at max concentration
            else:
                # Reduce size as we approach concentration limit
                concentration_ratio = current_concentration / max_concentration
                return 1.0 - (concentration_ratio * 0.8)  # Up to 80% reduction
                
        except Exception as e:
            self.logger.warning(f"Concentration penalty calculation failed: {e}")
            return 0.5
    
    async def drawdown_adjustment(self, risk_params: Dict) -> float:
        """Adjust position size based on current drawdown"""
        try:
            current_drawdown = risk_params.get('current_drawdown', 0)
            max_acceptable_drawdown = risk_params.get('max_drawdown', 0.1)  # 10% max drawdown
            
            if current_drawdown >= max_acceptable_drawdown:
                return 0.3  # Drastically reduce size in large drawdown
            elif current_drawdown > max_acceptable_drawdown * 0.7:
                return 0.6  # Moderate reduction
            elif current_drawdown > max_acceptable_drawdown * 0.5:
                return 0.8  # Slight reduction
            else:
                return 1.0  # No reduction
                
        except Exception as e:
            self.logger.warning(f"Drawdown adjustment failed: {e}")
            return 1.0
    
    async def calculate_max_position_value(self, position_size: float, portfolio_value: float,
                                         stop_loss_pct: float) -> float:
        """
        Calculate maximum position value considering stop loss
        
        Args:
            position_size: Position size as fraction
            portfolio_value: Total portfolio value
            stop_loss_pct: Stop loss percentage
            
        Returns:
            Maximum position value in dollars
        """
        try:
            max_portfolio_risk = portfolio_value * 0.02  # 2% max portfolio risk per trade
            
            # Position value that would result in max_portfolio_risk if stop loss hits
            max_position_value = max_portfolio_risk / stop_loss_pct
            
            # Also respect the position size limit
            size_limit_value = portfolio_value * position_size
            
            return min(max_position_value, size_limit_value)
            
        except Exception as e:
            self.logger.warning(f"Max position value calculation failed: {e}")
            return portfolio_value * position_size