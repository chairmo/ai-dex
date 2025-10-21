# src/strategies/arbitrage_strategy.py
import asyncio
import numpy as np
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass
from decimal import Decimal
import time

from .base_strategy import BaseStrategy, TradingSignal, SignalDirection
from src.core.config import Config
from src.utils.logger import Logging
from src.utils.time_utils import TimeUtils
from src.dex.smart_router import SmartRouter
from src.risk.risk_manager import RiskManager

logger = Logging.get_logger(__name__)

@dataclass
class ArbitrageOpportunity:
    """Represents an arbitrage opportunity"""
    symbol: str
    entry_exchange: str
    exit_exchange: str
    entry_price: float
    exit_price: float
    spread: float
    spread_percentage: float
    estimated_profit: float
    estimated_profit_percentage: float
    volume: float
    confidence: float
    timestamp: float
    trade_size: float
    execution_time_estimate: float
    risk_score: float

@dataclass
class TriangularArbitrageOpportunity:
    """Represents a triangular arbitrage opportunity"""
    base_asset: str
    intermediate_asset: str
    final_asset: str
    path: List[Tuple[str, str]]  # List of (from_asset, to_asset) pairs
    initial_amount: float
    final_amount: float
    profit: float
    profit_percentage: float
    exchanges: List[str]
    execution_steps: int
    estimated_duration: float
    risk_score: float

