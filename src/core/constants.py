"""
Constants and enumerations for the trading bot
"""

from enum import Enum, IntEnum

class TradingAction(Enum):
    """Trading actions"""
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    EXIT = "EXIT"

class OrderType(Enum):
    """Order types"""
    MARKET = "MARKET"
    LIMIT = "LIMIT"

class SignalStrength(IntEnum):
    """Signal strength levels"""
    VERY_WEAK = 1
    WEAK = 2
    NEUTRAL = 3
    STRONG = 4
    VERY_STRONG = 5

class TimeFrame(Enum):
    """Chart timeframes"""
    ONE_MINUTE = "1m"
    FIVE_MINUTES = "5m"
    FIFTEEN_MINUTES = "15m"
    ONE_HOUR = "1h"
    FOUR_HOURS = "4h"
    ONE_DAY = "1d"
    ONE_WEEK = "1w"

class RiskLevel(Enum):
    """Risk levels"""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    VERY_HIGH = "VERY_HIGH"

class DEXProtocol(Enum):
    """DEX protocols"""
    UNISWAP_V2 = "UNISWAP_V2"
    UNISWAP_V3 = "UNISWAP_V3"
    SUSHISWAP = "SUSHISWAP"
    PANCAKESWAP = "PANCAKESWAP"

# Token addresses (Mainnet)
TOKEN_ADDRESSES = {
    'ethereum': {
        'WETH': '0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2',
        'USDC': '0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48',
        'USDT': '0xdAC17F958D2ee523a2206206994597C13D831ec7',
        'DAI': '0x6B175474E89094C44Da98b954EedeAC495271d0F',
    },
    'sepolia': {
        'WETH': '0xfFf9976782d46CC05630D1f6eBAb18b2324d6B14',
        'USDC': '0x1c7D4B196Cb0C7B01d743Fbc6116a902379C7238',
    }
}

# DEX Router addresses
DEX_ADDRESSES = {
    'ethereum': {
        DEXProtocol.UNISWAP_V2: '0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D',
        DEXProtocol.UNISWAP_V3: '0xE592427A0AEce92De3Edee1F18E0157C05861564',
        DEXProtocol.SUSHISWAP: '0xd9e1cE17f2641f24aE83637ab66a2cca9C378B9F',
    },
    'sepolia': {
        DEXProtocol.UNISWAP_V2: '0xC532a74256D3Db42D0Bf7a0400fEFDbad7694008',
    }
}

# Trading parameters
DEFAULT_SLIPPAGE = 0.5  # 0.5%
MAX_SLIPPAGE = 5.0      # 5%
MIN_TRADE_SIZE = 50.0   # $50
MAX_GAS_PRICE = 200000000000  # 200 Gwei

# API endpoints
COINGECKO_API_URL = "https://api.coingecko.com/api/v3"
THE_GRAPH_API_URL = "https://api.thegraph.com/subgraphs/name/uniswap/uniswap-v2"