# src/api/rest_api.py
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Dict, List, Optional, Any
import uvicorn
import asyncio
from datetime import datetime
import json

from ..core.config import Config
from ..core.bot import TradingBot
from ..utils.logger import Logging
from ..utils.security import SecurityUtils
from .endpoints.health import HealthEndpoints
from .endpoints.portfolio import PortfolioEndpoints
from .endpoints.trading import TradingEndpoints
from .endpoints.analytics import AnalyticsEndpoints

logger = Logging.get_logger(__name__)
security = HTTPBearer()

class RESTAPI:
    """
    REST API server for trading bot management and monitoring
    """
    
    def __init__(self, config: Config, trading_bot: TradingBot):
        self.config = config
        self.bot = trading_bot
        self.app = FastAPI(
            title="Crypto Trading Bot API",
            description="REST API for AI-Powered Crypto Trading Bot",
            version="1.0.0"
        )
        self.setup_middleware()
        self.setup_routes()
        self.setup_dependencies()
    
    def setup_middleware(self):
        """Setup CORS and other middleware"""
        self.app.add_middleware(
            CORSMiddleware,
            allow_origins=self.config.get("api.allowed_origins", ["*"]),
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    
    def setup_routes(self):
        """Setup API routes"""
        
        # Health endpoints
        @self.app.get("/health", summary="Health check")
        async def health_check():
            return HealthEndpoints.health_check(self.bot)
        
        @self.app.get("/health/detailed", summary="Detailed health check")
        async def detailed_health():
            return HealthEndpoints.detailed_health(self.bot)
        
        # Portfolio endpoints
        @self.app.get("/portfolio/overview", summary="Portfolio overview")
        async def portfolio_overview():
            return await PortfolioEndpoints.get_portfolio_overview(self.bot)
        
        @self.app.get("/portfolio/positions", summary="Current positions")
        async def get_positions():
            return await PortfolioEndpoints.get_positions(self.bot)
        
        @self.app.get("/portfolio/performance", summary="Performance metrics")
        async def get_performance():
            return await PortfolioEndpoints.get_performance(self.bot)
        
        # Trading endpoints
        @self.app.post("/trading/start", summary="Start trading")
        async def start_trading(background_tasks: BackgroundTasks):
            return await TradingEndpoints.start_trading(self.bot, background_tasks)
        
        @self.app.post("/trading/stop", summary="Stop trading")
        async def stop_trading():
            return await TradingEndpoints.stop_trading(self.bot)
        
        @self.app.post("/trading/execute", summary="Execute manual trade")
        async def execute_trade(trade_request: Dict):
            return await TradingEndpoints.execute_trade(self.bot, trade_request)
        
        # Analytics endpoints
        @self.app.get("/analytics/signals", summary="Current trading signals")
        async def get_signals():
            return await AnalyticsEndpoints.get_signals(self.bot)
        
        @self.app.get("/analytics/market", summary="Market analysis")
        async def get_market_analysis():
            return await AnalyticsEndpoints.get_market_analysis(self.bot)
        
        @self.app.get("/analytics/backtest", summary="Run backtest")
        async def run_backtest(backtest_request: Dict):
            return await AnalyticsEndpoints.run_backtest(self.bot, backtest_request)
    
    def setup_dependencies(self):
        """Setup dependency injection"""
        
        async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
            """Verify JWT token"""
            if not SecurityUtils.verify_jwt_token(credentials.credentials):
                raise HTTPException(status_code=401, detail="Invalid token")
            return credentials
        
    async def start_server(self):
        """Start the REST API server"""
        host = self.config.get("api.host", "0.0.0.0")
        port = self.config.get("api.port", 8000)
        
        logger.info(f"Starting REST API server on {host}:{port}")
        
        config = uvicorn.Config(
            app=self.app,
            host=host,
            port=port,
            log_level="info"
        )
        server = uvicorn.Server(config)
        await server.serve()