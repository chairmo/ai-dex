"""
Stop Loss Management System
"""

from typing import Dict, List, Optional
from datetime import datetime
import asyncio

from src.core.constants import TradingAction
from src.utils.logger import setup_logger

class StopLossManager:
    """
    Advanced stop loss management with multiple strategies
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.active_stops = {}
        self.stop_history = []
        
    async def create_stop_loss(self, position: Dict, stop_type: str = 'TRAILING',
                             stop_params: Dict = None) -> str:
        """
        Create a stop loss for a position
        
        Args:
            position: Position dictionary
            stop_type: Type of stop loss ('FIXED', 'TRAILING', 'VOLATILITY')
            stop_params: Stop loss parameters
            
        Returns:
            Stop loss ID
        """
        try:
            stop_id = f"stop_{position.get('id', 'unknown')}_{datetime.now().timestamp()}"
            
            default_params = {
                'initial_stop_pct': 0.10,  # 10% initial stop
                'trailing_activation_pct': 0.05,  # 5% profit activates trailing
                'volatility_multiplier': 2.0,  # 2x ATR for volatility stops
            }
            
            params = {**default_params, **(stop_params or {})}
            
            stop_loss = {
                'id': stop_id,
                'position_id': position.get('id'),
                'symbol': position.get('symbol'),
                'stop_type': stop_type,
                'params': params,
                'created_at': datetime.now(),
                'is_active': True,
                'current_stop_price': await self.calculate_initial_stop(position, stop_type, params)
            }
            
            self.active_stops[stop_id] = stop_loss
            self.logger.info(f"Created {stop_type} stop loss for {position.get('symbol')} at {stop_loss['current_stop_price']}")
            
            return stop_id
            
        except Exception as e:
            self.logger.error(f"Stop loss creation failed: {e}")
            raise
    
    async def check_stop_losses(self, current_prices: Dict) -> List[Dict]:
        """
        Check all active stop losses against current prices
        
        Args:
            current_prices: Dictionary of current prices by symbol
            
        Returns:
            List of triggered stop losses
        """
        triggered_stops = []
        
        for stop_id, stop_loss in list(self.active_stops.items()):
            if not stop_loss['is_active']:
                continue
                
            symbol = stop_loss['symbol']
            current_price = current_prices.get(symbol)
            
            if current_price is None:
                continue
            
            # Check if stop loss is triggered
            is_triggered = await self.check_stop_triggered(stop_loss, current_price)
            
            if is_triggered:
                triggered_stops.append(stop_loss)
                stop_loss['is_active'] = False
                stop_loss['triggered_at'] = datetime.now()
                stop_loss['trigger_price'] = current_price
                
                self.logger.info(f"Stop loss triggered for {symbol} at {current_price}")
        
        return triggered_stops
    
    async def check_stop_triggered(self, stop_loss: Dict, current_price: float) -> bool:
        """Check if a specific stop loss is triggered"""
        stop_type = stop_loss['stop_type']
        
        if stop_type == 'FIXED':
            return await self.check_fixed_stop(stop_loss, current_price)
        elif stop_type == 'TRAILING':
            return await self.check_trailing_stop(stop_loss, current_price)
        elif stop_type == 'VOLATILITY':
            return await self.check_volatility_stop(stop_loss, current_price)
        elif stop_type == 'TIME':
            return await self.check_time_stop(stop_loss)
        else:
            self.logger.warning(f"Unknown stop type: {stop_type}")
            return False
    
    async def check_fixed_stop(self, stop_loss: Dict, current_price: float) -> bool:
        """Check fixed percentage stop loss"""
        try:
            entry_price = stop_loss.get('entry_price', 0)
            stop_pct = stop_loss['params'].get('initial_stop_pct', 0.10)
            
            if entry_price <= 0:
                return False
            
            # For long positions, stop below entry
            stop_price = entry_price * (1 - stop_pct)
            
            return current_price <= stop_price
            
        except Exception as e:
            self.logger.warning(f"Fixed stop check failed: {e}")
            return False
    
    async def check_trailing_stop(self, stop_loss: Dict, current_price: float) -> bool:
        """Check trailing stop loss"""
        try:
            entry_price = stop_loss.get('entry_price', 0)
            current_stop = stop_loss.get('current_stop_price', 0)
            trail_pct = stop_loss['params'].get('trailing_stop_pct', 0.05)
            activation_pct = stop_loss['params'].get('trailing_activation_pct', 0.05)
            
            if entry_price <= 0:
                return False
            
            # Check if we should activate trailing
            profit_pct = (current_price - entry_price) / entry_price
            
            if profit_pct >= activation_pct:
                # Update trailing stop
                new_stop = current_price * (1 - trail_pct)
                
                # Only move stop up, not down
                if new_stop > current_stop:
                    stop_loss['current_stop_price'] = new_stop
                    self.logger.debug(f"Updated trailing stop for {stop_loss['symbol']} to {new_stop}")
            
            return current_price <= stop_loss['current_stop_price']
            
        except Exception as e:
            self.logger.warning(f"Trailing stop check failed: {e}")
            return False
    
    async def check_volatility_stop(self, stop_loss: Dict, current_price: float) -> bool:
        """Check volatility-based stop loss"""
        try:
            entry_price = stop_loss.get('entry_price', 0)
            atr = stop_loss.get('atr', 0)  # Average True Range
            multiplier = stop_loss['params'].get('volatility_multiplier', 2.0)
            
            if entry_price <= 0 or atr <= 0:
                return False
            
            # Calculate stop based on volatility
            stop_distance = atr * multiplier
            stop_price = entry_price - stop_distance
            
            return current_price <= stop_price
            
        except Exception as e:
            self.logger.warning(f"Volatility stop check failed: {e}")
            return False
    
    async def check_time_stop(self, stop_loss: Dict) -> bool:
        """Check time-based stop loss"""
        try:
            max_holding_days = stop_loss['params'].get('max_holding_days', 30)
            created_at = stop_loss.get('created_at', datetime.now())
            
            holding_days = (datetime.now() - created_at).days
            
            return holding_days >= max_holding_days
            
        except Exception as e:
            self.logger.warning(f"Time stop check failed: {e}")
            return False
    
    async def calculate_initial_stop(self, position: Dict, stop_type: str, params: Dict) -> float:
        """Calculate initial stop loss price"""
        try:
            entry_price = position.get('entry_price', 0)
            
            if stop_type == 'FIXED':
                stop_pct = params.get('initial_stop_pct', 0.10)
                return entry_price * (1 - stop_pct)
            
            elif stop_type == 'TRAILING':
                # Initial fixed stop until trailing activates
                stop_pct = params.get('initial_stop_pct', 0.10)
                return entry_price * (1 - stop_pct)
            
            elif stop_type == 'VOLATILITY':
                atr = position.get('atr', entry_price * 0.02)  # Default 2% ATR
                multiplier = params.get('volatility_multiplier', 2.0)
                return entry_price - (atr * multiplier)
            
            else:
                # Default fixed stop
                return entry_price * (1 - 0.10)
                
        except Exception as e:
            self.logger.warning(f"Initial stop calculation failed: {e}")
            return entry_price * (1 - 0.10)  # Default 10% stop
    
    async def update_stop_loss(self, stop_id: str, new_params: Dict):
        """Update stop loss parameters"""
        try:
            if stop_id in self.active_stops:
                self.active_stops[stop_id]['params'].update(new_params)
                self.logger.info(f"Updated stop loss {stop_id}")
        except Exception as e:
            self.logger.error(f"Stop loss update failed: {e}")
    
    async def remove_stop_loss(self, stop_id: str):
        """Remove a stop loss"""
        try:
            if stop_id in self.active_stops:
                del self.active_stops[stop_id]
                self.logger.info(f"Removed stop loss {stop_id}")
        except Exception as e:
            self.logger.error(f"Stop loss removal failed: {e}")
    
    async def get_active_stops(self) -> List[Dict]:
        """Get all active stop losses"""
        return list(self.active_stops.values())
    
    async def get_stop_history(self) -> List[Dict]:
        """Get stop loss history"""
        return self.stop_history