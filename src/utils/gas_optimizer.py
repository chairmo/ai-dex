# src/utils/gas_optimizer.py
import asyncio
from typing import Dict, Optional, Tuple
from web3 import Web3
from datetime import datetime, timedelta
import statistics
from .logger import Logging
from .time_utils import TimeUtils

logger = Logging.get_logger(__name__)

class GasOptimizer:
    """
    Ethereum gas price optimizer for cost-effective transaction execution
    """
    
    def __init__(self, web3: Web3, config: Dict):
        self.web3 = web3
        self.config = config
        self.gas_history = []
        self.max_history_size = config.get('gas_optimizer.max_history_size', 100)
        self.urgency_levels = {
            'low': 0.8,      # Wait for cheap gas
            'normal': 1.0,   # Standard priority
            'high': 1.2,     # Willing to pay more
            'urgent': 1.5    # Critical transactions
        }
    
    async def get_optimal_gas_price(self, urgency: str = 'normal') -> Tuple[int, Dict]:
        """
        Get optimal gas price based on network conditions and urgency
        Returns (gas_price_in_wei, gas_info)
        """
        try:
            # Get current gas prices from multiple sources
            current_gas = await self._get_current_gas_prices()
            historical_data = self._analyze_gas_patterns()
            
            # Calculate optimal gas price
            base_price = self._calculate_base_price(current_gas, historical_data)
            urgency_multiplier = self.urgency_levels.get(urgency, 1.0)
            optimal_price = int(base_price * urgency_multiplier)
            
            # Ensure price is within reasonable bounds
            min_price = self.config.get('gas_optimizer.min_gas_price', 10 * 10**9)  # 10 Gwei
            max_price = self.config.get('gas_optimizer.max_gas_price', 200 * 10**9) # 200 Gwei
            optimal_price = max(min_price, min(optimal_price, max_price))
            
            gas_info = {
                'optimal_gas_price_gwei': optimal_price / 10**9,
                'base_gas_price_gwei': base_price / 10**9,
                'urgency_multiplier': urgency_multiplier,
                'current_network_conditions': current_gas,
                'confidence': self._calculate_confidence(current_gas, historical_data),
                'estimated_confirmation_time': await self._estimate_confirmation_time(optimal_price)
            }
            
            logger.debug(f"Optimal gas price: {gas_info['optimal_gas_price_gwei']:.2f} Gwei")
            
            return optimal_price, gas_info
            
        except Exception as e:
            logger.error(f"Error calculating optimal gas price: {e}")
            # Fallback to current gas price
            current_price = self.web3.eth.gas_price
            return current_price, {'error': str(e), 'fallback_used': True}
    
    async def _get_current_gas_prices(self) -> Dict:
        """Get current gas prices from multiple sources"""
        try:
            # Get from Web3
            current_block = self.web3.eth.get_block('latest')
            base_fee = current_block.get('baseFeePerGas', 0)
            
            # Get gas price from node
            gas_price = self.web3.eth.gas_price
            
            # Try to get from gas station API (simulated)
            gas_station_data = await self._get_gas_station_data()
            
            return {
                'base_fee': base_fee,
                'current_gas_price': gas_price,
                'gas_station_low': gas_station_data.get('low', gas_price * 0.9),
                'gas_station_standard': gas_station_data.get('standard', gas_price),
                'gas_station_fast': gas_station_data.get('fast', gas_price * 1.1),
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Error getting current gas prices: {e}")
            return {'current_gas_price': self.web3.eth.gas_price}
    
    async def _get_gas_station_data(self) -> Dict:
        """Get gas price data from external gas station APIs"""
        # In production, integrate with real gas station APIs
        # This is a simplified simulation
        try:
            current_price = self.web3.eth.gas_price
            return {
                'low': int(current_price * 0.8),
                'standard': current_price,
                'fast': int(current_price * 1.2),
                'rapid': int(current_price * 1.5)
            }
        except Exception as e:
            logger.warning(f"Failed to get gas station data: {e}")
            return {}
    
    def _analyze_gas_patterns(self) -> Dict:
        """Analyze historical gas patterns for prediction"""
        if not self.gas_history:
            return {}
        
        recent_prices = [entry['current_gas_price'] for entry in self.gas_history[-24:]]  # Last 24 entries
        
        return {
            'mean': statistics.mean(recent_prices),
            'median': statistics.median(recent_prices),
            'std_dev': statistics.stdev(recent_prices) if len(recent_prices) > 1 else 0,
            'min': min(recent_prices),
            'max': max(recent_prices),
            'trend': self._calculate_trend(recent_prices)
        }
    
    def _calculate_trend(self, prices: list) -> str:
        """Calculate gas price trend"""
        if len(prices) < 2:
            return 'stable'
        
        recent_changes = []
        for i in range(1, min(6, len(prices))):
            change = (prices[-i] - prices[-i-1]) / prices[-i-1]
            recent_changes.append(change)
        
        avg_change = sum(recent_changes) / len(recent_changes)
        
        if avg_change > 0.05:
            return 'rising'
        elif avg_change < -0.05:
            return 'falling'
        else:
            return 'stable'
    
    def _calculate_base_price(self, current_gas: Dict, historical_data: Dict) -> int:
        """Calculate base gas price using multiple factors"""
        prices = []
        weights = []
        
        # Current gas price (weight: 0.4)
        prices.append(current_gas['current_gas_price'])
        weights.append(0.4)
        
        # Gas station standard (weight: 0.3)
        if 'gas_station_standard' in current_gas:
            prices.append(current_gas['gas_station_standard'])
            weights.append(0.3)
        
        # Historical median (weight: 0.3)
        if historical_data and 'median' in historical_data:
            prices.append(historical_data['median'])
            weights.append(0.3)
        
        # Calculate weighted average
        total_weight = sum(weights)
        weighted_sum = sum(p * w for p, w in zip(prices, weights))
        
        return int(weighted_sum / total_weight)
    
    def _calculate_confidence(self, current_gas: Dict, historical_data: Dict) -> float:
        """Calculate confidence score for gas price prediction"""
        confidence = 0.5  # Base confidence
        
        # Increase confidence if we have historical data
        if historical_data:
            confidence += 0.2
        
        # Increase confidence if gas station data is available
        if 'gas_station_standard' in current_gas:
            confidence += 0.2
        
        # Adjust based on volatility
        if historical_data and historical_data.get('std_dev', 0) > 0:
            volatility_ratio = historical_data['std_dev'] / historical_data['mean']
            if volatility_ratio < 0.1:  # Low volatility
                confidence += 0.1
            elif volatility_ratio > 0.3:  # High volatility
                confidence -= 0.1
        
        return min(1.0, max(0.0, confidence))
    
    async def _estimate_confirmation_time(self, gas_price: int) -> int:
        """Estimate transaction confirmation time in seconds"""
        try:
            # Simple estimation based on gas price
            current_avg_gas = self.web3.eth.gas_price
            price_ratio = gas_price / current_avg_gas
            
            if price_ratio >= 1.5:
                return 30  # Fast confirmation (30 seconds)
            elif price_ratio >= 1.0:
                return 60  # Normal confirmation (1 minute)
            elif price_ratio >= 0.8:
                return 120  # Slow confirmation (2 minutes)
            else:
                return 300  # Very slow confirmation (5 minutes)
                
        except Exception as e:
            logger.warning(f"Error estimating confirmation time: {e}")
            return 60  # Default to 1 minute
    
    def update_gas_history(self, gas_data: Dict):
        """Update gas price history"""
        self.gas_history.append(gas_data)
        
        # Keep history size manageable
        if len(self.gas_history) > self.max_history_size:
            self.gas_history = self.gas_history[-self.max_history_size:]
    
    async def wait_for_better_gas(self, target_price: int, timeout: int = 300) -> bool:
        """
        Wait for gas price to reach target level
        Returns True if target reached, False if timeout
        """
        logger.info(f"Waiting for gas price <= {target_price/10**9:.2f} Gwei (timeout: {timeout}s)")
        
        start_time = datetime.now()
        
        while (datetime.now() - start_time).total_seconds() < timeout:
            current_gas = self.web3.eth.gas_price
            
            if current_gas <= target_price:
                logger.info(f"Target gas price reached: {current_gas/10**9:.2f} Gwei")
                return True
            
            # Wait before checking again
            await asyncio.sleep(30)
        
        logger.warning(f"Timeout waiting for better gas price")
        return False