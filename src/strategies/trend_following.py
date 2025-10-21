"""
Trend Following Trading Strategy
"""

import numpy as np
from typing import Dict, List
from datetime import datetime

from src.core.constants import TradingAction, SignalStrength
from .base_strategy import BaseStrategy

class TrendFollowingStrategy(BaseStrategy):
    """
    Trend Following Strategy using Moving Averages and MACD
    """
    
    def __init__(self, config: Dict):
        super().__init__('trend_following', config)
        
        # Strategy parameters
        self.fast_ma = config.get('fast_ma', 20)
        self.slow_ma = config.get('slow_ma', 50)
        self.macd_fast = config.get('macd_fast', 12)
        self.macd_slow = config.get('macd_slow', 26)
        self.macd_signal = config.get('macd_signal', 9)
        self.trend_strength_threshold = config.get('trend_strength_threshold', 0.02)
        
    async def generate_signal(self, market_data: Dict) -> Dict:
        """
        Generate trend following trading signal
        """
        try:
            if not self.is_active:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Calculate indicators
            indicators = await self.calculate_indicators(market_data)
            
            if not indicators:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Generate signal based on trend analysis
            signal = await self.analyze_trend(indicators, market_data)
            
            # Update last signal time
            self.last_signal_time = datetime.now()
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Signal generation failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    async def calculate_indicators(self, market_data: Dict) -> Dict:
        """
        Calculate trend following indicators
        """
        try:
            if 'ohlcv' not in market_data or not market_data['ohlcv']:
                return {}
            
            # Extract price data
            closes = [candle[4] for candle in market_data['ohlcv']]  # Close prices
            
            if len(closes) < self.slow_ma:
                return {}
            
            # Calculate Moving Averages
            fast_sma = self.calculate_sma(closes, self.fast_ma)
            slow_sma = self.calculate_sma(closes, self.slow_ma)
            
            # Calculate MACD
            macd_line, macd_signal, macd_histogram = self.calculate_macd(closes)
            
            # Calculate ADX for trend strength
            adx = self.calculate_adx(market_data['ohlcv'])
            
            # Calculate trend direction
            trend_direction = self.determine_trend_direction(closes, fast_sma, slow_sma)
            
            return {
                'fast_sma': fast_sma,
                'slow_sma': slow_sma,
                'macd_line': macd_line,
                'macd_signal': macd_signal,
                'macd_histogram': macd_histogram,
                'adx': adx,
                'trend_direction': trend_direction,
                'current_price': closes[-1],
                'price_momentum': self.calculate_momentum(closes)
            }
            
        except Exception as e:
            self.logger.error(f"Indicator calculation failed: {e}")
            return {}
    
    async def analyze_trend(self, indicators: Dict, market_data: Dict) -> Dict:
        """
        Analyze trend conditions and generate signals
        """
        try:
            current_price = indicators['current_price']
            fast_sma = indicators['fast_sma']
            slow_sma = indicators['slow_sma']
            macd_line = indicators['macd_line']
            macd_signal = indicators['macd_signal']
            adx = indicators['adx']
            trend_direction = indicators['trend_direction']
            
            signal_strength = 0
            confidence = 0
            action = TradingAction.HOLD
            
            # Trend strength assessment
            trend_strength = self.assess_trend_strength(adx, indicators['price_momentum'])
            
            # Uptrend conditions (BUY signals)
            uptrend_conditions = 0
            total_conditions = 4
            
            # Price above both MAs
            if current_price > fast_sma > slow_sma:
                uptrend_conditions += 1
                signal_strength += 2
            
            # MACD bullish crossover
            if macd_line > macd_signal and indicators.get('macd_histogram', 0) > 0:
                uptrend_conditions += 1
                signal_strength += 2
            
            # Strong trend (ADX > 25)
            if adx > 25:
                uptrend_conditions += 1
                signal_strength += 1
            
            # Positive momentum
            if indicators['price_momentum'] > 0:
                uptrend_conditions += 1
                signal_strength += 1
            
            # Downtrend conditions (SELL signals)
            downtrend_conditions = 0
            
            # Price below both MAs
            if current_price < fast_sma < slow_sma:
                downtrend_conditions += 1
                signal_strength += 2
            
            # MACD bearish crossover
            if macd_line < macd_signal and indicators.get('macd_histogram', 0) < 0:
                downtrend_conditions += 1
                signal_strength += 2
            
            # Strong trend (ADX > 25)
            if adx > 25:
                downtrend_conditions += 1
                signal_strength += 1
            
            # Negative momentum
            if indicators['price_momentum'] < 0:
                downtrend_conditions += 1
                signal_strength += 1
            
            # Determine action and confidence
            if uptrend_conditions >= 3 and trend_strength == 'STRONG':
                action = TradingAction.BUY
                confidence = min(0.9, uptrend_conditions / total_conditions * trend_strength)
            elif downtrend_conditions >= 3 and trend_strength == 'STRONG':
                action = TradingAction.SELL
                confidence = min(0.9, downtrend_conditions / total_conditions * trend_strength)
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
                'trend_strength': trend_strength,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Trend analysis failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    def calculate_sma(self, prices: List[float], period: int) -> float:
        """Calculate Simple Moving Average"""
        if len(prices) < period:
            return prices[-1] if prices else 0
        return np.mean(prices[-period:])
    
    def calculate_macd(self, prices: List[float]) -> tuple:
        """Calculate MACD indicator"""
        if len(prices) < self.macd_slow:
            return 0, 0, 0
        
        # Calculate EMAs
        ema_fast = self.calculate_ema(prices, self.macd_fast)
        ema_slow = self.calculate_ema(prices, self.macd_slow)
        
        # MACD line
        macd_line = ema_fast - ema_slow
        
        # MACD signal line (EMA of MACD line)
        macd_prices = [macd_line] * len(prices)  # Simplified
        macd_signal = self.calculate_ema(macd_prices, self.macd_signal)
        
        # MACD histogram
        macd_histogram = macd_line - macd_signal
        
        return macd_line, macd_signal, macd_histogram
    
    def calculate_ema(self, prices: List[float], period: int) -> float:
        """Calculate Exponential Moving Average"""
        if len(prices) < period:
            return prices[-1] if prices else 0
        
        alpha = 2 / (period + 1)
        ema = prices[0]
        
        for price in prices[1:]:
            ema = alpha * price + (1 - alpha) * ema
        
        return ema
    
    def calculate_adx(self, ohlcv_data: List) -> float:
        """Calculate Average Directional Index (simplified)"""
        # Simplified ADX calculation
        # In production, this would use proper ADX formula
        if len(ohlcv_data) < 14:
            return 20  # Neutral
        
        # Mock ADX calculation
        recent_closes = [candle[4] for candle in ohlcv_data[-14:]]
        volatility = np.std(recent_closes) / np.mean(recent_closes) if np.mean(recent_closes) > 0 else 0
        
        # Convert volatility to ADX-like value
        adx = min(60, volatility * 1000)  # Scale appropriately
        return adx
    
    def calculate_momentum(self, prices: List[float]) -> float:
        """Calculate price momentum"""
        if len(prices) < 10:
            return 0
        
        recent_prices = prices[-10:]
        return (recent_prices[-1] - recent_prices[0]) / recent_prices[0] * 100
    
    def determine_trend_direction(self, prices: List[float], fast_sma: float, slow_sma: float) -> str:
        """Determine overall trend direction"""
        if fast_sma > slow_sma and prices[-1] > fast_sma:
            return 'UPTREND'
        elif fast_sma < slow_sma and prices[-1] < fast_sma:
            return 'DOWNTREND'
        else:
            return 'SIDEWAYS'
    
    def assess_trend_strength(self, adx: float, momentum: float) -> str:
        """Assess the strength of the current trend"""
        if adx > 40 and abs(momentum) > 5:
            return 'VERY_STRONG'
        elif adx > 25 and abs(momentum) > 2:
            return 'STRONG'
        elif adx > 20:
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