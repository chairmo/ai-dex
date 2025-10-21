"""
Portfolio Manager for tracking positions and overall portfolio
"""

import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import pandas as pd

from src.core.constants import TradingAction
from src.utils.logger import setup_logger

class PortfolioManager:
    """
    Main portfolio management system
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Portfolio state
        self.positions = {}
        self.cash_balance = 10000.0  # Starting cash
        self.initial_balance = 10000.0
        self.trade_history = []
        self.performance_history = []
        
        # Portfolio configuration
        self.max_position_size = 0.1  # 10% max per position
        self.max_portfolio_risk = 0.02  # 2% max portfolio risk
        
        self.last_update = datetime.now()
        
    async def initialize(self, initial_balance: float = 10000.0):
        """Initialize portfolio manager"""
        self.cash_balance = initial_balance
        self.initial_balance = initial_balance
        self.logger.info(f"Portfolio manager initialized with ${initial_balance:,.2f}")
    
    async def update_position(self, trade_result: Dict):
        """
        Update portfolio with new trade result
        
        Args:
            trade_result: Trade execution result
        """
        try:
            symbol = trade_result.get('symbol')
            action = trade_result.get('action')
            quantity = trade_result.get('quantity', 0)
            price = trade_result.get('price', 0)
            fees = trade_result.get('fees', 0)
            
            if not symbol or quantity <= 0 or price <= 0:
                self.logger.error(f"Invalid trade result: {trade_result}")
                return
            
            trade_value = quantity * price
            
            if action == TradingAction.BUY:
                await self.execute_buy(symbol, quantity, price, fees, trade_result)
            elif action == TradingAction.SELL:
                await self.execute_sell(symbol, quantity, price, fees, trade_result)
            
            # Update performance metrics
            await self.update_performance_metrics()
            
            self.last_update = datetime.now()
            
        except Exception as e:
            self.logger.error(f"Position update failed: {e}")
    
    async def execute_buy(self, symbol: str, quantity: float, price: float, 
                         fees: float, trade_result: Dict):
        """Execute buy trade"""
        try:
            total_cost = (quantity * price) + fees
            
            # Check if we have sufficient cash
            if total_cost > self.cash_balance:
                self.logger.error(f"Insufficient cash for buy: ${total_cost:.2f} > ${self.cash_balance:.2f}")
                return
            
            # Update position
            if symbol in self.positions:
                # Average cost for existing position
                position = self.positions[symbol]
                total_quantity = position['quantity'] + quantity
                total_cost_basis = (position['quantity'] * position['avg_cost']) + total_cost
                avg_cost = total_cost_basis / total_quantity
                
                position.update({
                    'quantity': total_quantity,
                    'avg_cost': avg_cost,
                    'total_cost_basis': total_cost_basis,
                    'last_updated': datetime.now()
                })
            else:
                # New position
                self.positions[symbol] = {
                    'symbol': symbol,
                    'quantity': quantity,
                    'avg_cost': price,
                    'total_cost_basis': total_cost,
                    'entry_price': price,
                    'entry_time': datetime.now(),
                    'last_updated': datetime.now(),
                    'fees_paid': fees
                }
            
            # Update cash balance
            self.cash_balance -= total_cost
            
            # Record trade
            trade_record = {
                'id': trade_result.get('id', f"trade_{len(self.trade_history)}"),
                'timestamp': datetime.now(),
                'symbol': symbol,
                'action': TradingAction.BUY,
                'quantity': quantity,
                'price': price,
                'fees': fees,
                'total_value': total_cost,
                'cash_balance': self.cash_balance
            }
            self.trade_history.append(trade_record)
            
            self.logger.info(
                f"BUY: {quantity} {symbol} @ ${price:.2f}, "
                f"Cost: ${total_cost:.2f}, Cash: ${self.cash_balance:.2f}"
            )
            
        except Exception as e:
            self.logger.error(f"Buy execution failed: {e}")
            raise
    
    async def execute_sell(self, symbol: str, quantity: float, price: float,
                          fees: float, trade_result: Dict):
        """Execute sell trade"""
        try:
            if symbol not in self.positions:
                self.logger.error(f"No position found for {symbol}")
                return
            
            position = self.positions[symbol]
            
            if quantity > position['quantity']:
                self.logger.error(f"Insufficient quantity to sell: {quantity} > {position['quantity']}")
                return
            
            # Calculate P&L
            proceeds = (quantity * price) - fees
            cost_basis = quantity * position['avg_cost']
            pnl = proceeds - cost_basis
            pnl_percentage = (pnl / cost_basis) * 100 if cost_basis > 0 else 0
            
            # Update position
            if quantity == position['quantity']:
                # Close entire position
                del self.positions[symbol]
            else:
                # Partial sell
                position['quantity'] -= quantity
                position['total_cost_basis'] -= cost_basis
                position['last_updated'] = datetime.now()
            
            # Update cash balance
            self.cash_balance += proceeds
            
            # Record trade
            trade_record = {
                'id': trade_result.get('id', f"trade_{len(self.trade_history)}"),
                'timestamp': datetime.now(),
                'symbol': symbol,
                'action': TradingAction.SELL,
                'quantity': quantity,
                'price': price,
                'fees': fees,
                'total_value': proceeds,
                'pnl': pnl,
                'pnl_percentage': pnl_percentage,
                'cash_balance': self.cash_balance
            }
            self.trade_history.append(trade_record)
            
            self.logger.info(
                f"SELL: {quantity} {symbol} @ ${price:.2f}, "
                f"PnL: ${pnl:.2f} ({pnl_percentage:.2f}%), "
                f"Cash: ${self.cash_balance:.2f}"
            )
            
        except Exception as e:
            self.logger.error(f"Sell execution failed: {e}")
            raise
    
    async def get_current_value(self, current_prices: Dict = None) -> float:
        """
        Calculate current portfolio value
        
        Args:
            current_prices: Current prices for symbols
            
        Returns:
            Total portfolio value
        """
        try:
            position_value = 0.0
            
            for symbol, position in self.positions.items():
                if current_prices and symbol in current_prices:
                    price = current_prices[symbol]
                else:
                    # Use average cost if no current price
                    price = position['avg_cost']
                
                position_value += position['quantity'] * price
            
            total_value = self.cash_balance + position_value
            return total_value
            
        except Exception as e:
            self.logger.error(f"Portfolio value calculation failed: {e}")
            return self.cash_balance
    
    async def get_position_value(self, symbol: str, current_price: float = None) -> float:
        """Get current value of a specific position"""
        try:
            if symbol not in self.positions:
                return 0.0
            
            position = self.positions[symbol]
            price = current_price if current_price else position['avg_cost']
            
            return position['quantity'] * price
            
        except Exception as e:
            self.logger.warning(f"Position value calculation failed for {symbol}: {e}")
            return 0.0
    
    async def get_unrealized_pnl(self, current_prices: Dict) -> Dict:
        """Calculate unrealized P&L for all positions"""
        try:
            unrealized_pnl = {}
            total_unrealized = 0.0
            
            for symbol, position in self.positions.items():
                if symbol in current_prices:
                    current_price = current_prices[symbol]
                    current_value = position['quantity'] * current_price
                    cost_basis = position['total_cost_basis']
                    pnl = current_value - cost_basis
                    pnl_percentage = (pnl / cost_basis) * 100 if cost_basis > 0 else 0
                    
                    unrealized_pnl[symbol] = {
                        'current_value': current_value,
                        'cost_basis': cost_basis,
                        'unrealized_pnl': pnl,
                        'unrealized_pnl_percentage': pnl_percentage,
                        'current_price': current_price,
                        'quantity': position['quantity']
                    }
                    
                    total_unrealized += pnl
            
            return {
                'by_position': unrealized_pnl,
                'total_unrealized': total_unrealized,
                'total_unrealized_percentage': (total_unrealized / self.initial_balance) * 100
            }
            
        except Exception as e:
            self.logger.error(f"Unrealized P&L calculation failed: {e}")
            return {'by_position': {}, 'total_unrealized': 0.0, 'total_unrealized_percentage': 0.0}
    
    async def get_realized_pnl(self) -> Dict:
        """Calculate realized P&L from trade history"""
        try:
            realized_pnl = 0.0
            winning_trades = 0
            total_trades = 0
            
            for trade in self.trade_history:
                if trade.get('action') == TradingAction.SELL:
                    pnl = trade.get('pnl', 0)
                    realized_pnl += pnl
                    total_trades += 1
                    
                    if pnl > 0:
                        winning_trades += 1
            
            win_rate = (winning_trades / total_trades) * 100 if total_trades > 0 else 0
            
            return {
                'total_realized_pnl': realized_pnl,
                'total_trades': total_trades,
                'winning_trades': winning_trades,
                'win_rate': win_rate,
                'avg_trade_pnl': realized_pnl / total_trades if total_trades > 0 else 0
            }
            
        except Exception as e:
            self.logger.error(f"Realized P&L calculation failed: {e}")
            return {
                'total_realized_pnl': 0.0,
                'total_trades': 0,
                'winning_trades': 0,
                'win_rate': 0,
                'avg_trade_pnl': 0
            }
    
    async def get_portfolio_allocation(self, current_prices: Dict) -> Dict:
        """Get current portfolio allocation"""
        try:
            total_value = await self.get_current_value(current_prices)
            
            if total_value <= 0:
                return {}
            
            allocation = {}
            
            # Cash allocation
            cash_percentage = (self.cash_balance / total_value) * 100
            allocation['CASH'] = {
                'value': self.cash_balance,
                'percentage': cash_percentage,
                'type': 'cash'
            }
            
            # Position allocations
            for symbol, position in self.positions.items():
                if symbol in current_prices:
                    position_value = position['quantity'] * current_prices[symbol]
                    position_percentage = (position_value / total_value) * 100
                    
                    allocation[symbol] = {
                        'value': position_value,
                        'percentage': position_percentage,
                        'quantity': position['quantity'],
                        'avg_cost': position['avg_cost'],
                        'type': 'crypto'
                    }
            
            return allocation
            
        except Exception as e:
            self.logger.error(f"Portfolio allocation calculation failed: {e}")
            return {}
    
    async def update_performance_metrics(self):
        """Update portfolio performance metrics"""
        try:
            # Simple performance tracking
            # In production, this would include more sophisticated metrics
            
            current_value = await self.get_current_value()
            total_return = current_value - self.initial_balance
            total_return_percentage = (total_return / self.initial_balance) * 100
            
            performance_snapshot = {
                'timestamp': datetime.now(),
                'portfolio_value': current_value,
                'cash_balance': self.cash_balance,
                'position_count': len(self.positions),
                'total_return': total_return,
                'total_return_percentage': total_return_percentage,
                'positions': self.positions.copy()
            }
            
            self.performance_history.append(performance_snapshot)
            
            # Keep only last 1000 records to prevent memory issues
            if len(self.performance_history) > 1000:
                self.performance_history = self.performance_history[-1000:]
                
        except Exception as e:
            self.logger.error(f"Performance metrics update failed: {e}")
    
    async def get_status(self) -> Dict:
        """Get current portfolio status"""
        try:
            current_value = await self.get_current_value()
            total_return = current_value - self.initial_balance
            
            return {
                'portfolio_value': current_value,
                'cash_balance': self.cash_balance,
                'initial_balance': self.initial_balance,
                'total_return': total_return,
                'total_return_percentage': (total_return / self.initial_balance) * 100,
                'open_positions': len(self.positions),
                'total_trades': len(self.trade_history),
                'last_update': self.last_update
            }
            
        except Exception as e:
            self.logger.error(f"Portfolio status retrieval failed: {e}")
            return {}
    
    async def close_all_positions(self, current_prices: Dict):
        """Close all open positions (emergency function)"""
        try:
            self.logger.warning("Closing all positions...")
            
            for symbol in list(self.positions.keys()):
                position = self.positions[symbol]
                
                if symbol in current_prices:
                    price = current_prices[symbol]
                else:
                    price = position['avg_cost']  # Use cost if no current price
                
                # Simulate sell trade
                trade_result = {
                    'symbol': symbol,
                    'action': TradingAction.SELL,
                    'quantity': position['quantity'],
                    'price': price,
                    'fees': position['quantity'] * price * 0.003,  # 0.3% fees
                    'id': f"close_all_{datetime.now().timestamp()}"
                }
                
                await self.execute_sell(symbol, position['quantity'], price, 
                                      trade_result['fees'], trade_result)
            
            self.logger.info("All positions closed")
            
        except Exception as e:
            self.logger.error(f"Error closing all positions: {e}")
    
    async def get_trade_history(self, limit: int = 100) -> List[Dict]:
        """Get recent trade history"""
        return self.trade_history[-limit:] if self.trade_history else []
    
    async def get_performance_history(self, limit: int = 100) -> List[Dict]:
        """Get recent performance history"""
        return self.performance_history[-limit:] if self.performance_history else []