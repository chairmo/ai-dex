"""
General Utility Functions
"""

import asyncio
import time
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_DOWN
import random

from src.utils.logger import setup_logger

class Helpers:
    """
    General utility functions for the trading bot
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
    
    @staticmethod
    def format_amount(amount: float, decimals: int = 8) -> str:
        """
        Format amount with specified decimal places
        
        Args:
            amount: Amount to format
            decimals: Number of decimal places
            
        Returns:
            Formatted amount string
        """
        try:
            return f"{amount:.{decimals}f}"
        except (ValueError, TypeError):
            return str(amount)
    
    @staticmethod
    def calculate_percentage_change(old_value: float, new_value: float) -> float:
        """
        Calculate percentage change between two values
        
        Args:
            old_value: Original value
            new_value: New value
            
        Returns:
            Percentage change
        """
        try:
            if old_value == 0:
                return 0
            return ((new_value - old_value) / old_value) * 100
        except (ValueError, TypeError, ZeroDivisionError):
            return 0
    
    @staticmethod
    def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
        """
        Safe division with error handling
        
        Args:
            numerator: Numerator
            denominator: Denominator
            default: Default value if division fails
            
        Returns:
            Division result or default value
        """
        try:
            if denominator == 0:
                return default
            return numerator / denominator
        except (ValueError, TypeError, ZeroDivisionError):
            return default
    
    @staticmethod
    def generate_id(prefix: str = "id") -> str:
        """
        Generate a unique ID
        
        Args:
            prefix: ID prefix
            
        Returns:
            Unique ID string
        """
        timestamp = int(time.time() * 1000)
        random_suffix = random.randint(1000, 9999)
        return f"{prefix}_{timestamp}_{random_suffix}"
    
    @staticmethod
    def normalize_decimal(value: Any, precision: int = 18) -> Decimal:
        """
        Normalize decimal value with specified precision
        
        Args:
            value: Value to normalize
            precision: Decimal precision
            
        Returns:
            Normalized Decimal
        """
        try:
            if isinstance(value, Decimal):
                decimal_value = value
            else:
                decimal_value = Decimal(str(value))
            
            return decimal_value.quantize(
                Decimal('1.' + '0' * precision),
                rounding=ROUND_DOWN
            )
        except (ValueError, TypeError):
            return Decimal('0')
    
    @staticmethod
    def datetime_to_timestamp(dt: datetime) -> int:
        """
        Convert datetime to timestamp
        
        Args:
            dt: Datetime object
            
        Returns:
            Unix timestamp
        """
        return int(dt.timestamp())
    
    @staticmethod
    def timestamp_to_datetime(timestamp: int) -> datetime:
        """
        Convert timestamp to datetime
        
        Args:
            timestamp: Unix timestamp
            
        Returns:
            Datetime object
        """
        return datetime.fromtimestamp(timestamp)
    
    @staticmethod
    def format_duration(seconds: float) -> str:
        """
        Format duration in seconds to human-readable string
        
        Args:
            seconds: Duration in seconds
            
        Returns:
            Formatted duration string
        """
        try:
            if seconds < 60:
                return f"{seconds:.1f}s"
            elif seconds < 3600:
                minutes = seconds / 60
                return f"{minutes:.1f}m"
            elif seconds < 86400:
                hours = seconds / 3600
                return f"{hours:.1f}h"
            else:
                days = seconds / 86400
                return f"{days:.1f}d"
        except (ValueError, TypeError):
            return "0s"
    
    @staticmethod
    def deep_merge(dict1: Dict, dict2: Dict) -> Dict:
        """
        Deep merge two dictionaries
        
        Args:
            dict1: First dictionary
            dict2: Second dictionary
            
        Returns:
            Merged dictionary
        """
        result = dict1.copy()
        
        for key, value in dict2.items():
            if (key in result and isinstance(result[key], dict) 
                and isinstance(value, dict)):
                result[key] = Helpers.deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    @staticmethod
    def filter_dict(data: Dict, keys: List[str]) -> Dict:
        """
        Filter dictionary to include only specified keys
        
        Args:
            data: Dictionary to filter
            keys: Keys to include
            
        Returns:
            Filtered dictionary
        """
        return {key: data[key] for key in keys if key in data}
    
    @staticmethod
    def chunk_list(lst: List, chunk_size: int) -> List[List]:
        """
        Split list into chunks of specified size
        
        Args:
            lst: List to chunk
            chunk_size: Size of each chunk
            
        Returns:
            List of chunks
        """
        return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]
    
    @staticmethod
    async def async_retry(operation, max_retries: int = 3, 
                         delay: float = 1.0, backoff: float = 2.0,
                         exceptions: tuple = (Exception,)):
        """
        Retry an async operation with exponential backoff
        
        Args:
            operation: Async function to retry
            max_retries: Maximum number of retries
            delay: Initial delay between retries
            backoff: Backoff multiplier
            exceptions: Exceptions to catch and retry on
            
        Returns:
            Operation result
            
        Raises:
            Exception: If all retries fail
        """
        last_exception = None
        
        for attempt in range(max_retries + 1):
            try:
                return await operation()
            except exceptions as e:
                last_exception = e
                if attempt < max_retries:
                    wait_time = delay * (backoff ** attempt)
                    await asyncio.sleep(wait_time)
        
        raise last_exception
    
    @staticmethod
    def validate_email(email: str) -> bool:
        """
        Validate email format
        
        Args:
            email: Email address to validate
            
        Returns:
            Whether email is valid
        """
        import re
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    @staticmethod
    def format_currency(amount: float, currency: str = 'USD') -> str:
        """
        Format currency amount
        
        Args:
            amount: Amount to format
            currency: Currency code
            
        Returns:
            Formatted currency string
        """
        try:
            if currency == 'USD':
                return f"${amount:,.2f}"
            elif currency == 'EUR':
                return f"€{amount:,.2f}"
            else:
                return f"{amount:,.2f} {currency}"
        except (ValueError, TypeError):
            return f"0.00 {currency}"
    
    @staticmethod
    def calculate_compound_interest(principal: float, rate: float, 
                                  periods: int) -> float:
        """
        Calculate compound interest
        
        Args:
            principal: Initial amount
            rate: Interest rate per period (as decimal)
            periods: Number of periods
            
        Returns:
            Final amount after compound interest
        """
        try:
            return principal * ((1 + rate) ** periods)
        except (ValueError, TypeError):
            return principal
    
    @staticmethod
    def sanitize_string(text: str) -> str:
        """
        Sanitize string by removing special characters
        
        Args:
            text: Text to sanitize
            
        Returns:
            Sanitized text
        """
        import re
        # Remove non-alphanumeric characters except spaces, dots, and underscores
        return re.sub(r'[^\w\s\._-]', '', text)