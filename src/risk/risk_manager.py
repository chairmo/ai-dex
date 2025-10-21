"""
Advanced Risk Management System
"""

import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timedelta

from src.core.constants import RiskLevel, TradingAction
from src.core.config import config
from src.utils.logger import setup_logger

class AdvancedRiskManager:
    """
    Comprehensive risk management for trading operations
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Risk parameters
        self.max_daily_loss = config.get('risk.max_daily_loss', 0.05)
        self.max_position_size = config.get('risk.max_position_size', 0.1)
        self.max_portfolio_risk = config.get('risk.max_portfolio_risk', 0.02)
        
        # Trading limits
        self.daily_trade_limit = config.get('trading.daily_trade_limit', 10)
        self.max_open_positions = config.get('trading.max_open_positions', 3)
        
        # Risk state
        self.daily_pnl = 0.0
        self.daily_trades = 0
        self.open_positions = []
        self.trade_history = []
        self.risk_metrics = {}
        
        self.last_reset = datetime.now()
        
        self.logger.info("Advanced Risk Manager initialized")
    
    async def assess_trade_risk(self, signal: Dict, portfolio_status: Dict) -> Dict:
        """
        Comprehensive trade risk assessment
        
        Args:
            signal: Trading signal from AI analysis
            portfolio_status: Current portfolio status
            
        Returns:
            Risk assessment with approval status and parameters
        """
        try:
            risk_assessment = {
                'approved': False,
                'reason': '',
                'position_size': 0,
                'slippage': config.get('trading.default_slippage', 0.5),
                'max_loss': 0,
                'risk_level': RiskLevel.HIGH
            }
            
            # Check basic trading conditions
            basic_checks = await self.perform_basic_checks(signal, portfolio_status)
            if not basic_checks['passed']:
                risk_assessment['reason'] = basic_checks['reason']
                return risk_assessment
            
            # Check portfolio-level risk
            portfolio_risk = await self.assess_portfolio_risk(signal, portfolio_status)
            if not portfolio_risk['acceptable']:
                risk_assessment['reason'] = portfolio_risk['reason']
                return risk_assessment
            
            # Calculate position size
            position_size = await self.calculate_position_size(signal, portfolio_status)
            
            # Check position limits
            if position_size > self.max_position_size:
                risk_assessment['reason'] = f"Position size {position_size:.2%} exceeds maximum {self.max_position_size:.2%}"
                return risk_assessment
            
            # Check correlation risk
            correlation_risk = await self.assess_correlation_risk(signal, portfolio_status)
            if correlation_risk['high_risk']:
                risk_assessment['reason'] = correlation_risk['reason']
                return risk_assessment
            
            # All checks passed - approve trade
            risk_assessment.update({
                'approved': True,
                'reason': 'Risk assessment passed',
                'position_size': position_size,
                'slippage': await self.calculate_dynamic_slippage(signal),
                'max_loss': position_size * portfolio_status.get('portfolio_value', 0) * 0.1,  # 10% of position
                'risk_level': await self.determine_risk_level(signal, position_size),
                'portfolio_value': portfolio_status.get('portfolio_value', 0)
            })
            
            self.logger.info(
                f"Trade approved: {signal['action']} {signal['symbol']} "
                f"Size: {position_size:.2%} Risk: {risk_assessment['risk_level'].value}"
            )
            
            return risk_assessment
            
        except Exception as e:
            self.logger.error(f"Risk assessment error: {e}")
            risk_assessment['reason'] = f"Risk assessment error: {str(e)}"
            return risk_assessment
    
    async def perform_basic_checks(self, signal: Dict, portfolio_status: Dict) -> Dict:
        """Perform basic trading condition checks"""
        checks = {'passed': True, 'reason': ''}
        
        # Check if trading is enabled
        if not config.get('trading.enabled', False):
            checks.update({'passed': False, 'reason': 'Trading is disabled'})
            return checks
        
        # Check daily loss limit
        if self.daily_pnl < -self.max_daily_loss * portfolio_status.get('portfolio_value', 1):
            checks.update({
                'passed': False, 
                'reason': f'Daily loss limit reached: {self.daily_pnl:.2%}'
            })
            return checks
        
        # Check daily trade limit
        if self.daily_trades >= self.daily_trade_limit:
            checks.update({
                'passed': False,
                'reason': f'Daily trade limit reached: {self.daily_trades}/{self.daily_trade_limit}'
            })
            return checks
        
        # Check open positions limit
        if len(self.open_positions) >= self.max_open_positions:
            checks.update({
                'passed': False,
                'reason': f'Maximum open positions reached: {len(self.open_positions)}'
            })
            return checks
        
        # Check signal confidence
        if signal.get('confidence', 0) < 0.3:
            checks.update({
                'passed': False,
                'reason': f'Signal confidence too low: {signal.get("confidence", 0):.2f}'
            })
            return checks
        
        return checks
    
    async def assess_portfolio_risk(self, signal: Dict, portfolio_status: Dict) -> Dict:
        """Assess portfolio-level risk"""
        portfolio_value = portfolio_status.get('portfolio_value', 0)
        
        if portfolio_value <= 0:
            return {'acceptable': False, 'reason': 'Portfolio value is zero or negative'}
        
        # Check maximum portfolio risk
        current_risk = await self.calculate_portfolio_risk()
        if current_risk > self.max_portfolio_risk:
            return {
                'acceptable': False,
                'reason': f'Portfolio risk {current_risk:.2%} exceeds maximum {self.max_portfolio_risk:.2%}'
            }
        
        return {'acceptable': True, 'reason': 'Portfolio risk acceptable'}
    
    async def calculate_position_size(self, signal: Dict, portfolio_status: Dict) -> float:
        """Calculate optimal position size using multiple methods"""
        
        # Base Kelly Criterion calculation
        kelly_size = await self.kelly_position_size(signal)
        
        # Volatility-adjusted sizing
        vol_adjusted_size = await self.volatility_adjusted_size(signal)
        
        # Confidence-based sizing
        confidence_size = signal.get('confidence', 0) * self.max_position_size
        
        # Signal strength adjustment
        strength_multiplier = {
            'VERY_WEAK': 0.25,
            'WEAK': 0.5, 
            'NEUTRAL': 0.75,
            'STRONG': 1.0,
            'VERY_STRONG': 1.25
        }.get(signal.get('strength', 'NEUTRAL').value, 0.5)
        
        # Risk level adjustment
        risk_multiplier = {
            RiskLevel.LOW: 1.2,
            RiskLevel.MEDIUM: 1.0,
            RiskLevel.HIGH: 0.7,
            RiskLevel.VERY_HIGH: 0.3
        }.get(signal.get('risk_level', RiskLevel.MEDIUM), 0.5)
        
        # Combine different sizing methods
        base_size = (kelly_size + vol_adjusted_size + confidence_size) / 3
        adjusted_size = base_size * strength_multiplier * risk_multiplier
        
        # Apply hard limits
        min_size = 0.005  # 0.5% minimum
        max_size = self.max_position_size  # Configurable maximum
        
        final_size = max(min_size, min(adjusted_size, max_size))
        
        self.logger.debug(
            f"Position size calculation: Kelly={kelly_size:.3f}, Vol={vol_adjusted_size:.3f}, "
            f"Confidence={confidence_size:.3f}, Final={final_size:.3f}"
        )
        
        return final_size
    
    async def kelly_position_size(self, signal: Dict) -> float:
        """Calculate position size using Kelly Criterion"""
        # Simplified Kelly calculation
        win_rate = 0.55  # Estimated win rate
        win_loss_ratio = 1.5  # Average win/loss ratio
        
        # Kelly formula: f* = (bp - q) / b
        # where b = win/loss ratio, p = win rate, q = loss rate
        kelly_fraction = (win_rate * win_loss_ratio - (1 - win_rate)) / win_loss_ratio
        
        # Apply fractional Kelly for conservative sizing
        fractional_kelly = kelly_fraction * 0.5  # Half-Kelly
        
        # Adjust based on signal confidence
        confidence_adjustment = signal.get('confidence', 0.5)
        
        return max(0.0, fractional_kelly * confidence_adjustment)
    
    async def volatility_adjusted_size(self, signal: Dict) -> float:
        """Calculate volatility-adjusted position size"""
        # Base size
        base_size = 0.02  # 2%
        
        # Get volatility from signal or use default
        volatility = signal.get('volatility', 0.02)  # 2% default
        
        # Reduce size in high volatility environments
        if volatility > 0.1:  # >10% volatility
            multiplier = 0.3
        elif volatility > 0.05:  # >5% volatility
            multiplier = 0.6
        elif volatility > 0.02:  # >2% volatility
            multiplier = 0.8
        else:
            multiplier = 1.0
        
        return base_size * multiplier
    
    async def assess_correlation_risk(self, signal: Dict, portfolio_status: Dict) -> Dict:
        """Assess correlation risk with existing positions"""
        # Simplified correlation assessment
        # In production, this would use historical correlation data
        
        symbol = signal.get('symbol', '')
        existing_symbols = [pos.get('symbol', '') for pos in self.open_positions]
        
        # Check if we already have a position in the same symbol
        if symbol in existing_symbols:
            return {
                'high_risk': True,
                'reason': f'Already have position in {symbol}'
            }
        
        # Check for highly correlated assets (simplified)
        correlated_pairs = [
            ['ETH/USDC', 'BTC/USDC'],
            ['ETH/USDT', 'BTC/USDT'],
            # Add more correlated pairs as needed
        ]
        
        for pair in correlated_pairs:
            if symbol in pair and any(pos_symbol in pair for pos_symbol in existing_symbols):
                return {
                    'high_risk': True,
                    'reason': f'High correlation with existing position in {symbol}'
                }
        
        return {'high_risk': False, 'reason': 'Correlation risk acceptable'}
    
    async def calculate_dynamic_slippage(self, signal: Dict) -> float:
        """Calculate dynamic slippage based on market conditions"""
        base_slippage = config.get('trading.default_slippage', 0.5)
        
        # Adjust based on signal strength and risk
        strength_multiplier = {
            'VERY_WEAK': 1.5,
            'WEAK': 1.2,
            'NEUTRAL': 1.0,
            'STRONG': 0.8,
            'VERY_STRONG': 0.6
        }.get(signal.get('strength', 'NEUTRAL').value, 1.0)
        
        risk_multiplier = {
            RiskLevel.LOW: 0.8,
            RiskLevel.MEDIUM: 1.0,
            RiskLevel.HIGH: 1.3,
            RiskLevel.VERY_HIGH: 1.8
        }.get(signal.get('risk_level', RiskLevel.MEDIUM), 1.0)
        
        dynamic_slippage = base_slippage * strength_multiplier * risk_multiplier
        
        # Cap maximum slippage
        max_slippage = 5.0  # 5%
        return min(dynamic_slippage, max_slippage)
    
    async def determine_risk_level(self, signal: Dict, position_size: float) -> RiskLevel:
        """Determine overall risk level for the trade"""
        risk_score = 0
        
        # Signal confidence
        confidence = signal.get('confidence', 0)
        if confidence < 0.5:
            risk_score += 2
        elif confidence < 0.7:
            risk_score += 1
        
        # Position size
        if position_size > 0.05:  # >5%
            risk_score += 1
        if position_size > 0.08:  # >8%
            risk_score += 1
        
        # Market volatility (simplified)
        volatility = signal.get('volatility', 0.02)
        if volatility > 0.1:
            risk_score += 2
        elif volatility > 0.05:
            risk_score += 1
        
        # Convert score to risk level
        if risk_score >= 4:
            return RiskLevel.VERY_HIGH
        elif risk_score >= 3:
            return RiskLevel.HIGH
        elif risk_score >= 2:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
    
    async def calculate_portfolio_risk(self) -> float:
        """Calculate current portfolio risk level"""
        # Simplified implementation
        # In production, this would use VaR, CVaR, or other risk metrics
        
        if not self.open_positions:
            return 0.0
        
        total_risk = 0.0
        for position in self.open_positions:
            position_risk = position.get('risk_level', RiskLevel.MEDIUM)
            risk_weight = {
                RiskLevel.LOW: 0.2,
                RiskLevel.MEDIUM: 0.5,
                RiskLevel.HIGH: 0.8,
                RiskLevel.VERY_HIGH: 1.0
            }.get(position_risk, 0.5)
            
            position_size = position.get('size', 0)
            total_risk += position_size * risk_weight
        
        return min(total_risk, 1.0)  # Cap at 100%
    
    async def update_trade_result(self, trade_result: Dict):
        """Update risk state with trade result"""
        try:
            # Update daily P&L
            pnl = trade_result.get('pnl', 0)
            self.daily_pnl += pnl
            
            # Update trade count
            self.daily_trades += 1
            
            # Update open positions
            if trade_result.get('action') == TradingAction.BUY:
                self.open_positions.append({
                    'symbol': trade_result.get('symbol'),
                    'size': trade_result.get('position_size', 0),
                    'entry_price': trade_result.get('price'),
                    'timestamp': trade_result.get('timestamp'),
                    'risk_level': trade_result.get('risk_level', RiskLevel.MEDIUM)
                })
            elif trade_result.get('action') == TradingAction.SELL:
                # Remove position (simplified)
                symbol = trade_result.get('symbol')
                self.open_positions = [p for p in self.open_positions if p.get('symbol') != symbol]
            
            # Update trade history
            self.trade_history.append(trade_result)
            
            # Reset daily counters if needed
            await self.reset_daily_counters()
            
            self.logger.debug(f"Risk state updated: PnL={self.daily_pnl:.4f}, Trades={self.daily_trades}")
            
        except Exception as e:
            self.logger.error(f"Error updating trade result: {e}")
    
    async def reset_daily_counters(self):
        """Reset daily counters if it's a new day"""
        now = datetime.now()
        if now.date() > self.last_reset.date():
            self.daily_pnl = 0.0
            self.daily_trades = 0
            self.last_reset = now
            self.logger.info("Daily risk counters reset")
    
    def get_risk_metrics(self) -> Dict:
        """Get current risk metrics"""
        return {
            'daily_pnl': self.daily_pnl,
            'daily_trades': self.daily_trades,
            'open_positions': len(self.open_positions),
            'portfolio_risk': self.calculate_portfolio_risk(),
            'max_daily_loss': self.max_daily_loss,
            'max_position_size': self.max_position_size
        }