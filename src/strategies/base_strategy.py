"""
Base Strategy Class for all trading strategies
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from datetime import datetime

from src.core.constants import TradingAction, TimeFrame
from src.utils.logger import setup_logger

class BaseStrategy(ABC):
    """
    Abstract base class for all trading strategies
    """
    
    def __init__(self, name: str, config: Dict):
        self.name = name
        self.config = config
        self.logger = setup_logger(f"strategy.{name}")
        
        # Strategy state
        self.is_active = True
        self.positions = []
        self.performance_metrics = {}
        self.last_signal_time = None
        
    @abstractmethod
    async def generate_signal(self, market_data: Dict) -> Dict:
        """
        Generate trading signal based on market data
        
        Args:
            market_data: Market data dictionary
            
        Returns:
            Trading signal with action, confidence, etc.
        """
        pass
    
    @abstractmethod
    async def calculate_indicators(self, market_data: Dict) -> Dict:
        """
        Calculate strategy-specific indicators
        
        Args:
            market_data: Market data dictionary
            
        Returns:
            Strategy indicators
        """
        pass
    
    async def validate_signal(self, signal: Dict) -> bool:
        """
        Validate generated signal
        
        Args:
            signal: Trading signal to validate
            
        Returns:
            Whether signal is valid
        """
        try:
            # Check required fields
            required_fields = ['action', 'confidence', 'symbol']
            for field in required_fields:
                if field not in signal:
                    self.logger.error(f"Missing required field in signal: {field}")
                    return False
            
            # Validate confidence range
            confidence = signal.get('confidence', 0)
            if not (0 <= confidence <= 1):
                self.logger.error(f"Invalid confidence value: {confidence}")
                return False
            
            # Validate action
            valid_actions = [action.value for action in TradingAction]
            if signal['action'] not in valid_actions:
                self.logger.error(f"Invalid action: {signal['action']}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Signal validation error: {e}")
            return False
    
    async def update_parameters(self, new_params: Dict):
        """
        Update strategy parameters
        
        Args:
            new_params: New strategy parameters
        """
        try:
            self.config.update(new_params)
            self.logger.info(f"Strategy parameters updated: {new_params}")
        except Exception as e:
            self.logger.error(f"Parameter update failed: {e}")
    
    async def get_strategy_status(self) -> Dict:
        """
        Get current strategy status
        
        Returns:
            Strategy status dictionary
        """
        return {
            'name': self.name,
            'is_active': self.is_active,
            'positions_count': len(self.positions),
            'last_signal_time': self.last_signal_time,
            'performance_metrics': self.performance_metrics,
            'config': self.config
        }
    
    async def enable(self):
        """Enable the strategy"""
        self.is_active = True
        self.logger.info(f"Strategy {self.name} enabled")
    
    async def disable(self):
        """Disable the strategy"""
        self.is_active = False
        self.logger.info(f"Strategy {self.name} disabled")
    
    async def cleanup(self):
        """Cleanup strategy resources"""
        self.logger.info(f"Strategy {self.name} cleanup completed")