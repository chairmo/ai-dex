"""
Chart Pattern Recognition
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
import talib

from src.utils.logger import setup_logger

class PatternRecognizer:
    """
    Recognize candlestick and chart patterns
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
    async def recognize_patterns(self, market_data: Dict) -> Dict:
        """
        Recognize chart patterns from price data
        
        Args:
            market_data: Market data with OHLCV
            
        Returns:
            Pattern recognition results
        """
        try:
            if 'ohlcv' not in market_data or not market_data['ohlcv']:
                return self.get_default_patterns()
            
            df = pd.DataFrame(
                market_data['ohlcv'],
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )
            
            if len(df) < 20:  # Need sufficient data
                return self.get_default_patterns()
            
            # Convert to numpy arrays for TA-Lib
            open_prices = df['open'].values
            high_prices = df['high'].values
            low_prices = df['low'].values
            close_prices = df['close'].values
            
            # Recognize candlestick patterns
            candlestick_patterns = await self.recognize_candlestick_patterns(
                open_prices, high_prices, low_prices, close_prices
            )
            
            # Recognize chart patterns
            chart_patterns = await self.recognize_chart_patterns(
                high_prices, low_prices, close_prices
            )
            
            # Recognize support/resistance
            key_levels = await self.identify_key_levels(df)
            
            return {
                'candlestick_patterns': candlestick_patterns,
                'chart_patterns': chart_patterns,
                'key_levels': key_levels,
                'pattern_count': len(candlestick_patterns) + len(chart_patterns),
                'has_strong_pattern': await self.has_strong_pattern(
                    candlestick_patterns, chart_patterns
                )
            }
            
        except Exception as e:
            self.logger.error(f"Pattern recognition error: {e}")
            return self.get_default_patterns()
    
    async def recognize_candlestick_patterns(self, open_prices: np.ndarray, 
                                           high_prices: np.ndarray,
                                           low_prices: np.ndarray, 
                                           close_prices: np.ndarray) -> List[Dict]:
        """Recognize candlestick patterns using TA-Lib"""
        patterns = []
        
        # Two Crows
        two_crows = talib.CDL2CROWS(open_prices, high_prices, low_prices, close_prices)
        if two_crows[-1] != 0:
            patterns.append({
                'name': 'Two Crows',
                'type': 'BEARISH',
                'strength': 'MEDIUM',
                'reliability': 0.6
            })
        
        # Three Black Crows
        three_black_crows = talib.CDL3BLACKCROWS(open_prices, high_prices, low_prices, close_prices)
        if three_black_crows[-1] != 0:
            patterns.append({
                'name': 'Three Black Crows',
                'type': 'BEARISH',
                'strength': 'STRONG',
                'reliability': 0.7
            })
        
        # Three White Soldiers
        three_white_soldiers = talib.CDL3WHITESOLDIERS(open_prices, high_prices, low_prices, close_prices)
        if three_white_soldiers[-1] != 0:
            patterns.append({
                'name': 'Three White Soldiers',
                'type': 'BULLISH',
                'strength': 'STRONG',
                'reliability': 0.7
            })
        
        # Evening Star
        evening_star = talib.CDLEVENINGSTAR(open_prices, high_prices, low_prices, close_prices)
        if evening_star[-1] != 0:
            patterns.append({
                'name': 'Evening Star',
                'type': 'BEARISH',
                'strength': 'STRONG',
                'reliability': 0.75
            })
        
        # Morning Star
        morning_star = talib.CDLMORNINGSTAR(open_prices, high_prices, low_prices, close_prices)
        if morning_star[-1] != 0:
            patterns.append({
                'name': 'Morning Star',
                'type': 'BULLISH',
                'strength': 'STRONG',
                'reliability': 0.75
            })
        
        # Hammer
        hammer = talib.CDLHAMMER(open_prices, high_prices, low_prices, close_prices)
        if hammer[-1] != 0:
            patterns.append({
                'name': 'Hammer',
                'type': 'BULLISH',
                'strength': 'MEDIUM',
                'reliability': 0.6
            })
        
        # Shooting Star
        shooting_star = talib.CDLSHOOTINGSTAR(open_prices, high_prices, low_prices, close_prices)
        if shooting_star[-1] != 0:
            patterns.append({
                'name': 'Shooting Star',
                'type': 'BEARISH',
                'strength': 'MEDIUM',
                'reliability': 0.6
            })
        
        # Doji
        doji = talib.CDLDOJI(open_prices, high_prices, low_prices, close_prices)
        if doji[-1] != 0:
            patterns.append({
                'name': 'Doji',
                'type': 'NEUTRAL',
                'strength': 'WEAK',
                'reliability': 0.5
            })
        
        return patterns
    
    async def recognize_chart_patterns(self, high_prices: np.ndarray, 
                                     low_prices: np.ndarray, 
                                     close_prices: np.ndarray) -> List[Dict]:
        """Recognize common chart patterns"""
        patterns = []
        
        # Simple pattern recognition based on price action
        # In production, this would use more sophisticated algorithms
        
        # Check for double top/bottom
        double_pattern = await self.check_double_top_bottom(high_prices, low_prices)
        if double_pattern:
            patterns.append(double_pattern)
        
        # Check for head and shoulders
        hs_pattern = await self.check_head_shoulders(high_prices, low_prices)
        if hs_pattern:
            patterns.append(hs_pattern)
        
        # Check for triangles
        triangle_pattern = await self.check_triangle_pattern(high_prices, low_prices)
        if triangle_pattern:
            patterns.append(triangle_pattern)
        
        return patterns
    
    async def check_double_top_bottom(self, high_prices: np.ndarray, low_prices: np.ndarray) -> Dict:
        """Check for double top or double bottom pattern"""
        try:
            if len(high_prices) < 20:
                return None
            
            # Look for two peaks of similar height (double top)
            recent_highs = high_prices[-20:]
            peaks = await self.find_peaks(recent_highs)
            
            if len(peaks) >= 2:
                peak1_idx, peak1_val = peaks[-2]
                peak2_idx, peak2_val = peaks[-1]
                
                # Check if peaks are similar height and separated
                height_diff = abs(peak1_val - peak2_val) / peak1_val
                if height_diff < 0.02:  # Within 2%
                    # Check for neckline break (simplified)
                    return {
                        'name': 'Double Top',
                        'type': 'BEARISH',
                        'strength': 'MEDIUM',
                        'reliability': 0.65
                    }
            
            # Look for two troughs of similar depth (double bottom)
            recent_lows = low_prices[-20:]
            troughs = await self.find_troughs(recent_lows)
            
            if len(troughs) >= 2:
                trough1_idx, trough1_val = troughs[-2]
                trough2_idx, trough2_val = troughs[-1]
                
                depth_diff = abs(trough1_val - trough2_val) / trough1_val
                if depth_diff < 0.02:
                    return {
                        'name': 'Double Bottom',
                        'type': 'BULLISH',
                        'strength': 'MEDIUM',
                        'reliability': 0.65
                    }
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Double top/bottom check failed: {e}")
            return None
    
    async def check_head_shoulders(self, high_prices: np.ndarray, low_prices: np.ndarray) -> Dict:
        """Check for head and shoulders pattern"""
        try:
            if len(high_prices) < 25:
                return None
            
            # Simplified head and shoulders detection
            recent_highs = high_prices[-25:]
            peaks = await self.find_peaks(recent_highs)
            
            if len(peaks) >= 3:
                # Check if middle peak is highest (head)
                peaks_sorted = sorted(peaks, key=lambda x: x[1])
                head_idx, head_val = peaks_sorted[-1]
                
                # Check if shoulders are roughly equal and lower than head
                shoulder_peaks = [p for p in peaks if p[0] != head_idx]
                if len(shoulder_peaks) >= 2:
                    shoulder1_val = shoulder_peaks[0][1]
                    shoulder2_val = shoulder_peaks[1][1]
                    
                    shoulder_diff = abs(shoulder1_val - shoulder2_val) / max(shoulder1_val, shoulder2_val)
                    
                    if shoulder_diff < 0.03 and head_val > shoulder1_val and head_val > shoulder2_val:
                        return {
                            'name': 'Head and Shoulders',
                            'type': 'BEARISH',
                            'strength': 'STRONG',
                            'reliability': 0.7
                        }
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Head and shoulders check failed: {e}")
            return None
    
    async def check_triangle_pattern(self, high_prices: np.ndarray, low_prices: np.ndarray) -> Dict:
        """Check for triangle patterns (ascending, descending, symmetrical)"""
        try:
            if len(high_prices) < 15:
                return None
            
            recent_highs = high_prices[-15:]
            recent_lows = low_prices[-15:]
            
            # Calculate trends for highs and lows
            high_trend = await self.calculate_trend(recent_highs)
            low_trend = await self.calculate_trend(recent_lows)
            
            # Ascending triangle (flat highs, rising lows)
            if abs(high_trend) < 0.001 and low_trend > 0.001:
                return {
                    'name': 'Ascending Triangle',
                    'type': 'BULLISH',
                    'strength': 'MEDIUM',
                    'reliability': 0.6
                }
            
            # Descending triangle (falling highs, flat lows)
            if high_trend < -0.001 and abs(low_trend) < 0.001:
                return {
                    'name': 'Descending Triangle',
                    'type': 'BEARISH',
                    'strength': 'MEDIUM',
                    'reliability': 0.6
                }
            
            # Symmetrical triangle (converging highs and lows)
            if high_trend < -0.001 and low_trend > 0.001:
                return {
                    'name': 'Symmetrical Triangle',
                    'type': 'NEUTRAL',
                    'strength': 'WEAK',
                    'reliability': 0.5
                }
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Triangle pattern check failed: {e}")
            return None
    
    async def find_peaks(self, values: np.ndarray) -> List[Tuple[int, float]]:
        """Find local peaks in values"""
        peaks = []
        for i in range(1, len(values) - 1):
            if values[i] > values[i-1] and values[i] > values[i+1]:
                peaks.append((i, values[i]))
        return peaks
    
    async def find_troughs(self, values: np.ndarray) -> List[Tuple[int, float]]:
        """Find local troughs in values"""
        troughs = []
        for i in range(1, len(values) - 1):
            if values[i] < values[i-1] and values[i] < values[i+1]:
                troughs.append((i, values[i]))
        return troughs
    
    async def calculate_trend(self, values: np.ndarray) -> float:
        """Calculate linear trend of values"""
        if len(values) < 2:
            return 0.0
        
        x = np.arange(len(values))
        slope, _ = np.polyfit(x, values, 1)
        return slope
    
    async def identify_key_levels(self, df: pd.DataFrame) -> Dict:
        """Identify key support and resistance levels"""
        try:
            closes = df['close'].tail(50)  # Use last 50 periods
            
            # Use recent highs and lows as key levels
            resistance_levels = [
                closes.max(),
                closes.quantile(0.75),
                closes.quantile(0.6)
            ]
            
            support_levels = [
                closes.min(),
                closes.quantile(0.25),
                closes.quantile(0.4)
            ]
            
            # Remove duplicates and sort
            resistance_levels = sorted(list(set(r for r in resistance_levels if not np.isnan(r))))
            support_levels = sorted(list(set(s for s in support_levels if not np.isnan(s))))
            
            return {
                'resistance_levels': resistance_levels,
                'support_levels': support_levels,
                'current_price': closes.iloc[-1],
                'distance_to_resistance': min([abs(closes.iloc[-1] - r) for r in resistance_levels]) if resistance_levels else float('inf'),
                'distance_to_support': min([abs(closes.iloc[-1] - s) for s in support_levels]) if support_levels else float('inf')
            }
            
        except Exception as e:
            self.logger.warning(f"Key levels identification failed: {e}")
            return {'resistance_levels': [], 'support_levels': []}
    
    async def has_strong_pattern(self, candlestick_patterns: List[Dict], chart_patterns: List[Dict]) -> bool:
        """Check if there are any strong patterns"""
        strong_patterns = []
        
        for pattern in candlestick_patterns + chart_patterns:
            if pattern.get('strength') in ['STRONG', 'VERY_STRONG']:
                strong_patterns.append(pattern)
        
        return len(strong_patterns) > 0
    
    def get_default_patterns(self) -> Dict:
        """Return default patterns when recognition fails"""
        return {
            'candlestick_patterns': [],
            'chart_patterns': [],
            'key_levels': {'resistance_levels': [], 'support_levels': []},
            'pattern_count': 0,
            'has_strong_pattern': False
        }