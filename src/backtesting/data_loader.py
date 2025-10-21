# src/backtesting/data_loader.py
import pandas as pd
import numpy as np
import yfinance as yf
import ccxt
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
import asyncio
import aiohttp
from ..core.config import Config
from ..utils.logger import Logging
from ..utils.time_utils import TimeUtils

logger = Logging.get_logger(__name__)

class DataLoader:
    """
    Data loader for historical market data from multiple sources
    Supports Yahoo Finance, CCXT (crypto exchanges), and CSV files
    """
    
    def __init__(self, config: Config):
        self.config = config
        self.cache_dir = self.config.get("data.cache_dir", "./data/cache")
        self.max_retries = self.config.get("data.max_retries", 3)
        self.timeout = self.config.get("data.timeout", 30)
        
    async def load_historical_data(self, 
                                 symbols: List[str],
                                 start_date: str,
                                 end_date: str,
                                 interval: str = '1h',
                                 data_source: str = 'yfinance') -> Dict[str, pd.DataFrame]:
        """
        Load historical data for multiple symbols
        """
        logger.info(f"Loading historical data for {len(symbols)} symbols from {start_date} to {end_date}")
        
        data = {}
        
        if data_source == 'yfinance':
            data = await self._load_yfinance_data(symbols, start_date, end_date, interval)
        elif data_source == 'ccxt':
            data = await self._load_ccxt_data(symbols, start_date, end_date, interval)
        elif data_source == 'csv':
            data = await self._load_csv_data(symbols, start_date, end_date)
        else:
            raise ValueError(f"Unsupported data source: {data_source}")
        
        logger.info(f"Successfully loaded data for {len(data)} symbols")
        return data
    
    async def _load_yfinance_data(self, 
                                symbols: List[str],
                                start_date: str,
                                end_date: str,
                                interval: str) -> Dict[str, pd.DataFrame]:
        """Load data from Yahoo Finance"""
        data = {}
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            for symbol in symbols:
                task = asyncio.create_task(
                    self._download_yfinance_symbol(session, symbol, start_date, end_date, interval)
                )
                tasks.append(task)
            
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, result in enumerate(results):
                symbol = symbols[i]
                if isinstance(result, Exception):
                    logger.error(f"Failed to load data for {symbol}: {result}")
                elif result is not None:
                    data[symbol] = result
        
        return data
    
    async def _download_yfinance_symbol(self,
                                      session: aiohttp.ClientSession,
                                      symbol: str,
                                      start_date: str,
                                      end_date: str,
                                      interval: str) -> Optional[pd.DataFrame]:
        """Download data for a single symbol from Yahoo Finance"""
        try:
            # For async operation, we use threading to avoid blocking
            loop = asyncio.get_event_loop()
            data = await loop.run_in_executor(
                None, 
                lambda: yf.download(symbol, start=start_date, end=end_date, interval=interval, progress=False)
            )
            
            if data.empty:
                logger.warning(f"No data found for {symbol}")
                return None
            
            # Ensure we have all required columns
            required_columns = ['Open', 'High', 'Low', 'Close', 'Volume']
            for col in required_columns:
                if col not in data.columns:
                    logger.warning(f"Missing column {col} for {symbol}")
                    return None
            
            # Clean and format data
            data = data[required_columns]
            data.columns = [col.lower() for col in data.columns]
            data = data.dropna()
            
            logger.debug(f"Loaded {len(data)} records for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Error downloading data for {symbol}: {e}")
            return None
    
    async def _load_ccxt_data(self,
                            symbols: List[str],
                            start_date: str,
                            end_date: str,
                            interval: str) -> Dict[str, pd.DataFrame]:
        """Load cryptocurrency data from CCXT"""
        data = {}
        exchange_id = self.config.get("data.ccxt_exchange", "binance")
        
        try:
            exchange = getattr(ccxt, exchange_id)({
                'timeout': self.timeout,
                'enableRateLimit': True,
            })
            
            for symbol in symbols:
                try:
                    # Convert symbol format if needed
                    ccxt_symbol = symbol.replace('/', '')
                    if 'USDT' not in ccxt_symbol:
                        ccxt_symbol += '/USDT'
                    
                    # Download data
                    ohlcv = exchange.fetch_ohlcv(
                        ccxt_symbol, 
                        timeframe=interval,
                        since=exchange.parse8601(start_date),
                        limit=1000  # Adjust based on needs
                    )
                    
                    if not ohlcv:
                        logger.warning(f"No data found for {symbol}")
                        continue
                    
                    # Convert to DataFrame
                    df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
                    df.set_index('timestamp', inplace=True)
                    
                    data[symbol] = df
                    logger.debug(f"Loaded {len(df)} records for {symbol}")
                    
                except Exception as e:
                    logger.error(f"Error loading CCXT data for {symbol}: {e}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error initializing CCXT exchange: {e}")
        
        return data
    
    async def _load_csv_data(self,
                           symbols: List[str],
                           start_date: str,
                           end_date: str) -> Dict[str, pd.DataFrame]:
        """Load data from CSV files"""
        data = {}
        data_dir = self.config.get("data.csv_dir", "./data/csv")
        
        for symbol in symbols:
            try:
                file_path = f"{data_dir}/{symbol}.csv"
                df = pd.read_csv(file_path)
                
                # Parse timestamp
                if 'timestamp' in df.columns:
                    df['timestamp'] = pd.to_datetime(df['timestamp'])
                    df.set_index('timestamp', inplace=True)
                elif 'date' in df.columns:
                    df['date'] = pd.to_datetime(df['date'])
                    df.set_index('date', inplace=True)
                
                # Filter by date range
                start_dt = pd.to_datetime(start_date)
                end_dt = pd.to_datetime(end_date)
                df = df[(df.index >= start_dt) & (df.index <= end_dt)]
                
                # Ensure required columns
                required_columns = ['open', 'high', 'low', 'close', 'volume']
                missing_columns = [col for col in required_columns if col not in df.columns]
                if missing_columns:
                    logger.warning(f"Missing columns {missing_columns} for {symbol}")
                    continue
                
                data[symbol] = df[required_columns]
                logger.debug(f"Loaded {len(df)} records for {symbol} from CSV")
                
            except Exception as e:
                logger.error(f"Error loading CSV data for {symbol}: {e}")
                continue
        
        return data
    
    def resample_data(self, data: Dict[str, pd.DataFrame], new_interval: str) -> Dict[str, pd.DataFrame]:
        """Resample data to different time intervals"""
        resampled_data = {}
        
        for symbol, df in data.items():
            try:
                # Define resampling rules
                ohlc_dict = {
                    'open': 'first',
                    'high': 'max',
                    'low': 'min',
                    'close': 'last',
                    'volume': 'sum'
                }
                
                resampled_df = df.resample(new_interval).apply(ohlc_dict)
                resampled_df = resampled_df.dropna()
                
                resampled_data[symbol] = resampled_df
                logger.debug(f"Resampled {symbol} to {new_interval}: {len(resampled_df)} records")
                
            except Exception as e:
                logger.error(f"Error resampling data for {symbol}: {e}")
                continue
        
        return resampled_data
    
    def calculate_technical_indicators(self, data: Dict[str, pd.DataFrame]) -> Dict[str, pd.DataFrame]:
        """Add technical indicators to the data"""
        enhanced_data = {}
        
        for symbol, df in data.items():
            try:
                enhanced_df = df.copy()
                
                # Moving averages
                enhanced_df['sma_20'] = df['close'].rolling(window=20).mean()
                enhanced_df['sma_50'] = df['close'].rolling(window=50).mean()
                enhanced_df['ema_12'] = df['close'].ewm(span=12).mean()
                enhanced_df['ema_26'] = df['close'].ewm(span=26).mean()
                
                # RSI
                enhanced_df['rsi_14'] = self._calculate_rsi(df['close'], 14)
                
                # MACD
                macd, signal = self._calculate_macd(df['close'])
                enhanced_df['macd'] = macd
                enhanced_df['macd_signal'] = signal
                enhanced_df['macd_histogram'] = macd - signal
                
                # Bollinger Bands
                enhanced_df['bb_upper'], enhanced_df['bb_lower'] = self._calculate_bollinger_bands(df['close'])
                
                # ATR
                enhanced_df['atr_14'] = self._calculate_atr(df, 14)
                
                enhanced_data[symbol] = enhanced_df.dropna()
                logger.debug(f"Added technical indicators for {symbol}")
                
            except Exception as e:
                logger.error(f"Error calculating indicators for {symbol}: {e}")
                continue
        
        return enhanced_data
    
    def _calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate Relative Strength Index"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def _calculate_macd(self, prices: pd.Series) -> Tuple[pd.Series, pd.Series]:
        """Calculate MACD"""
        ema_12 = prices.ewm(span=12).mean()
        ema_26 = prices.ewm(span=26).mean()
        macd = ema_12 - ema_26
        signal = macd.ewm(span=9).mean()
        return macd, signal
    
    def _calculate_bollinger_bands(self, prices: pd.Series, period: int = 20, std: int = 2) -> Tuple[pd.Series, pd.Series]:
        """Calculate Bollinger Bands"""
        sma = prices.rolling(window=period).mean()
        rolling_std = prices.rolling(window=period).std()
        upper_band = sma + (rolling_std * std)
        lower_band = sma - (rolling_std * std)
        return upper_band, lower_band
    
    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculate Average True Range"""
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        true_range = np.maximum(high_low, np.maximum(high_close, low_close))
        atr = true_range.rolling(window=period).mean()
        return atr