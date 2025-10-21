"""
Mean Reversion Trading Strategy
"""

import numpy as np
from typing import Dict

from src.core.constants import TradingAction, SignalStrength
from .base_strategy import BaseStrategy

class MeanReversionStrategy(BaseStrategy):
    """
    Mean Reversion Strategy using Bollinger Bands and RSI
    """
    
    def __init__(self, config: Dict):
        super().__init__('mean_reversion', config)
        
        # Strategy parameters
        self.bb_period = config.get('bb_period', 20)
        self.bb_std = config.get('bb_std', 2)
        self.rsi_period = config.get('rsi_period', 14)
        self.rsi_oversold = config.get('rsi_oversold', 30)
        self.rsi_overbought = config.get('rsi_overbought', 70)
        self.lookback_period = config.get('lookback_period', 50)
        
    async def generate_signal(self, market_data: Dict) -> Dict:
        """
        Generate mean reversion trading signal
        """
        try:
            if not self.is_active:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Calculate indicators
            indicators = await self.calculate_indicators(market_data)
            
            if not indicators:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Generate signal based on indicators
            signal = await self.analyze_mean_reversion(indicators, market_data)
            
            # Update last signal time
            self.last_signal_time = datetime.now()
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Signal generation failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    async def calculate_indicators(self, market_data: Dict) -> Dict:
        """
        Calculate mean reversion indicators
        """
        try:
            if 'ohlcv' not in market_data or not market_data['ohlcv']:
                return {}
            
            # Extract price data
            closes = [candle[4] for candle in market_data['ohlcv']]  # Close prices
            
            if len(closes) < self.bb_period:
                return {}
            
            # Calculate Bollinger Bands
            bb_upper, bb_middle, bb_lower = self.calculate_bollinger_bands(closes)
            
            # Calculate RSI
            rsi = self.calculate_rsi(closes)
            
            # Calculate z-score for mean reversion
            z_score = self.calculate_z_score(closes)
            
            return {
                'bb_upper': bb_upper,
                'bb_middle': bb_middle,
                'bb_lower': bb_lower,
                'rsi': rsi,
                'z_score': z_score,
                'current_price': closes[-1],
                'sma': bb_middle  # BB middle is SMA
            }
            
        except Exception as e:
            self.logger.error(f"Indicator calculation failed: {e}")
            return {}
    
    async def analyze_mean_reversion(self, indicators: Dict, market_data: Dict) -> Dict:
        """
        Analyze mean reversion conditions
        """
        try:
            current_price = indicators['current_price']
            bb_lower = indicators['bb_lower']
            bb_upper = indicators['bb_upper']
            rsi = indicators['rsi']
            z_score = indicators['z_score']
            
            signal_strength = 0
            confidence = 0
            action = TradingAction.HOLD
            
            # Oversold conditions (BUY signals)
            oversold_conditions = 0
            total_conditions = 3
            
            # Price below lower Bollinger Band
            if current_price < bb_lower:
                oversold_conditions += 1
                signal_strength += 2
            
            # RSI oversold
            if rsi < self.rsi_oversold:
                oversold_conditions += 1
                signal_strength += 2
            
            # Negative z-score (price below mean)
            if z_score < -1.5:
                oversold_conditions += 1
                signal_strength += 1
            
            # Overbought conditions (SELL signals)
            overbought_conditions = 0
            
            # Price above upper Bollinger Band
            if current_price > bb_upper:
                overbought_conditions += 1
                signal_strength += 2
            
            # RSI overbought
            if rsi > self.rsi_overbought:
                overbought_conditions += 1
                signal_strength += 2
            
            # Positive z-score (price above mean)
            if z_score > 1.5:
                overbought_conditions += 1
                signal_strength += 1
            
            # Determine action and confidence
            if oversold_conditions >= 2 and overbought_conditions == 0:
                action = TradingAction.BUY
                confidence = min(0.9, oversold_conditions / total_conditions)
            elif overbought_conditions >= 2 and oversold_conditions == 0:
                action = TradingAction.SELL
                confidence = min(0.9, overbought_conditions / total_conditions)
            else:
                action = TradingAction.HOLD
                confidence = 0.1
            
            # Convert signal strength
            strength = self.signal_strength_to_enum(signal_strength)
            
            return {
                'action': action,
                'confidence': confidence,
                'strength': strength,
                'symbol': market_data.get('symbol', 'UNKNOWN'),
                'strategy': self.name,
                'indicators': indicators,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Mean reversion analysis failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    def calculate_bollinger_bands(self, prices: List[float]) -> tuple:
        """Calculate Bollinger Bands"""
        if len(prices) < self.bb_period:
            return 0, 0, 0
        
        recent_prices = prices[-self.bb_period:]
        sma = np.mean(recent_prices)
        std = np.std(recent_prices)
        
        upper_band = sma + (std * self.bb_std)
        lower_band = sma - (std * self.bb_std)
        
        return upper_band, sma, lower_band
    
    def calculate_rsi(self, prices: List[float]) -> float:
        """Calculate RSI indicator"""
        if len(prices) < self.rsi_period + 1:
            return 50  # Neutral
        
        # Calculate price changes
        deltas = np.diff(prices)
        
        # Separate gains and losses
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        # Calculate average gains and losses
        avg_gains = np.mean(gains[-self.rsi_period:])
        avg_losses = np.mean(losses[-self.rsi_period:])
        
        if avg_losses == 0:
            return 100 if avg_gains > 0 else 50
        
        rs = avg_gains / avg_losses
        rsi = 100 - (100 / (1 + rs))
        
        return rsi
    
    def calculate_z_score(self, prices: List[float]) -> float:
        """Calculate z-score for mean reversion"""
        if len(prices) < self.lookback_period:
            return 0
        
        recent_prices = prices[-self.lookback_period:]
        mean = np.mean(recent_prices)
        std = np.std(recent_prices)
        
        if std == 0:
            return 0
        
        z_score = (prices[-1] - mean) / std
        return z_score
    
    def signal_strength_to_enum(self, strength: int) -> SignalStrength:
        """Convert numerical strength to SignalStrength enum"""
        if strength >= 5:
            return SignalStrength.VERY_STRONG
        elif strength >= 3:
            return SignalStrength.STRONG
        elif strength >= 2:
            return SignalStrength.NEUTRAL
        elif strength >= 1:
            return SignalStrength.WEAK
        else:
            return SignalStrength.VERY_WEAK