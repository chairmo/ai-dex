#!/usr/bin/env python3
"""
Main entry point for AI DEX Trading Bot
"""

import asyncio
import sys
import signal
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent / 'src'
sys.path.insert(0, str(src_path))

from src.core.bot import AIDEXTradingBot
from src.core.config import config
from src.utils.logger import setup_logger

class TradingBotApp:
    """
    Main application class for the trading bot
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.bot = None
        
    async def startup(self):
        """Application startup routine"""
        try:
            self.logger.info("🚀 Starting AI DEX Trading Bot Application...")
            
            # Initialize trading bot
            self.bot = AIDEXTradingBot()
            
            # Setup signal handlers
            self.setup_signal_handlers()
            
            # Start the bot
            await self.bot.start()
            
        except Exception as e:
            self.logger.error(f"Application startup failed: {e}")
            await self.shutdown()
    
    async def shutdown(self):
        """Application shutdown routine"""
        try:
            self.logger.info("🛑 Shutting down AI DEX Trading Bot Application...")
            
            if self.bot:
                await self.bot.stop()
            
            self.logger.info("✅ Application shutdown completed")
            
        except Exception as e:
            self.logger.error(f"Application shutdown error: {e}")
        finally:
            # Ensure process exits
            sys.exit(0)
    
    def setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, initiating shutdown...")
        asyncio.create_task(self.shutdown())

async def main():
    """Main application entry point"""
    app = TradingBotApp()
    
    try:
        await app.startup()
    except KeyboardInterrupt:
        await app.shutdown()
    except Exception as e:
        app.logger.error(f"Application error: {e}")
        await app.shutdown()

if __name__ == "__main__":
    # Run the application
    asyncio.run(main())