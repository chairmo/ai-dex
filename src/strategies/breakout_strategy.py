"""
Breakout Trading Strategy
"""

import numpy as np
from typing import Dict, List
from datetime import datetime

from src.core.constants import TradingAction, SignalStrength
from .base_strategy import BaseStrategy

class BreakoutStrategy(BaseStrategy):
    """
    Breakout Strategy for identifying and trading price breakouts
    """
    
    def __init__(self, config: Dict):
        super().__init__('breakout', config)
        
        # Strategy parameters
        self.consolidation_period = config.get('consolidation_period', 20)
        self.breakout_threshold = config.get('breakout_threshold', 0.02)  # 2%
        self.volume_spike_threshold = config.get('volume_spike_threshold', 1.5)
        self.volatility_threshold = config.get('volatility_threshold', 0.015)
        
    async def generate_signal(self, market_data: Dict) -> Dict:
        """
        Generate breakout trading signal
        """
        try:
            if not self.is_active:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Calculate indicators
            indicators = await self.calculate_indicators(market_data)
            
            if not indicators:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Generate signal based on breakout analysis
            signal = await self.analyze_breakout(indicators, market_data)
            
            # Update last signal time
            self.last_signal_time = datetime.now()
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Signal generation failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    async def calculate_indicators(self, market_data: Dict) -> Dict:
        """
        Calculate breakout detection indicators
        """
        try:
            if 'ohlcv' not in market_data or not market_data['ohlcv']:
                return {}
            
            ohlcv = market_data['ohlcv']
            
            if len(ohlcv) < self.consolidation_period:
                return {}
            
            # Extract price and volume data
            highs = [candle[2] for candle in ohlcv]  # High prices
            lows = [candle[3] for candle in ohlcv]   # Low prices
            closes = [candle[4] for candle in ohlcv] # Close prices
            volumes = [candle[5] for candle in ohlcv] # Volume
            
            current_price = closes[-1]
            current_volume = volumes[-1]
            
            # Calculate resistance and support levels
            resistance = self.calculate_resistance_level(highs)
            support = self.calculate_support_level(lows)
            
            # Calculate consolidation range
            consolidation_high = max(highs[-self.consolidation_period:])
            consolidation_low = min(lows[-self.consolidation_period:])
            consolidation_range = consolidation_high - consolidation_low
            
            # Calculate volume analysis
            volume_analysis = self.analyze_volume(volumes)
            
            # Calculate volatility
            volatility = self.calculate_volatility(closes)
            
            # Detect breakout direction
            breakout_direction = self.detect_breakout_direction(
                current_price, consolidation_high, consolidation_low
            )
            
            return {
                'resistance': resistance,
                'support': support,
                'consolidation_high': consolidation_high,
                'consolidation_low': consolidation_low,
                'consolidation_range': consolidation_range,
                'current_price': current_price,
                'current_volume': current_volume,
                'volume_spike': volume_analysis['volume_spike'],
                'avg_volume': volume_analysis['avg_volume'],
                'volatility': volatility,
                'breakout_direction': breakout_direction,
                'breakout_strength': self.calculate_breakout_strength(
                    current_price, consolidation_high, consolidation_low, volume_analysis['volume_spike']
                )
            }
            
        except Exception as e:
            self.logger.error(f"Indicator calculation failed: {e}")
            return {}
    
    async def analyze_breakout(self, indicators: Dict, market_data: Dict) -> Dict:
        """
        Analyze breakout conditions and generate signals
        """
        try:
            current_price = indicators['current_price']
            consolidation_high = indicators['consolidation_high']
            consolidation_low = indicators['consolidation_low']
            consolidation_range = indicators['consolidation_range']
            volume_spike = indicators['volume_spike']
            volatility = indicators['volatility']
            breakout_direction = indicators['breakout_direction']
            breakout_strength = indicators['breakout_strength']
            
            signal_strength = 0
            confidence = 0
            action = TradingAction.HOLD
            
            # Breakout conditions
            breakout_conditions = 0
            total_conditions = 4
            
            # Price breakout confirmation
            if breakout_direction != 'NO_BREAKOUT':
                breakout_conditions += 1
                signal_strength += 2
            
            # Volume confirmation
            if volume_spike >= self.volume_spike_threshold:
                breakout_conditions += 1
                signal_strength += 2
            
            # Volatility confirmation (breakouts often occur in low vol environments)
            if volatility < self.volatility_threshold:
                breakout_conditions += 1
                signal_strength += 1
            
            # Breakout strength
            if breakout_strength == 'STRONG':
                breakout_conditions += 1
                signal_strength += 2
            
            # Determine action based on breakout direction
            if breakout_direction == 'UPSIDE_BREAKOUT' and breakout_conditions >= 3:
                action = TradingAction.BUY
                confidence = min(0.9, breakout_conditions / total_conditions)
            elif breakout_direction == 'DOWNSIDE_BREAKOUT' and breakout_conditions >= 3:
                action = TradingAction.SELL
                confidence = min(0.9, breakout_conditions / total_conditions)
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
                'breakout_direction': breakout_direction,
                'breakout_strength': breakout_strength,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Breakout analysis failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    def calculate_resistance_level(self, highs: List[float]) -> float:
        """Calculate resistance level from recent highs"""
        if len(highs) < self.consolidation_period:
            return highs[-1] if highs else 0
        
        recent_highs = highs[-self.consolidation_period:]
        return max(recent_highs)
    
    def calculate_support_level(self, lows: List[float]) -> float:
        """Calculate support level from recent lows"""
        if len(lows) < self.consolidation_period:
            return lows[-1] if lows else 0
        
        recent_lows = lows[-self.consolidation_period:]
        return min(recent_lows)
    
    def analyze_volume(self, volumes: List[float]) -> Dict:
        """Analyze volume patterns"""
        if len(volumes) < self.consolidation_period:
            return {'volume_spike': 1.0, 'avg_volume': volumes[-1] if volumes else 0}
        
        recent_volumes = volumes[-self.consolidation_period:]
        current_volume = volumes[-1]
        avg_volume = np.mean(recent_volumes)
        
        volume_spike = current_volume / avg_volume if avg_volume > 0 else 1.0
        
        return {
            'volume_spike': volume_spike,
            'avg_volume': avg_volume
        }
    
    def calculate_volatility(self, prices: List[float]) -> float:
        """Calculate price volatility"""
        if len(prices) < self.consolidation_period:
            return 0
        
        recent_prices = prices[-self.consolidation_period:]
        returns = np.diff(recent_prices) / recent_prices[:-1]
        volatility = np.std(returns) if len(returns) > 0 else 0
        
        return abs(volatility)
    
    def detect_breakout_direction(self, current_price: float, 
                                consolidation_high: float, 
                                consolidation_low: float) -> str:
        """Detect breakout direction"""
        range_size = consolidation_high - consolidation_low
        breakout_threshold = range_size * self.breakout_threshold
        
        if current_price > consolidation_high + breakout_threshold:
            return 'UPSIDE_BREAKOUT'
        elif current_price < consolidation_low - breakout_threshold:
            return 'DOWNSIDE_BREAKOUT'
        else:
            return 'NO_BREAKOUT'
    
    def calculate_breakout_strength(self, current_price: float,
                                  consolidation_high: float,
                                  consolidation_low: float,
                                  volume_spike: float) -> str:
        """Calculate breakout strength"""
        range_size = consolidation_high - consolidation_low
        
        if range_size == 0:
            return 'WEAK'
        
        # Calculate how far price has moved beyond the range
        if current_price > consolidation_high:
            breakout_distance = (current_price - consolidation_high) / range_size
        elif current_price < consolidation_low:
            breakout_distance = (consolidation_low - current_price) / range_size
        else:
            return 'NO_BREAKOUT'
        
        # Assess strength based on distance and volume
        if breakout_distance > 0.03 and volume_spike > 2.0:
            return 'VERY_STRONG'
        elif breakout_distance > 0.02 and volume_spike > 1.5:
            return 'STRONG'
        elif breakout_distance > 0.01 and volume_spike > 1.2:
            return 'MODERATE'
        else:
            return 'WEAK'
    
    def signal_strength_to_enum(self, strength: int) -> SignalStrength:
        """Convert numerical strength to SignalStrength enum"""
        if strength >= 6:
            return SignalStrength.VERY_STRONG
        elif strength >= 4:
            return SignalStrength.STRONG
        elif strength >= 2:
            return SignalStrength.NEUTRAL
        elif strength >= 1:
            return SignalStrength.WEAK
        else:
            return SignalStrength.VERY_WEAK