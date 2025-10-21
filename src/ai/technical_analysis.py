"""
Technical Analysis Component
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import talib
from datetime import datetime

from src.core.constants import TimeFrame
from src.utils.logger import setup_logger

class TechnicalAnalyzer:
    """
    Technical analysis using various indicators and patterns
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.indicators_config = {
            'rsi_period': 14,
            'macd_fast': 12,
            'macd_slow': 26,
            'macd_signal': 9,
            'bb_period': 20,
            'bb_std': 2,
            'sma_short': 20,
            'sma_long': 50,
            'ema_short': 12,
            'ema_long': 26
        }
    
    async def analyze(self, market_data: Dict) -> Dict:
        """
        Perform comprehensive technical analysis
        
        Args:
            market_data: Dictionary containing OHLCV data
            
        Returns:
            Technical analysis results
        """
        try:
            df = self.prepare_dataframe(market_data)
            
            if len(df) < 50:  # Need sufficient data
                return self.get_default_analysis()
            
            # Calculate all indicators
            indicators = await self.calculate_indicators(df)
            
            # Generate trading signals
            signals = await self.generate_signals(df, indicators)
            
            # Find key levels
            key_levels = await self.find_key_levels(df)
            
            return {
                'signal': signals['primary_signal'],
                'confidence': signals['confidence'],
                'strength': signals['strength'],
                'indicators': indicators,
                'support_levels': key_levels['support'],
                'resistance_levels': key_levels['resistance'],
                'pivot_points': key_levels['pivot_points'],
                'trend_direction': signals['trend_direction']
            }
            
        except Exception as e:
            self.logger.error(f"Technical analysis error: {e}")
            return self.get_default_analysis()
    
    def prepare_dataframe(self, market_data: Dict) -> pd.DataFrame:
        """Prepare DataFrame from market data"""
        if 'ohlcv' in market_data:
            df = pd.DataFrame(
                market_data['ohlcv'],
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )
        else:
            # Create mock data for demonstration
            dates = pd.date_range(end=datetime.now(), periods=100, freq='1H')
            df = pd.DataFrame({
                'timestamp': dates,
                'open': np.random.normal(100, 10, 100),
                'high': np.random.normal(105, 10, 100),
                'low': np.random.normal(95, 10, 100),
                'close': np.random.normal(100, 10, 100),
                'volume': np.random.normal(1000, 100, 100)
            })
        
        df.set_index('timestamp', inplace=True)
        return df
    
    async def calculate_indicators(self, df: pd.DataFrame) -> Dict:
        """Calculate all technical indicators"""
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        volume = df['volume'].values
        
        indicators = {}
        
        # Trend indicators
        indicators['sma_20'] = talib.SMA(close, timeperiod=20)
        indicators['sma_50'] = talib.SMA(close, timeperiod=50)
        indicators['ema_12'] = talib.EMA(close, timeperiod=12)
        indicators['ema_26'] = talib.EMA(close, timeperiod=26)
        
        # Momentum indicators
        indicators['rsi'] = talib.RSI(close, timeperiod=14)
        indicators['macd'], indicators['macd_signal'], indicators['macd_hist'] = talib.MACD(
            close, 
            fastperiod=12, 
            slowperiod=26, 
            signalperiod=9
        )
        indicators['stoch_k'], indicators['stoch_d'] = talib.STOCH(
            high, low, close,
            fastk_period=14, slowk_period=3, slowd_period=3
        )
        
        # Volatility indicators
        indicators['bb_upper'], indicators['bb_middle'], indicators['bb_lower'] = talib.BBANDS(
            close, 
            timeperiod=20, 
            nbdevup=2, 
            nbdevdn=2
        )
        indicators['atr'] = talib.ATR(high, low, close, timeperiod=14)
        
        # Volume indicators
        indicators['obv'] = talib.OBV(close, volume)
        indicators['ad'] = talib.AD(high, low, close, volume)
        
        return indicators
    
    async def generate_signals(self, df: pd.DataFrame, indicators: Dict) -> Dict:
        """Generate trading signals from indicators"""
        signals = []
        confidences = []
        
        # RSI Signal
        rsi_signal, rsi_confidence = self._get_rsi_signal(indicators['rsi'][-1])
        signals.append(rsi_signal)
        confidences.append(rsi_confidence)
        
        # MACD Signal
        macd_signal, macd_confidence = self._get_macd_signal(
            indicators['macd'][-1], 
            indicators['macd_signal'][-1]
        )
        signals.append(macd_signal)
        confidences.append(macd_confidence)
        
        # Moving Average Signal
        ma_signal, ma_confidence = self._get_ma_signal(
            indicators['sma_20'][-1],
            indicators['sma_50'][-1],
            df['close'].iloc[-1]
        )
        signals.append(ma_signal)
        confidences.append(ma_confidence)
        
        # Bollinger Bands Signal
        bb_signal, bb_confidence = self._get_bb_signal(
            df['close'].iloc[-1],
            indicators['bb_upper'][-1],
            indicators['bb_lower'][-1]
        )
        signals.append(bb_signal)
        confidences.append(bb_confidence)
        
        # Combine signals
        primary_signal, combined_confidence, strength = self._combine_signals(signals, confidences)
        
        # Determine trend direction
        trend_direction = self._determine_trend_direction(indicators, df)
        
        return {
            'primary_signal': primary_signal,
            'confidence': combined_confidence,
            'strength': strength,
            'trend_direction': trend_direction,
            'component_signals': signals
        }
    
    def _get_rsi_signal(self, rsi: float) -> Tuple[str, float]:
        """Generate signal from RSI"""
        if rsi > 70:
            return 'SELL', 0.8
        elif rsi < 30:
            return 'BUY', 0.8
        elif rsi > 60:
            return 'WEAK_SELL', 0.6
        elif rsi < 40:
            return 'WEAK_BUY', 0.6
        else:
            return 'HOLD', 0.3
    
    def _get_macd_signal(self, macd: float, signal: float) -> Tuple[str, float]:
        """Generate signal from MACD"""
        if macd > signal and macd > 0:
            return 'BUY', 0.7
        elif macd < signal and macd < 0:
            return 'SELL', 0.7
        elif macd > signal:
            return 'WEAK_BUY', 0.5
        elif macd < signal:
            return 'WEAK_SELL', 0.5
        else:
            return 'HOLD', 0.3
    
    def _get_ma_signal(self, sma_20: float, sma_50: float, price: float) -> Tuple[str, float]:
        """Generate signal from Moving Averages"""
        if price > sma_20 > sma_50:
            return 'BUY', 0.8
        elif price < sma_20 < sma_50:
            return 'SELL', 0.8
        elif price > sma_20:
            return 'WEAK_BUY', 0.6
        elif price < sma_20:
            return 'WEAK_SELL', 0.6
        else:
            return 'HOLD', 0.4
    
    def _get_bb_signal(self, price: float, bb_upper: float, bb_lower: float) -> Tuple[str, float]:
        """Generate signal from Bollinger Bands"""
        if price >= bb_upper:
            return 'SELL', 0.7
        elif price <= bb_lower:
            return 'BUY', 0.7
        else:
            return 'HOLD', 0.4
    
    def _combine_signals(self, signals: List[str], confidences: List[float]) -> Tuple[str, float, str]:
        """Combine multiple signals into one"""
        buy_signals = signals.count('BUY') + signals.count('WEAK_BUY') * 0.5
        sell_signals = signals.count('SELL') + signals.count('WEAK_SELL') * 0.5
        
        total_signals = len(signals)
        
        if buy_signals > sell_signals and buy_signals / total_signals > 0.6:
            primary_signal = 'BUY'
            strength = 'STRONG' if buy_signals / total_signals > 0.8 else 'MODERATE'
        elif sell_signals > buy_signals and sell_signals / total_signals > 0.6:
            primary_signal = 'SELL'
            strength = 'STRONG' if sell_signals / total_signals > 0.8 else 'MODERATE'
        else:
            primary_signal = 'HOLD'
            strength = 'NEUTRAL'
        
        combined_confidence = np.mean(confidences)
        
        return primary_signal, combined_confidence, strength
    
    def _determine_trend_direction(self, indicators: Dict, df: pd.DataFrame) -> str:
        """Determine overall trend direction"""
        price_trend = 'SIDEWAYS'
        
        # Use multiple methods to determine trend
        sma_trend = 'UP' if indicators['sma_20'][-1] > indicators['sma_50'][-1] else 'DOWN'
        
        # Price position relative to moving averages
        price_vs_ma = 'ABOVE' if df['close'].iloc[-1] > indicators['sma_20'][-1] else 'BELOW'
        
        # MACD trend
        macd_trend = 'UP' if indicators['macd'][-1] > indicators['macd_signal'][-1] else 'DOWN'
        
        # Combine trend signals
        bullish_signals = sum([
            1 if sma_trend == 'UP' else 0,
            1 if price_vs_ma == 'ABOVE' else 0,
            1 if macd_trend == 'UP' else 0
        ])
        
        if bullish_signals >= 2:
            price_trend = 'UP'
        elif bullish_signals <= 1:
            price_trend = 'DOWN'
        
        return price_trend
    
    async def find_key_levels(self, df: pd.DataFrame) -> Dict:
        """Find key support and resistance levels"""
        # Simple implementation using recent highs and lows
        lookback = 50
        
        recent_highs = df['high'].tail(lookback)
        recent_lows = df['low'].tail(lookback)
        
        support_levels = [
            recent_lows.min(),
            recent_lows.quantile(0.25),
            recent_lows.quantile(0.5)
        ]
        
        resistance_levels = [
            recent_highs.max(),
            recent_highs.quantile(0.75),
            recent_highs.quantile(0.5)
        ]
        
        # Calculate pivot points
        pivot = (df['high'].iloc[-1] + df['low'].iloc[-1] + df['close'].iloc[-1]) / 3
        r1 = 2 * pivot - df['low'].iloc[-1]
        s1 = 2 * pivot - df['high'].iloc[-1]
        
        return {
            'support': sorted(set([level for level in support_levels if not np.isnan(level)])),
            'resistance': sorted(set([level for level in resistance_levels if not np.isnan(level)])),
            'pivot_points': {
                'pivot': pivot,
                'resistance_1': r1,
                'support_1': s1
            }
        }
    
    def get_default_analysis(self) -> Dict:
        """Return default analysis when insufficient data"""
        return {
            'signal': 'HOLD',
            'confidence': 0.0,
            'strength': 'VERY_WEAK',
            'indicators': {},
            'support_levels': [],
            'resistance_levels': [],
            'pivot_points': {},
            'trend_direction': 'UNKNOWN'
        }