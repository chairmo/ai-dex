#!/usr/bin/env python3
"""
Script to run the trading bot with different configurations
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / 'src'
sys.path.insert(0, str(src_path))

from src.core.bot import AIDEXTradingBot
from src.utils.logger import setup_logger

def parse_arguments():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(description='AI DEX Trading Bot')
    
    parser.add_argument(
        '--mode', 
        choices=['live', 'paper', 'backtest'],
        default='paper',
        help='Trading mode (default: paper)'
    )
    
    parser.add_argument(
        '--config',
        type=str,
        default='config/development.yaml',
        help='Configuration file path'
    )
    
    parser.add_argument(
        '--strategy',
        type=str,
        default='mean_reversion',
        help='Trading strategy to use'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose logging'
    )
    
    return parser.parse_args()

async def run_bot():
    """Run the trading bot"""
    args = parse_arguments()
    
    # Setup logger
    log_level = 'DEBUG' if args.verbose else 'INFO'
    logger = setup_logger('main', log_level)
    
    try:
        logger.info(f"Starting AI DEX Trading Bot in {args.mode} mode...")
        
        # Initialize bot
        bot = AIDEXTradingBot()
        
        # Start bot
        await bot.start()
        
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Bot error: {e}")
        raise
    finally:
        if 'bot' in locals():
            await bot.stop()

if __name__ == "__main__":
    asyncio.run(run_bot())