class ArbitrageStrategy(BaseStrategy):
    """
    Advanced arbitrage strategy for identifying and exploiting price discrepancies
    across multiple DEXs and trading pairs
    """
    
    def __init__(self, config: Config):
        super().__init__(config, "arbitrage")
        self.smart_router = SmartRouter(config)
        self.risk_manager = RiskManager(config)
        
        # Strategy parameters
        self.min_profit_threshold = self.config.get("strategies.arbitrage.min_profit_threshold", 0.005)  # 0.5%
        self.max_position_size = self.config.get("strategies.arbitrage.max_position_size", 0.1)  # 10% of portfolio
        self.max_slippage = self.config.get("strategies.arbitrage.max_slippage", 0.005)  # 0.5%
        self.min_volume = self.config.get("strategies.arbitrage.min_volume", 10000)  # $10k minimum volume
        self.max_execution_time = self.config.get("strategies.arbitrage.max_execution_time", 30)  # 30 seconds
        
        # Monitoring
        self.opportunities: Dict[str, ArbitrageOpportunity] = {}
        self.triangular_opportunities: Dict[str, TriangularArbitrageOpportunity] = {}
        self.recent_trades: List[Dict] = []
        self.arbitrage_pairs = self._initialize_arbitrage_pairs()
        
        # Performance tracking
        self.total_arbitrage_trades = 0
        self.successful_arbitrages = 0
        self.total_profit = 0.0
        self.avg_execution_time = 0.0
        
    def _initialize_arbitrage_pairs(self) -> Set[str]:
        """Initialize the pairs to monitor for arbitrage"""
        pairs = set()
        configured_pairs = self.config.get("strategies.arbitrage.monitored_pairs", [])
        
        # Major crypto pairs
        default_pairs = [
            "ETH/USDT", "BTC/USDT", "BNB/USDT", "SOL/USDT", "AVAX/USDT",
            "MATIC/USDT", "DOT/USDT", "LINK/USDT", "UNI/USDT", "AAVE/USDT"
        ]
        
        for pair in configured_pairs + default_pairs:
            pairs.add(pair)
            
        logger.info(f"Initialized arbitrage monitoring for {len(pairs)} pairs")
        return pairs
    
    async def analyze(self, symbol: str, data: Dict) -> TradingSignal:
        """
        Analyze arbitrage opportunities for a given symbol
        This runs continuously in the background
        """
        try:
            # Get current prices from multiple DEXs
            dex_prices = await self._get_dex_prices(symbol)
            if not dex_prices or len(dex_prices) < 2:
                return TradingSignal(symbol=symbol, direction=SignalDirection.HOLD, confidence=0.0)
            
            # Find arbitrage opportunities
            opportunities = await self._find_arbitrage_opportunities(symbol, dex_prices)
            
            if opportunities:
                best_opportunity = max(opportunities, key=lambda x: x.estimated_profit_percentage)
                
                if best_opportunity.estimated_profit_percentage >= self.min_profit_threshold:
                    # Store the opportunity for execution
                    opportunity_id = f"{symbol}_{int(time.time())}"
                    self.opportunities[opportunity_id] = best_opportunity
                    
                    return TradingSignal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,  # Arbitrage is both buy and sell
                        confidence=best_opportunity.confidence,
                        strategy=self.name,
                        price_target=best_opportunity.exit_price,
                        stop_loss=best_opportunity.entry_price * 0.99,  # Tight stop for arbitrage
                        metadata={
                            'opportunity_id': opportunity_id,
                            'entry_exchange': best_opportunity.entry_exchange,
                            'exit_exchange': best_opportunity.exit_exchange,
                            'estimated_profit': best_opportunity.estimated_profit,
                            'estimated_profit_percentage': best_opportunity.estimated_profit_percentage,
                            'spread': best_opportunity.spread,
                            'type': 'cross_exchange'
                        }
                    )
            
            # Also check for triangular arbitrage
            triangular_opportunities = await self._find_triangular_arbitrage(symbol)
            if triangular_opportunities:
                best_triangular = max(triangular_opportunities, key=lambda x: x.profit_percentage)
                
                if best_triangular.profit_percentage >= self.min_profit_threshold:
                    opportunity_id = f"triangular_{symbol}_{int(time.time())}"
                    self.triangular_opportunities[opportunity_id] = best_triangular
                    
                    return TradingSignal(
                        symbol=symbol,
                        direction=SignalDirection.BUY,
                        confidence=min(0.9, best_triangular.profit_percentage * 10),
                        strategy=self.name,
                        price_target=best_triangular.final_amount / best_triangular.initial_amount,
                        stop_loss=1.0,  # Break-even stop
                        metadata={
                            'opportunity_id': opportunity_id,
                            'path': best_triangular.path,
                            'profit': best_triangular.profit,
                            'profit_percentage': best_triangular.profit_percentage,
                            'type': 'triangular'
                        }
                    )
            
            return TradingSignal(symbol=symbol, direction=SignalDirection.HOLD, confidence=0.0)
            
        except Exception as e:
            logger.error(f"Error in arbitrage analysis for {symbol}: {e}")
            return TradingSignal(symbol=symbol, direction=SignalDirection.HOLD, confidence=0.0)
    
    async def _get_dex_prices(self, symbol: str) -> Dict[str, Dict]:
        """Get current prices from multiple DEXs for a symbol"""
        dex_prices = {}
        
        try:
            # Get prices from different DEXs via smart router
            available_dexs = await self.smart_router.get_available_dexs()
            
            for dex_name in available_dexs:
                try:
                    price_data = await self.smart_router.get_best_price(dex_name, symbol, 1.0)  # Get price for 1 unit
                    if price_data and 'price' in price_data:
                        dex_prices[dex_name] = {
                            'bid': price_data.get('price') * 0.995,  # Adjust for spread
                            'ask': price_data.get('price') * 1.005,
                            'volume': price_data.get('volume', 0),
                            'liquidity': price_data.get('liquidity', 0),
                            'last_updated': time.time()
                        }
                except Exception as e:
                    logger.debug(f"Failed to get price from {dex_name} for {symbol}: {e}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error getting DEX prices for {symbol}: {e}")
            
        return dex_prices
    
    async def _find_arbitrage_opportunities(self, symbol: str, dex_prices: Dict[str, Dict]) -> List[ArbitrageOpportunity]:
        """Find cross-exchange arbitrage opportunities"""
        opportunities = []
        
        try:
            dex_names = list(dex_prices.keys())
            
            for i, dex1 in enumerate(dex_names):
                for j, dex2 in enumerate(dex_names):
                    if i == j:
                        continue
                    
                    # Check if we can buy low on dex1 and sell high on dex2
                    dex1_ask = dex_prices[dex1]['ask']
                    dex2_bid = dex_prices[dex2]['bid']
                    
                    if dex1_ask < dex2_bid:
                        spread = dex2_bid - dex1_ask
                        spread_percentage = spread / dex1_ask
                        
                        # Calculate estimated profit after fees and slippage
                        estimated_profit = await self._calculate_net_profit(
                            symbol, dex1, dex2, dex1_ask, dex2_bid
                        )
                        
                        estimated_profit_percentage = estimated_profit / dex1_ask
                        
                        # Check volume and liquidity requirements
                        min_volume = min(dex_prices[dex1]['volume'], dex_prices[dex2]['volume'])
                        min_liquidity = min(dex_prices[dex1]['liquidity'], dex_prices[dex2]['liquidity'])
                        
                        if (estimated_profit_percentage >= self.min_profit_threshold and 
                            min_volume >= self.min_volume and min_liquidity > 0):
                            
                            # Calculate optimal trade size
                            trade_size = await self._calculate_optimal_trade_size(
                                symbol, dex1, dex2, estimated_profit_percentage
                            )
                            
                            # Estimate execution time
                            execution_time = await self._estimate_execution_time(dex1, dex2)
                            
                            # Calculate risk score
                            risk_score = await self._calculate_arbitrage_risk(
                                dex1, dex2, symbol, execution_time
                            )
                            
                            opportunity = ArbitrageOpportunity(
                                symbol=symbol,
                                entry_exchange=dex1,
                                exit_exchange=dex2,
                                entry_price=dex1_ask,
                                exit_price=dex2_bid,
                                spread=spread,
                                spread_percentage=spread_percentage,
                                estimated_profit=estimated_profit * trade_size,
                                estimated_profit_percentage=estimated_profit_percentage,
                                volume=min_volume,
                                confidence=min(0.95, estimated_profit_percentage * 20),
                                timestamp=time.time(),
                                trade_size=trade_size,
                                execution_time_estimate=execution_time,
                                risk_score=risk_score
                            )
                            
                            opportunities.append(opportunity)
                            
                            logger.info(
                                f"Arbitrage opportunity found: {symbol} | "
                                f"Buy {dex1} @ ${dex1_ask:.4f} | "
                                f"Sell {dex2} @ ${dex2_bid:.4f} | "
                                f"Profit: {estimated_profit_percentage:.2%}"
                            )
        
        except Exception as e:
            logger.error(f"Error finding arbitrage opportunities for {symbol}: {e}")
            
        return opportunities
    
    async def _find_triangular_arbitrage(self, base_symbol: str) -> List[TriangularArbitrageOpportunity]:
        """Find triangular arbitrage opportunities"""
        opportunities = []
        
        try:
            # For triangular arbitrage, we need to define possible triangles
            triangles = self._get_triangular_paths(base_symbol)
            
            for triangle in triangles:
                try:
                    path_profit = await self._calculate_triangular_path_profit(triangle)
                    
                    if path_profit and path_profit['profit_percentage'] >= self.min_profit_threshold:
                        opportunity = TriangularArbitrageOpportunity(
                            base_asset=triangle['base'],
                            intermediate_asset=triangle['intermediate'],
                            final_asset=triangle['final'],
                            path=path_profit['path'],
                            initial_amount=1.0,  # Start with 1 unit
                            final_amount=path_profit['final_amount'],
                            profit=path_profit['profit'],
                            profit_percentage=path_profit['profit_percentage'],
                            exchanges=path_profit['exchanges'],
                            execution_steps=len(path_profit['path']),
                            estimated_duration=path_profit['estimated_duration'],
                            risk_score=path_profit['risk_score']
                        )
                        
                        opportunities.append(opportunity)
                        
                        logger.info(
                            f"Triangular arbitrage found: {triangle['base']} -> "
                            f"{triangle['intermediate']} -> {triangle['final']} -> {triangle['base']} | "
                            f"Profit: {path_profit['profit_percentage']:.2%}"
                        )
                        
                except Exception as e:
                    logger.debug(f"Error calculating triangular path {triangle}: {e}")
                    continue
                    
        except Exception as e:
            logger.error(f"Error finding triangular arbitrage: {e}")
            
        return opportunities
    
    def _get_triangular_paths(self, base_symbol: str) -> List[Dict]:
        """Define possible triangular arbitrage paths"""
        base_asset = base_symbol.split('/')[0] if '/' in base_symbol else base_symbol
        
        # Common triangular paths in crypto
        paths = []
        
        # USDT based triangles
        if base_asset == 'USDT':
            paths.extend([
                {'base': 'USDT', 'intermediate': 'ETH', 'final': 'BTC', 'back': 'USDT'},
                {'base': 'USDT', 'intermediate': 'BTC', 'final': 'ETH', 'back': 'USDT'},
                {'base': 'USDT', 'intermediate': 'BNB', 'final': 'BTC', 'back': 'USDT'},
                {'base': 'USDT', 'intermediate': 'SOL', 'final': 'ETH', 'back': 'USDT'},
            ])
        # ETH based triangles
        elif base_asset == 'ETH':
            paths.extend([
                {'base': 'ETH', 'intermediate': 'USDT', 'final': 'BTC', 'back': 'ETH'},
                {'base': 'ETH', 'intermediate': 'BTC', 'final': 'USDT', 'back': 'ETH'},
                {'base': 'ETH', 'intermediate': 'LINK', 'final': 'USDT', 'back': 'ETH'},
            ])
        # BTC based triangles  
        elif base_asset == 'BTC':
            paths.extend([
                {'base': 'BTC', 'intermediate': 'USDT', 'final': 'ETH', 'back': 'BTC'},
                {'base': 'BTC', 'intermediate': 'ETH', 'final': 'USDT', 'back': 'BTC'},
                {'base': 'BTC', 'intermediate': 'DOT', 'final': 'USDT', 'back': 'BTC'},
            ])
        
        return paths
    
    async def _calculate_triangular_path_profit(self, triangle: Dict) -> Optional[Dict]:
        """Calculate profit for a triangular arbitrage path"""
        try:
            initial_amount = 1.0
            current_amount = initial_amount
            execution_path = []
            exchanges_used = []
            total_duration = 0.0
            
            # Step 1: Base -> Intermediate
            pair1 = f"{triangle['base']}/{triangle['intermediate']}"
            price1 = await self._get_best_ask_price(pair1)
            if not price1:
                return None
                
            current_amount = current_amount / price1
            execution_path.append((triangle['base'], triangle['intermediate']))
            exchanges_used.append('auto')
            total_duration += 2.0  # Estimate 2 seconds per trade
            
            # Step 2: Intermediate -> Final
            pair2 = f"{triangle['intermediate']}/{triangle['final']}"
            price2 = await self._get_best_ask_price(pair2)
            if not price2:
                return None
                
            current_amount = current_amount / price2
            execution_path.append((triangle['intermediate'], triangle['final']))
            exchanges_used.append('auto')
            total_duration += 2.0
            
            # Step 3: Final -> Base (back to original)
            pair3 = f"{triangle['final']}/{triangle['base']}"
            price3 = await self._get_best_bid_price(pair3)
            if not price3:
                return None
                
            current_amount = current_amount * price3
            execution_path.append((triangle['final'], triangle['base']))
            exchanges_used.append('auto')
            total_duration += 2.0
            
            # Calculate profit after fees (estimate 0.3% per trade)
            fee_per_trade = 0.003
            total_fees = (1 - (1 - fee_per_trade) ** 3)
            net_amount = current_amount * (1 - total_fees)
            
            profit = net_amount - initial_amount
            profit_percentage = profit / initial_amount
            
            # Calculate risk score
            risk_score = await self._calculate_triangular_risk(execution_path, total_duration)
            
            return {
                'final_amount': net_amount,
                'profit': profit,
                'profit_percentage': profit_percentage,
                'path': execution_path,
                'exchanges': exchanges_used,
                'estimated_duration': total_duration,
                'risk_score': risk_score
            }
            
        except Exception as e:
            logger.error(f"Error calculating triangular path profit: {e}")
            return None
    
    async def _get_best_ask_price(self, pair: str) -> Optional[float]:
        """Get best ask price for a pair"""
        try:
            prices = await self._get_dex_prices(pair)
            if prices:
                return min([dex_data['ask'] for dex_data in prices.values()])
        except Exception as e:
            logger.debug(f"Error getting best ask for {pair}: {e}")
        return None
    
    async def _get_best_bid_price(self, pair: str) -> Optional[float]:
        """Get best bid price for a pair"""
        try:
            prices = await self._get_dex_prices(pair)
            if prices:
                return max([dex_data['bid'] for dex_data in prices.values()])
        except Exception as e:
            logger.debug(f"Error getting best bid for {pair}: {e}")
        return None
    
    async def _calculate_net_profit(self, symbol: str, entry_dex: str, exit_dex: str, 
                                  entry_price: float, exit_price: float) -> float:
        """Calculate net profit after fees and slippage"""
        try:
            # Get fee estimates
            entry_fee = await self.smart_router.estimate_fee(entry_dex, symbol, 'buy')
            exit_fee = await self.smart_router.estimate_fee(exit_dex, symbol, 'sell')
            
            # Calculate gross profit
            gross_profit = exit_price - entry_price
            
            # Subtract fees and slippage
            net_profit = gross_profit * (1 - entry_fee - exit_fee - self.max_slippage)
            
            return max(0, net_profit)
            
        except Exception as e:
            logger.error(f"Error calculating net profit: {e}")
            return 0.0
    
    async def _calculate_optimal_trade_size(self, symbol: str, entry_dex: str, 
                                          exit_dex: str, profit_percentage: float) -> float:
        """Calculate optimal trade size considering risk and liquidity"""
        try:
            # Get portfolio value
            portfolio_value = await self.risk_manager.get_portfolio_value()
            max_trade_value = portfolio_value * self.max_position_size
            
            # Get available liquidity
            entry_liquidity = await self.smart_router.get_available_liquidity(entry_dex, symbol)
            exit_liquidity = await self.smart_router.get_available_liquidity(exit_dex, symbol)
            
            # Use minimum of all constraints
            optimal_size = min(
                max_trade_value,
                entry_liquidity * 0.1,  # Don't use more than 10% of available liquidity
                exit_liquidity * 0.1,
                self.min_volume * 2  # Cap at 2x minimum volume
            )
            
            return optimal_size
            
        except Exception as e:
            logger.error(f"Error calculating optimal trade size: {e}")
            return self.min_volume
    
    async def _estimate_execution_time(self, entry_dex: str, exit_dex: str) -> float:
        """Estimate total execution time for arbitrage trade"""
        base_time = 5.0  # Base time in seconds
        
        # Add time based on DEX characteristics
        dex_times = {
            'uniswap_v2': 3.0,
            'uniswap_v3': 2.5,
            'sushiswap': 3.5,
            'pancakeswap': 2.0,
            'curve': 4.0
        }
        
        entry_time = dex_times.get(entry_dex, 4.0)
        exit_time = dex_times.get(exit_dex, 4.0)
        
        return base_time + entry_time + exit_time
    
    async def _calculate_arbitrage_risk(self, entry_dex: str, exit_dex: str, 
                                      symbol: str, execution_time: float) -> float:
        """Calculate risk score for arbitrage opportunity (0-1, lower is better)"""
        risk_score = 0.0
        
        try:
            # Execution time risk (longer execution = higher risk)
            time_risk = min(1.0, execution_time / self.max_execution_time)
            risk_score += time_risk * 0.3
            
            # DEX reliability risk
            dex_reliability = {
                'uniswap_v2': 0.1,
                'uniswap_v3': 0.1,
                'sushiswap': 0.2,
                'pancakeswap': 0.15,
                'curve': 0.1
            }
            
            entry_risk = dex_reliability.get(entry_dex, 0.5)
            exit_risk = dex_reliability.get(exit_dex, 0.5)
            risk_score += (entry_risk + exit_risk) * 0.3
            
            # Volatility risk (estimate based on symbol)
            volatile_assets = ['SHIB', 'DOGE', 'MEME', 'PEPE']
            volatility_risk = 0.3 if any(asset in symbol for asset in volatile_assets) else 0.1
            risk_score += volatility_risk * 0.2
            
            # Liquidity risk (already considered in opportunity filtering)
            risk_score += 0.1
            
        except Exception as e:
            logger.error(f"Error calculating arbitrage risk: {e}")
            risk_score = 0.5  # Default medium risk
            
        return min(1.0, risk_score)
    
    async def _calculate_triangular_risk(self, path: List[Tuple[str, str]], duration: float) -> float:
        """Calculate risk score for triangular arbitrage"""
        risk_score = 0.0
        
        try:
            # Number of steps risk
            steps_risk = min(1.0, len(path) / 5.0)  # More steps = higher risk
            risk_score += steps_risk * 0.4
            
            # Duration risk
            duration_risk = min(1.0, duration / 10.0)  # Longer duration = higher risk
            risk_score += duration_risk * 0.4
            
            # Asset volatility risk
            volatile_assets = ['SHIB', 'DOGE', 'MEME', 'PEPE']
            path_assets = set()
            for step in path:
                path_assets.update(step)
                
            volatility_count = sum(1 for asset in path_assets if asset in volatile_assets)
            volatility_risk = min(1.0, volatility_count / len(path_assets))
            risk_score += volatility_risk * 0.2
            
        except Exception as e:
            logger.error(f"Error calculating triangular risk: {e}")
            risk_score = 0.5
            
        return min(1.0, risk_score)
    
    async def execute_arbitrage(self, opportunity_id: str) -> Dict:
        """Execute an arbitrage trade"""
        try:
            if opportunity_id.startswith('triangular_'):
                return await self._execute_triangular_arbitrage(opportunity_id)
            else:
                return await self._execute_cross_exchange_arbitrage(opportunity_id)
                
        except Exception as e:
            logger.error(f"Error executing arbitrage {opportunity_id}: {e}")
            return {'success': False, 'error': str(e), 'opportunity_id': opportunity_id}
    
    async def _execute_cross_exchange_arbitrage(self, opportunity_id: str) -> Dict:
        """Execute cross-exchange arbitrage trade"""
        opportunity = self.opportunities.get(opportunity_id)
        if not opportunity:
            return {'success': False, 'error': 'Opportunity not found', 'opportunity_id': opportunity_id}
        
        try:
            start_time = time.time()
            
            # Execute buy on entry exchange
            buy_result = await self.smart_router.execute_trade(
                opportunity.entry_exchange,
                opportunity.symbol,
                'buy',
                opportunity.trade_size,
                opportunity.entry_price * (1 + self.max_slippage)
            )
            
            if not buy_result.get('success'):
                return {
                    'success': False, 
                    'error': f"Buy failed: {buy_result.get('error')}",
                    'opportunity_id': opportunity_id
                }
            
            # Execute sell on exit exchange
            sell_result = await self.smart_router.execute_trade(
                opportunity.exit_exchange,
                opportunity.symbol,
                'sell',
                buy_result.get('executed_amount', opportunity.trade_size),
                opportunity.exit_price * (1 - self.max_slippage)
            )
            
            if not sell_result.get('success'):
                # We need to handle failed sell - this is risky!
                logger.error(f"Arbitrage sell failed! Position stuck with {opportunity.symbol}")
                return {
                    'success': False,
                    'error': f"Sell failed: {sell_result.get('error')}",
                    'opportunity_id': opportunity_id,
                    'emergency': True
                }
            
            execution_time = time.time() - start_time
            
            # Calculate actual profit
            actual_profit = sell_result.get('total_value', 0) - buy_result.get('total_cost', 0)
            actual_profit_percentage = actual_profit / buy_result.get('total_cost', 1)
            
            # Update performance metrics
            self.total_arbitrage_trades += 1
            if actual_profit > 0:
                self.successful_arbitrages += 1
            self.total_profit += actual_profit
            self.avg_execution_time = (
                (self.avg_execution_time * (self.total_arbitrage_trades - 1) + execution_time) 
                / self.total_arbitrage_trades
            )
            
            # Record trade
            trade_record = {
                'opportunity_id': opportunity_id,
                'symbol': opportunity.symbol,
                'entry_exchange': opportunity.entry_exchange,
                'exit_exchange': opportunity.exit_exchange,
                'trade_size': opportunity.trade_size,
                'estimated_profit': opportunity.estimated_profit,
                'actual_profit': actual_profit,
                'execution_time': execution_time,
                'timestamp': time.time(),
                'success': actual_profit > 0
            }
            self.recent_trades.append(trade_record)
            
            # Keep only recent trades
            if len(self.recent_trades) > 100:
                self.recent_trades = self.recent_trades[-100:]
            
            logger.info(
                f"Arbitrage executed: {opportunity.symbol} | "
                f"Profit: ${actual_profit:.2f} ({actual_profit_percentage:.2%}) | "
                f"Time: {execution_time:.2f}s"
            )
            
            return {
                'success': True,
                'opportunity_id': opportunity_id,
                'actual_profit': actual_profit,
                'actual_profit_percentage': actual_profit_percentage,
                'execution_time': execution_time,
                'trade_size': opportunity.trade_size,
                'buy_tx': buy_result.get('transaction_hash'),
                'sell_tx': sell_result.get('transaction_hash')
            }
            
        except Exception as e:
            logger.error(f"Error executing cross-exchange arbitrage: {e}")
            return {'success': False, 'error': str(e), 'opportunity_id': opportunity_id}
    
    async def _execute_triangular_arbitrage(self, opportunity_id: str) -> Dict:
        """Execute triangular arbitrage trade"""
        opportunity = self.triangular_opportunities.get(opportunity_id)
        if not opportunity:
            return {'success': False, 'error': 'Opportunity not found', 'opportunity_id': opportunity_id}
        
        try:
            start_time = time.time()
            executed_trades = []
            current_amount = opportunity.initial_amount
            
            # Execute each step in the triangular path
            for i, (from_asset, to_asset) in enumerate(opportunity.path):
                pair = f"{from_asset}/{to_asset}"
                
                # Get current best price for this step
                if i == len(opportunity.path) - 1:
                    # Last step - use bid price (selling)
                    price = await self._get_best_bid_price(pair)
                    side = 'sell'
                else:
                    # Intermediate steps - use ask price (buying)
                    price = await self._get_best_ask_price(pair)
                    side = 'buy'
                
                if not price:
                    return {
                        'success': False,
                        'error': f"Price not available for {pair}",
                        'opportunity_id': opportunity_id,
                        'step': i
                    }
                
                # Execute trade
                trade_result = await self.smart_router.execute_trade(
                    'auto',  # Let smart router choose best DEX
                    pair,
                    side,
                    current_amount,
                    price * (1 + self.max_slippage) if side == 'buy' else price * (1 - self.max_slippage)
                )
                
                if not trade_result.get('success'):
                    return {
                        'success': False,
                        'error': f"Trade failed at step {i}: {trade_result.get('error')}",
                        'opportunity_id': opportunity_id,
                        'step': i
                    }
                
                current_amount = trade_result.get('executed_amount', current_amount)
                executed_trades.append({
                    'step': i,
                    'pair': pair,
                    'side': side,
                    'amount': trade_result.get('executed_amount'),
                    'price': trade_result.get('executed_price'),
                    'tx': trade_result.get('transaction_hash')
                })
            
            execution_time = time.time() - start_time
            actual_profit = current_amount - opportunity.initial_amount
            actual_profit_percentage = actual_profit / opportunity.initial_amount
            
            # Update performance metrics
            self.total_arbitrage_trades += 1
            if actual_profit > 0:
                self.successful_arbitrages += 1
            self.total_profit += actual_profit
            self.avg_execution_time = (
                (self.avg_execution_time * (self.total_arbitrage_trades - 1) + execution_time) 
                / self.total_arbitrage_trades
            )
            
            # Record trade
            trade_record = {
                'opportunity_id': opportunity_id,
                'type': 'triangular',
                'path': opportunity.path,
                'initial_amount': opportunity.initial_amount,
                'final_amount': current_amount,
                'estimated_profit': opportunity.profit,
                'actual_profit': actual_profit,
                'execution_time': execution_time,
                'timestamp': time.time(),
                'success': actual_profit > 0,
                'steps': executed_trades
            }
            self.recent_trades.append(trade_record)
            
            logger.info(
                f"Triangular arbitrage executed: {opportunity.path} | "
                f"Profit: ${actual_profit:.2f} ({actual_profit_percentage:.2%}) | "
                f"Time: {execution_time:.2f}s"
            )
            
            return {
                'success': True,
                'opportunity_id': opportunity_id,
                'actual_profit': actual_profit,
                'actual_profit_percentage': actual_profit_percentage,
                'execution_time': execution_time,
                'initial_amount': opportunity.initial_amount,
                'final_amount': current_amount,
                'executed_trades': executed_trades
            }
            
        except Exception as e:
            logger.error(f"Error executing triangular arbitrage: {e}")
            return {'success': False, 'error': str(e), 'opportunity_id': opportunity_id}
    
    def get_performance_metrics(self) -> Dict:
        """Get arbitrage strategy performance metrics"""
        win_rate = (self.successful_arbitrages / self.total_arbitrage_trades 
                   if self.total_arbitrage_trades > 0 else 0)
        
        return {
            'total_trades': self.total_arbitrage_trades,
            'successful_trades': self.successful_arbitrages,
            'win_rate': win_rate,
            'total_profit': self.total_profit,
            'avg_profit_per_trade': (self.total_profit / self.total_arbitrage_trades 
                                   if self.total_arbitrage_trades > 0 else 0),
            'avg_execution_time': self.avg_execution_time,
            'active_opportunities': len(self.opportunities) + len(self.triangular_opportunities),
            'recent_trades': self.recent_trades[-10:]  # Last 10 trades
        }
    
    async def monitor_and_execute(self):
        """Continuous monitoring and execution of arbitrage opportunities"""
        while True:
            try:
                # Check all monitored pairs for opportunities
                for symbol in self.arbitrage_pairs:
                    signal = await self.analyze(symbol, {})
                    
                    if signal.confidence > 0.7:  # High confidence opportunity
                        opportunity_id = signal.metadata.get('opportunity_id')
                        if opportunity_id:
                            # Execute immediately for high-confidence opportunities
                            await self.execute_arbitrage(opportunity_id)
                
                # Wait before next scan
                await asyncio.sleep(1)  # Scan every second for high-frequency arbitrage
                
            except Exception as e:
                logger.error(f"Error in arbitrage monitoring: {e}")
                await asyncio.sleep(5)  # Wait longer on error