# src/api/endpoints/portfolio.py
from typing import Dict, Any

class PortfolioEndpoints:
    """Portfolio management API endpoints"""
    
    @staticmethod
    async def get_portfolio_overview(bot) -> Dict[str, Any]:
        if not hasattr(bot, 'portfolio_manager'):
            return {"error": "Portfolio manager not available"}
        
        try:
            portfolio = await bot.portfolio_manager.get_portfolio_overview()
            return {
                "total_value": portfolio.total_value,
                "cash_balance": portfolio.cash_balance,
                "positions_count": len(portfolio.positions),
                "unrealized_pnl": portfolio.unrealized_pnl,
                "realized_pnl": portfolio.realized_pnl,
                "daily_change": portfolio.daily_change
            }
        except Exception as e:
            return {"error": str(e)}
    
    @staticmethod
    async def get_positions(bot) -> Dict[str, Any]:
        if not hasattr(bot, 'portfolio_manager'):
            return {"error": "Portfolio manager not available"}
        
        try:
            positions = await bot.portfolio_manager.get_current_positions()
            return {
                "positions": [
                    {
                        "symbol": pos.symbol,
                        "quantity": pos.quantity,
                        "avg_price": pos.avg_price,
                        "current_price": pos.current_price,
                        "unrealized_pnl": pos.unrealized_pnl
                    }
                    for pos in positions
                ]
            }
        except Exception as e:
            return {"error": str(e)}
    
    @staticmethod
    async def get_performance(bot) -> Dict[str, Any]:
        if not hasattr(bot, 'portfolio_manager'):
            return {"error": "Portfolio manager not available"}
        
        try:
            performance = await bot.portfolio_manager.get_performance_metrics()
            return {
                "total_return": performance.total_return,
                "sharpe_ratio": performance.sharpe_ratio,
                "max_drawdown": performance.max_drawdown,
                "win_rate": performance.win_rate,
                "total_trades": performance.total_trades
            }
        except Exception as e:
            return {"error": str(e)}