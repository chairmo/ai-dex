"""
Logging configuration and utilities
"""

import logging
import logging.handlers
import os
from typing import Optional

from src.core.config import config

def setup_logger(name: str, log_level: Optional[str] = None) -> logging.Logger:
    """
    Setup logger with consistent configuration
    
    Args:
        name: Logger name
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    
    if log_level is None:
        log_level = config.get('logging.level', 'INFO')
    
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Avoid adding handlers multiple times
    if logger.handlers:
        return logger
    
    # Create formatter
    formatter = logging.Formatter(
        config.get('logging.format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(getattr(logging, log_level.upper()))
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler
    log_file = config.get('logging.file', 'logs/trading.log')
    os.makedirs(os.path.dirname(log_file), exist_ok=True)
    
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=config.get('logging.max_size', 10485760),  # 10MB
        backupCount=config.get('logging.backup_count', 5)
    )
    file_handler.setLevel(getattr(logging, log_level.upper()))
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger

class TradeLogger:
    """Specialized logger for trading activities"""
    
    def __init__(self):
        self.logger = setup_logger('trading')
        self.audit_logger = setup_logger('audit')
    
    def log_trade(self, trade_data: dict):
        """Log trade execution"""
        self.logger.info(
            f"TRADE_EXECUTED: {trade_data['action']} {trade_data['symbol']} "
            f"Qty: {trade_data['quantity']} Price: {trade_data['price']} "
            f"PNL: {trade_data.get('pnl', 'N/A')}"
        )
        
        # Audit log for compliance
        self.audit_logger.info(
            f"AUDIT: {trade_data['id']} | {trade_data['action']} | "
            f"{trade_data['symbol']} | {trade_data['quantity']} | "
            f"{trade_data['price']} | {trade_data['timestamp']}"
        )
    
    def log_signal(self, signal_data: dict):
        """Log trading signal"""
        self.logger.info(
            f"SIGNAL: {signal_data['action']} {signal_data['symbol']} "
            f"Strength: {signal_data['strength']} Confidence: {signal_data['confidence']:.2f}"
        )
    
    def log_error(self, error_msg: str, context: dict = None):
        """Log error with context"""
        if context:
            self.logger.error(f"ERROR: {error_msg} | Context: {context}")
        else:
            self.logger.error(f"ERROR: {error_msg}")
    
    def log_performance(self, metrics: dict):
        """Log performance metrics"""
        self.logger.info(
            f"PERFORMANCE: Portfolio: ${metrics['portfolio_value']:.2f} | "
            f"Win Rate: {metrics['win_rate']:.2%} | "
            f"Sharpe: {metrics['sharpe_ratio']:.2f} | "
            f"Drawdown: {metrics['max_drawdown']:.2%}"
        )

# Global trade logger instance
trade_logger = TradeLogger()