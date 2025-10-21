# src/api/websocket_server.py
import asyncio
import websockets
import json
from typing import Dict, Set, Any
from datetime import datetime
import jwt

from ..core.config import Config
from ..core.bot import TradingBot
from ..utils.logger import Logging
from ..utils.security import SecurityUtils

logger = Logging.get_logger(__name__)

class WebSocketServer:
    """
    WebSocket server for real-time updates and trading signals
    """
    
    def __init__(self, config: Config, trading_bot: TradingBot):
        self.config = config
        self.bot = trading_bot
        self.connections: Set[websockets.WebSocketServerProtocol] = set()
        self.authenticated_connections: Set[websockets.WebSocketServerProtocol] = set()
    
    async def start_server(self):
        """Start WebSocket server"""
        host = self.config.get("websocket.host", "0.0.0.0")
        port = self.config.get("websocket.port", 8765)
        
        logger.info(f"Starting WebSocket server on {host}:{port}")
        
        async with websockets.serve(self.handle_connection, host, port):
            await asyncio.Future()  # Run forever
    
    async def handle_connection(self, websocket: websockets.WebSocketServerProtocol, path: str):
        """Handle new WebSocket connection"""
        self.connections.add(websocket)
        logger.info(f"New WebSocket connection: {websocket.remote_address}")
        
        try:
            # Wait for authentication
            auth_message = await asyncio.wait_for(websocket.recv(), timeout=30.0)
            auth_data = json.loads(auth_message)
            
            if await self.authenticate_client(websocket, auth_data):
                await self.send_message(websocket, {"type": "auth_success", "message": "Authenticated"})
                await self.handle_authenticated_connection(websocket)
            else:
                await self.send_message(websocket, {"type": "auth_failed", "message": "Authentication failed"})
                await websocket.close()
                
        except asyncio.TimeoutError:
            logger.warning(f"Authentication timeout for {websocket.remote_address}")
            await websocket.close()
        except Exception as e:
            logger.error(f"Error handling connection: {e}")
            await websocket.close()
        finally:
            self.connections.discard(websocket)
            self.authenticated_connections.discard(websocket)
    
    async def authenticate_client(self, websocket: websockets.WebSocketServerProtocol, auth_data: Dict) -> bool:
        """Authenticate WebSocket client"""
        try:
            token = auth_data.get('token')
            if not token:
                return False
            
            # Verify JWT token
            if SecurityUtils.verify_jwt_token(token):
                self.authenticated_connections.add(websocket)
                return True
            
            return False
        except Exception as e:
            logger.error(f"Authentication error: {e}")
            return False
    
    async def handle_authenticated_connection(self, websocket: websockets.WebSocketServerProtocol):
        """Handle authenticated WebSocket connection"""
        try:
            async for message in websocket:
                await self.handle_client_message(websocket, message)
        except websockets.exceptions.ConnectionClosed:
            logger.info(f"WebSocket connection closed: {websocket.remote_address}")
        except Exception as e:
            logger.error(f"Error in WebSocket handler: {e}")
    
    async def handle_client_message(self, websocket: websockets.WebSocketServerProtocol, message: str):
        """Handle incoming client messages"""
        try:
            data = json.loads(message)
            message_type = data.get('type')
            
            if message_type == 'subscribe':
                await self.handle_subscription(websocket, data)
            elif message_type == 'unsubscribe':
                await self.handle_unsubscription(websocket, data)
            elif message_type == 'ping':
                await self.send_message(websocket, {'type': 'pong', 'timestamp': datetime.now().isoformat()})
            else:
                await self.send_message(websocket, {
                    'type': 'error', 
                    'message': f'Unknown message type: {message_type}'
                })
                
        except json.JSONDecodeError:
            await self.send_message(websocket, {
                'type': 'error', 
                'message': 'Invalid JSON format'
            })
        except Exception as e:
            logger.error(f"Error handling client message: {e}")
    
    async def handle_subscription(self, websocket: websockets.WebSocketServerProtocol, data: Dict):
        """Handle channel subscriptions"""
        channels = data.get('channels', [])
        
        for channel in channels:
            # Store subscription info (in production, use proper data structures)
            await self.send_message(websocket, {
                'type': 'subscription_success',
                'channel': channel,
                'message': f'Subscribed to {channel}'
            })
    
    async def handle_unsubscription(self, websocket: websockets.WebSocketServerProtocol, data: Dict):
        """Handle channel unsubscriptions"""
        channels = data.get('channels', [])
        
        for channel in channels:
            await self.send_message(websocket, {
                'type': 'unsubscription_success',
                'channel': channel,
                'message': f'Unsubscribed from {channel}'
            })
    
    async def send_message(self, websocket: websockets.WebSocketServerProtocol, message: Dict):
        """Send message to specific WebSocket client"""
        try:
            await websocket.send(json.dumps(message))
        except Exception as e:
            logger.error(f"Error sending message to {websocket.remote_address}: {e}")
    
    async def broadcast_to_authenticated(self, message: Dict):
        """Broadcast message to all authenticated clients"""
        if not self.authenticated_connections:
            return
        
        disconnected = set()
        
        for websocket in self.authenticated_connections:
            try:
                await self.send_message(websocket, message)
            except Exception as e:
                logger.error(f"Error broadcasting to {websocket.remote_address}: {e}")
                disconnected.add(websocket)
        
        # Remove disconnected clients
        for websocket in disconnected:
            self.authenticated_connections.discard(websocket)
    
    # Real-time update methods
    async def broadcast_trading_signal(self, signal: Dict):
        """Broadcast new trading signal"""
        await self.broadcast_to_authenticated({
            'type': 'trading_signal',
            'data': signal,
            'timestamp': datetime.now().isoformat()
        })
    
    async def broadcast_portfolio_update(self, portfolio: Dict):
        """Broadcast portfolio update"""
        await self.broadcast_to_authenticated({
            'type': 'portfolio_update',
            'data': portfolio,
            'timestamp': datetime.now().isoformat()
        })
    
    async def broadcast_market_data(self, market_data: Dict):
        """Broadcast market data update"""
        await self.broadcast_to_authenticated({
            'type': 'market_data',
            'data': market_data,
            'timestamp': datetime.now().isoformat()
        })
    
    async def broadcast_system_alert(self, alert: Dict):
        """Broadcast system alert"""
        await self.broadcast_to_authenticated({
            'type': 'system_alert',
            'data': alert,
            'timestamp': datetime.now().isoformat()
        })