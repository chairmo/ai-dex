"""
Position Tracker for individual position management
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta

from src.core.constants import TradingAction
from src.utils.logger import setup_logger

class PositionTracker:
    """
    Tracks individual positions with detailed metrics
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.positions = {}
        
    async def create_position(self, symbol: str, quantity: float, entry_price: float,
                            fees: float, metadata: Dict = None) -> str:
        """
        Create a new position
        
        Args:
            symbol: Asset symbol
            quantity: Position quantity
            entry_price: Entry price
            fees: Transaction fees
            metadata: Additional position metadata
            
        Returns:
            Position ID
        """
        try:
            position_id = f"pos_{symbol}_{datetime.now().timestamp()}"
            
            position = {
                'id': position_id,
                'symbol': symbol,
                'quantity': quantity,
                'entry_price': entry_price,
                'current_price': entry_price,
                'avg_cost': entry_price,
                'total_cost_basis': quantity * entry_price + fees,
                'fees_paid': fees,
                'entry_time': datetime.now(),
                'last_updated': datetime.now(),
                'status': 'OPEN',
                'metadata': metadata or {},
                'history': [{
                    'timestamp': datetime.now(),
                    'action': 'OPEN',
                    'quantity': quantity,
                    'price': entry_price,
                    'fees': fees
                }]
            }
            
            self.positions[position_id] = position
            self.logger.info(f"Created position {position_id} for {symbol}")
            
            return position_id
            
        except Exception as e:
            self.logger.error(f"Position creation failed: {e}")
            raise
    
    async def update_position_price(self, position_id: str, current_price: float):
        """Update position with current market price"""
        try:
            if position_id not in self.positions:
                self.logger.error(f"Position {position_id} not found")
                return
            
            position = self.positions[position_id]
            position['current_price'] = current_price
            position['last_updated'] = datetime.now()
            
            # Calculate current metrics
            await self.calculate_position_metrics(position)
            
        except Exception as e:
            self.logger.error(f"Position price update failed: {e}")
    
    async def add_to_position(self, position_id: str, additional_quantity: float,
                            price: float, fees: float):
        """Add to existing position"""
        try:
            if position_id not in self.positions:
                self.logger.error(f"Position {position_id} not found")
                return
            
            position = self.positions[position_id]
            
            # Calculate new average cost
            total_quantity = position['quantity'] + additional_quantity
            total_cost = position['total_cost_basis'] + (additional_quantity * price) + fees
            
            position.update({
                'quantity': total_quantity,
                'avg_cost': total_cost / total_quantity,
                'total_cost_basis': total_cost,
                'fees_paid': position['fees_paid'] + fees,
                'last_updated': datetime.now()
            })
            
            # Add to history
            position['history'].append({
                'timestamp': datetime.now(),
                'action': 'ADD',
                'quantity': additional_quantity,
                'price': price,
                'fees': fees
            })
            
            await self.calculate_position_metrics(position)
            
            self.logger.info(f"Added {additional_quantity} to position {position_id}")
            
        except Exception as e:
            self.logger.error(f"Position addition failed: {e}")
    
    async def reduce_position(self, position_id: str, reduce_quantity: float,
                            price: float, fees: float) -> Dict:
        """Reduce position size"""
        try:
            if position_id not in self.positions:
                self.logger.error(f"Position {position_id} not found")
                return {}
            
            position = self.positions[position_id]
            
            if reduce_quantity > position['quantity']:
                self.logger.error(f"Reduction quantity {reduce_quantity} exceeds position quantity {position['quantity']}")
                return {}
            
            # Calculate P&L for the reduction
            cost_basis_portion = (reduce_quantity / position['quantity']) * position['total_cost_basis']
            proceeds = (reduce_quantity * price) - fees
            pnl = proceeds - cost_basis_portion
            pnl_percentage = (pnl / cost_basis_portion) * 100 if cost_basis_portion > 0 else 0
            
            # Update position
            if reduce_quantity == position['quantity']:
                # Close position
                position.update({
                    'quantity': 0,
                    'status': 'CLOSED',
                    'exit_price': price,
                    'exit_time': datetime.now(),
                    'realized_pnl': pnl,
                    'realized_pnl_percentage': pnl_percentage
                })
            else:
                # Partial reduction
                position.update({
                    'quantity': position['quantity'] - reduce_quantity,
                    'total_cost_basis': position['total_cost_basis'] - cost_basis_portion,
                    'avg_cost': (position['total_cost_basis'] - cost_basis_portion) / (position['quantity'] - reduce_quantity),
                    'last_updated': datetime.now()
                })
            
            # Add to history
            position['history'].append({
                'timestamp': datetime.now(),
                'action': 'REDUCE',
                'quantity': reduce_quantity,
                'price': price,
                'fees': fees,
                'pnl': pnl,
                'pnl_percentage': pnl_percentage
            })
            
            await self.calculate_position_metrics(position)
            
            self.logger.info(
                f"Reduced position {position_id} by {reduce_quantity}, "
                f"PnL: ${pnl:.2f} ({pnl_percentage:.2f}%)"
            )
            
            return {
                'pnl': pnl,
                'pnl_percentage': pnl_percentage,
                'proceeds': proceeds,
                'remaining_quantity': position['quantity']
            }
            
        except Exception as e:
            self.logger.error(f"Position reduction failed: {e}")
            return {}
    
    async def calculate_position_metrics(self, position: Dict):
        """Calculate comprehensive position metrics"""
        try:
            quantity = position['quantity']
            avg_cost = position['avg_cost']
            current_price = position.get('current_price', avg_cost)
            
            # Basic metrics
            position['current_value'] = quantity * current_price
            position['cost_basis'] = quantity * avg_cost
            
            # Unrealized P&L
            position['unrealized_pnl'] = position['current_value'] - position['cost_basis']
            position['unrealized_pnl_percentage'] = (position['unrealized_pnl'] / position['cost_basis']) * 100 if position['cost_basis'] > 0 else 0
            
            # Holding period
            holding_period = datetime.now() - position['entry_time']
            position['holding_period_days'] = holding_period.days
            
            # Risk metrics
            position['risk_exposure'] = position['current_value']  # Simplified
            position['drawdown'] = await self.calculate_position_drawdown(position)
            
            # Performance metrics
            if position['status'] == 'CLOSED':
                total_pnl = position.get('realized_pnl', 0) + position.get('unrealized_pnl', 0)
                position['total_return_percentage'] = (total_pnl / position['cost_basis']) * 100 if position['cost_basis'] > 0 else 0
            
        except Exception as e:
            self.logger.warning(f"Position metrics calculation failed: {e}")
    
    async def calculate_position_drawdown(self, position: Dict) -> float:
        """Calculate position drawdown from peak"""
        try:
            # Simplified drawdown calculation
            # In production, this would use historical price data
            current_value = position['current_value']
            cost_basis = position['cost_basis']
            
            if current_value >= cost_basis:
                return 0.0  # No drawdown if at or above cost
            
            drawdown = (cost_basis - current_value) / cost_basis
            return max(0.0, drawdown)
            
        except Exception as e:
            self.logger.warning(f"Drawdown calculation failed: {e}")
            return 0.0
    
    async def get_position(self, position_id: str) -> Optional[Dict]:
        """Get position by ID"""
        return self.positions.get(position_id)
    
    async def get_all_positions(self, status: str = None) -> List[Dict]:
        """Get all positions, optionally filtered by status"""
        if status:
            return [pos for pos in self.positions.values() if pos.get('status') == status]
        else:
            return list(self.positions.values())
    
    async def get_open_positions(self) -> List[Dict]:
        """Get all open positions"""
        return await self.get_all_positions('OPEN')
    
    async def get_position_performance(self, position_id: str) -> Dict:
        """Get detailed performance metrics for a position"""
        try:
            position = await self.get_position(position_id)
            if not position:
                return {}
            
            performance = {
                'position_id': position_id,
                'symbol': position['symbol'],
                'current_metrics': {
                    'value': position.get('current_value', 0),
                    'unrealized_pnl': position.get('unrealized_pnl', 0),
                    'unrealized_pnl_percentage': position.get('unrealized_pnl_percentage', 0),
                    'drawdown': position.get('drawdown', 0)
                },
                'holding_period': position.get('holding_period_days', 0),
                'status': position.get('status', 'UNKNOWN'),
                'history_summary': await self.summarize_position_history(position)
            }
            
            return performance
            
        except Exception as e:
            self.logger.error(f"Position performance calculation failed: {e}")
            return {}
    
    async def summarize_position_history(self, position: Dict) -> Dict:
        """Summarize position trading history"""
        try:
            history = position.get('history', [])
            
            if not history:
                return {}
            
            # Calculate totals
            total_quantity = sum(entry.get('quantity', 0) for entry in history if entry.get('action') in ['OPEN', 'ADD'])
            total_fees = sum(entry.get('fees', 0) for entry in history)
            total_trades = len(history)
            
            # Calculate realized P&L from reductions
            realized_pnl = sum(entry.get('pnl', 0) for entry in history if entry.get('action') == 'REDUCE')
            
            return {
                'total_trades': total_trades,
                'total_quantity_traded': total_quantity,
                'total_fees': total_fees,
                'realized_pnl': realized_pnl,
                'first_trade': history[0]['timestamp'],
                'last_trade': history[-1]['timestamp']
            }
            
        except Exception as e:
            self.logger.warning(f"Position history summary failed: {e}")
            return {}
    
    async def close_position(self, position_id: str, exit_price: float, fees: float) -> Dict:
        """Close a position completely"""
        try:
            position = await self.get_position(position_id)
            if not position:
                return {}
            
            if position['status'] == 'CLOSED':
                self.logger.warning(f"Position {position_id} is already closed")
                return {}
            
            # Use reduce_position to close the entire position
            result = await self.reduce_position(position_id, position['quantity'], exit_price, fees)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Position close failed: {e}")
            return {}