"""
Market Data Feeder for real-time and historical data
"""

import asyncio
import aiohttp
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime, timedelta

from src.core.config import config
from src.utils.logger import setup_logger

class MarketDataFeeder:
    """
    Unified market data provider for multiple sources
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.session = None
        self.cache = {}
        self.cache_ttl = 300  # 5 minutes
        
        # Data sources
        self.sources = {
            'coingecko': 'https://api.coingecko.com/api/v3',
            'binance': 'https://api.binance.com/api/v3',
            'thegraph': 'https://api.thegraph.com/subgraphs/name/uniswap/uniswap-v2'
        }
    
    async def initialize(self):
        """Initialize data feeder"""
        self.session = aiohttp.ClientSession()
        self.logger.info("Market Data Feeder initialized")
    
    async def get_market_data(self, symbol: str = 'ETH/USDC', 
                            timeframe: str = '1h') -> Dict:
        """
        Get comprehensive market data for trading
        
        Args:
            symbol: Trading pair symbol
            timeframe: Data timeframe
            
        Returns:
            Market data dictionary
        """
        try:
            # Get price data
            price_data = await self.get_price_data(symbol, timeframe)
            
            # Get volume data
            volume_data = await self.get_volume_data(symbol)
            
            # Get volatility data
            volatility_data = await self.get_volatility_data(symbol)
            
            # Get market sentiment
            sentiment_data = await self.get_market_sentiment(symbol)
            
            # Combine all data
            market_data = {
                'symbol': symbol,
                'timeframe': timeframe,
                'timestamp': datetime.now(),
                'price': price_data.get('current_price', 0),
                'price_data': price_data,
                'volume': volume_data.get('current_volume', 0),
                'volume_data': volume_data,
                'volatility': volatility_data.get('current_volatility', 0.02),
                'volatility_data': volatility_data,
                'sentiment': sentiment_data.get('sentiment_score', 0),
                'sentiment_data': sentiment_data,
                'ohlcv': price_data.get('ohlcv', [])
            }
            
            self.logger.debug(f"Market data retrieved for {symbol}")
            return market_data
            
        except Exception as e:
            self.logger.error(f"Error getting market data: {e}")
            return self.get_default_market_data(symbol, timeframe)
    
    async def get_price_data(self, symbol: str, timeframe: str) -> Dict:
        """Get price data from multiple sources"""
        cache_key = f"price_{symbol}_{timeframe}"
        cached_data = self.get_cached_data(cache_key)
        
        if cached_data:
            return cached_data
        
        try:
            # Try Coingecko first
            price_data = await self.get_coingecko_data(symbol, timeframe)
            
            if not price_data:
                # Fallback to Binance
                price_data = await self.get_binance_data(symbol, timeframe)
            
            # Cache the data
            self.cache_data(cache_key, price_data)
            
            return price_data
            
        except Exception as e:
            self.logger.warning(f"Price data error: {e}")
            return self.get_default_price_data(symbol)
    
    async def get_coingecko_data(self, symbol: str, timeframe: str) -> Dict:
        """Get data from Coingecko API"""
        try:
            # Map symbol to Coingecko ID
            coin_id = self.map_symbol_to_coingecko(symbol)
            if not coin_id:
                return {}
            
            url = f"{self.sources['coingecko']}/coins/{coin_id}/market_chart"
            params = {
                'vs_currency': 'usd',
                'days': self.timeframe_to_days(timeframe),
                'interval': 'hourly'
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Process OHLCV data
                    prices = data.get('prices', [])
                    volumes = data.get('total_volumes', [])
                    
                    ohlcv = []
                    for i in range(len(prices)):
                        timestamp = prices[i][0]
                        price = prices[i][1]
                        volume = volumes[i][1] if i < len(volumes) else 0
                        
                        # Create simple OHLC (using same price for OHL)
                        ohlcv.append([
                            timestamp,
                            price,  # open
                            price,  # high
                            price,  # low
                            price,  # close
                            volume
                        ])
                    
                    return {
                        'current_price': prices[-1][1] if prices else 0,
                        'price_change_24h': 0,  # Would calculate from data
                        'price_change_percentage_24h': 0,
                        'ohlcv': ohlcv,
                        'source': 'coingecko'
                    }
                else:
                    return {}
                    
        except Exception as e:
            self.logger.warning(f"Coingecko API error: {e}")
            return {}
    
    async def get_binance_data(self, symbol: str, timeframe: str) -> Dict:
        """Get data from Binance API"""
        try:
            # Convert symbol to Binance format
            binance_symbol = symbol.replace('/', '').upper()
            url = f"{self.sources['binance']}/klines"
            params = {
                'symbol': binance_symbol,
                'interval': self.timeframe_to_binance_interval(timeframe),
                'limit': 100
            }
            
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    ohlcv = []
                    for candle in data:
                        ohlcv.append([
                            candle[0],  # timestamp
                            float(candle[1]),  # open
                            float(candle[2]),  # high
                            float(candle[3]),  # low
                            float(candle[4]),  # close
                            float(candle[5])   # volume
                        ])
                    
                    current_price = float(data[-1][4]) if data else 0
                    
                    return {
                        'current_price': current_price,
                        'price_change_24h': 0,
                        'price_change_percentage_24h': 0,
                        'ohlcv': ohlcv,
                        'source': 'binance'
                    }
                else:
                    return {}
                    
        except Exception as e:
            self.logger.warning(f"Binance API error: {e}")
            return {}
    
    async def get_volume_data(self, symbol: str) -> Dict:
        """Get volume data"""
        # Simplified implementation
        return {
            'current_volume': 1000000,  # Mock data
            'volume_change_24h': 0.05,
            'volume_avg_24h': 950000,
            'source': 'mock'
        }
    
    async def get_volatility_data(self, symbol: str) -> Dict:
        """Get volatility data"""
        # Simplified implementation
        return {
            'current_volatility': 0.025,  # 2.5% volatility
            'volatility_24h': 0.028,
            'volatility_7d': 0.032,
            'source': 'mock'
        }
    
    async def get_market_sentiment(self, symbol: str) -> Dict:
        """Get market sentiment data"""
        # Simplified implementation
        return {
            'sentiment_score': 0.6,  # 0-1 scale
            'sentiment_trend': 'BULLISH',
            'fear_greed_index': 65,
            'source': 'mock'
        }
    
    def map_symbol_to_coingecko(self, symbol: str) -> str:
        """Map trading symbol to Coingecko coin ID"""
        mapping = {
            'ETH/USDC': 'ethereum',
            'BTC/USDC': 'bitcoin',
            'ETH/USDT': 'ethereum',
            'BTC/USDT': 'bitcoin'
        }
        return mapping.get(symbol, '')
    
    def timeframe_to_days(self, timeframe: str) -> int:
        """Convert timeframe to days for API calls"""
        mapping = {
            '1m': 1,
            '5m': 1,
            '15m': 1,
            '1h': 7,
            '4h': 30,
            '1d': 90
        }
        return mapping.get(timeframe, 7)
    
    def timeframe_to_binance_interval(self, timeframe: str) -> str:
        """Convert timeframe to Binance interval"""
        mapping = {
            '1m': '1m',
            '5m': '5m',
            '15m': '15m',
            '1h': '1h',
            '4h': '4h',
            '1d': '1d'
        }
        return mapping.get(timeframe, '1h')
    
    def get_cached_data(self, key: str) -> Optional[Dict]:
        """Get data from cache"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            if (datetime.now() - timestamp).seconds < self.cache_ttl:
                return data
            else:
                del self.cache[key]
        return None
    
    def cache_data(self, key: str, data: Dict):
        """Cache data with timestamp"""
        self.cache[key] = (data, datetime.now())
    
    def get_default_market_data(self, symbol: str, timeframe: str) -> Dict:
        """Return default market data when APIs fail"""
        return {
            'symbol': symbol,
            'timeframe': timeframe,
            'timestamp': datetime.now(),
            'price': 2000.0,  # Mock ETH price
            'price_data': {'current_price': 2000.0, 'source': 'default'},
            'volume': 1000000,
            'volume_data': {'current_volume': 1000000, 'source': 'default'},
            'volatility': 0.02,
            'volatility_data': {'current_volatility': 0.02, 'source': 'default'},
            'sentiment': 0.5,
            'sentiment_data': {'sentiment_score': 0.5, 'source': 'default'},
            'ohlcv': []
        }
    
    def get_default_price_data(self, symbol: str) -> Dict:
        """Return default price data"""
        return {
            'current_price': 2000.0,
            'price_change_24h': 0,
            'price_change_percentage_24h': 0,
            'ohlcv': [],
            'source': 'default'
        }
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.session:
            await self.session.close()
        self.logger.info("Market Data Feeder cleaned up")