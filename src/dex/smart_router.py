"""
Smart Order Router for optimal DEX execution
"""

import asyncio
from typing import Dict, List, Optional
from web3 import Web3

from src.core.config import config
from src.core.constants import DEXProtocol, TradingAction
from src.utils.logger import setup_logger
from .base_trader import BaseDEXTrader
from .uniswap_trader import UniswapV2Trader, UniswapV3Trader
from .mev_protector import MEVProtector

class SmartOrderRouter:
    """
    Smart router that finds optimal execution across multiple DEXs
    """
    
    def __init__(self, rpc_url: str):
        self.web3 = Web3(Web3.HTTPProvider(rpc_url))
        self.logger = setup_logger(__name__)
        self.mev_protector = MEVProtector(self.web3)
        
        # Initialize DEX traders
        self.dex_traders = {}
        self.initialize_dex_traders()
        
        self.private_key = config.get_private_key()
        self.wallet_address = self.web3.eth.account.from_key(self.private_key).address
        
        self.logger.info("Smart Order Router initialized")
    
    def initialize_dex_traders(self):
        """Initialize all available DEX traders"""
        try:
            # Uniswap V2
            self.dex_traders[DEXProtocol.UNISWAP_V2] = UniswapV2Trader(
                self.web3, DEXProtocol.UNISWAP_V2
            )
            
            # Uniswap V3 (if available)
            # self.dex_traders[DEXProtocol.UNISWAP_V3] = UniswapV3Trader(
            #     self.web3, DEXProtocol.UNISWAP_V3
            # )
            
            # Initialize all traders
            for trader in self.dex_traders.values():
                asyncio.create_task(trader.initialize())
                
        except Exception as e:
            self.logger.error(f"Error initializing DEX traders: {e}")
    
    async def find_optimal_route(self, token_in: str, token_out: str, amount: int) -> Dict:
        """
        Find optimal route across all available DEXs
        
        Args:
            token_in: Input token address
            token_out: Output token address  
            amount: Amount of token_in to swap
            
        Returns:
            Optimal route information
        """
        self.logger.info(f"Finding optimal route: {amount} {token_in} -> {token_out}")
        
        prices = {}
        errors = []
        
        # Get prices from all DEXs in parallel
        tasks = []
        for protocol, trader in self.dex_traders.items():
            task = asyncio.create_task(
                self.get_dex_price(trader, protocol, token_in, token_out, amount)
            )
            tasks.append((protocol, task))
        
        # Wait for all price queries
        for protocol, task in tasks:
            try:
                price_info = await task
                if price_info and price_info.get('success', False):
                    prices[protocol] = price_info
                else:
                    errors.append(f"{protocol.value}: {price_info.get('error', 'Unknown error')}")
            except Exception as e:
                errors.append(f"{protocol.value}: {str(e)}")
        
        if not prices:
            self.logger.error(f"No prices available from any DEX. Errors: {errors}")
            return {
                'success': False,
                'error': f'All DEXs failed: {errors}',
                'best_dex': None,
                'amount_out': 0
            }
        
        # Find best price
        best_dex = max(prices.items(), key=lambda x: x[1]['amount_out'])
        
        result = {
            'success': True,
            'best_dex': best_dex[0].value,
            'amount_out': best_dex[1]['amount_out'],
            'price_impact': best_dex[1].get('price_impact', 0),
            'all_prices': {
                protocol.value: info for protocol, info in prices.items()
            },
            'errors': errors
        }
        
        self.logger.info(
            f"Optimal route found: {best_dex[0].value} with output {best_dex[1]['amount_out']}"
        )
        
        return result
    
    async def get_dex_price(self, trader: BaseDEXTrader, protocol: DEXProtocol, 
                          token_in: str, token_out: str, amount: int) -> Dict:
        """Get price from specific DEX"""
        try:
            price_info = await trader.get_price(token_in, token_out, amount)
            price_info['protocol'] = protocol.value
            price_info['success'] = True
            return price_info
        except Exception as e:
            self.logger.warning(f"Price query failed for {protocol.value}: {e}")
            return {
                'success': False,
                'protocol': protocol.value,
                'error': str(e)
            }
    
    async def execute_trade(self, signal: Dict, risk_assessment: Dict) -> Dict:
        """
        Execute trade using optimal route
        
        Args:
            signal: Trading signal from AI analysis
            risk_assessment: Risk management parameters
            
        Returns:
            Trade execution result
        """
        try:
            # Extract trade parameters
            token_in, token_out, amount = await self.prepare_trade_params(signal, risk_assessment)
            
            if not token_in or not token_out or amount <= 0:
                return {
                    'success': False,
                    'error': 'Invalid trade parameters'
                }
            
            # Find optimal route
            route_info = await self.find_optimal_route(token_in, token_out, amount)
            
            if not route_info['success']:
                return route_info
            
            # Check if we have sufficient balance
            balance = await self.dex_traders[DEXProtocol.UNISWAP_V2].get_token_balance(
                token_in, self.wallet_address
            )
            
            if balance < amount:
                return {
                    'success': False,
                    'error': f'Insufficient balance. Have: {balance}, Need: {amount}'
                }
            
            # Prepare trade execution
            best_dex = next(
                (p for p in self.dex_traders.keys() if p.value == route_info['best_dex']),
                DEXProtocol.UNISWAP_V2
            )
            
            trader = self.dex_traders[best_dex]
            
            trade_params = {
                'token_in': token_in,
                'token_out': token_out,
                'amount': amount,
                'slippage': risk_assessment.get('slippage', config.get('trading.default_slippage', 0.5)),
                'min_amount_out': self.calculate_min_amount_out(
                    route_info['amount_out'],
                    risk_assessment.get('slippage', 0.5)
                ),
                'deadline': self.get_deadline(1200),  # 20 minutes
                'wallet_address': self.wallet_address
            }
            
            # Add MEV protection
            protected_params = await self.mev_protector.protect_trade(trade_params)
            
            # Execute trade
            if config.get('trading.paper_trading', True):
                execution_result = await self.simulate_trade_execution(protected_params)
            else:
                execution_result = await trader.execute_swap(protected_params)
            
            # Log execution
            if execution_result.get('success', False):
                self.logger.info(
                    f"Trade executed successfully: {amount} {token_in} -> "
                    f"{execution_result['amount_out']} {token_out} on {best_dex.value}"
                )
            else:
                self.logger.error(f"Trade execution failed: {execution_result.get('error', 'Unknown error')}")
            
            return execution_result
            
        except Exception as e:
            self.logger.error(f"Error executing trade: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def prepare_trade_params(self, signal: Dict, risk_assessment: Dict) -> tuple:
        """Prepare trade parameters from signal and risk assessment"""
        try:
            # This would typically map symbol names to token addresses
            # For demo, using simplified mapping
            symbol_map = {
                'ETH': '0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee',  # Native ETH
                'WETH': '0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2',
                'USDC': '0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48',
                'USDT': '0xdAC17F958D2ee523a2206206994597C13D831ec7'
            }
            
            symbol = signal.get('symbol', 'ETH/USDC')
            base_token, quote_token = symbol.split('/') if '/' in symbol else ('ETH', 'USDC')
            
            if signal['action'] == TradingAction.BUY:
                token_in = symbol_map.get(quote_token, symbol_map['USDC'])
                token_out = symbol_map.get(base_token, symbol_map['WETH'])
            else:  # SELL
                token_in = symbol_map.get(base_token, symbol_map['WETH'])
                token_out = symbol_map.get(quote_token, symbol_map['USDC'])
            
            # Calculate amount based on position size and portfolio value
            portfolio_value = risk_assessment.get('portfolio_value', 10000)  # Demo value
            position_size = risk_assessment.get('position_size', 0.02)
            amount = int(portfolio_value * position_size * 10**6)  # Assuming USDC decimals
            
            return token_in, token_out, amount
            
        except Exception as e:
            self.logger.error(f"Error preparing trade params: {e}")
            return None, None, 0
    
    def calculate_min_amount_out(self, amount_out: int, slippage: float) -> int:
        """Calculate minimum amount out with slippage"""
        slippage_bps = int(slippage * 100)
        return amount_out * (10000 - slippage_bps) // 10000
    
    def get_deadline(self, seconds: int) -> int:
        """Get transaction deadline timestamp"""
        return self.web3.eth.get_block('latest')['timestamp'] + seconds
    
    async def simulate_trade_execution(self, trade_params: Dict) -> Dict:
        """Simulate trade execution for paper trading"""
        # Simulate realistic execution with random slippage and fees
        import random
        import time
        
        slippage = random.uniform(0.1, 1.0)  # 0.1% to 1% slippage
        fees = trade_params['amount'] * 0.003  # 0.3% fees
        
        simulated_output = trade_params['min_amount_out'] * (1 - slippage / 100)
        
        # Simulate network delay
        await asyncio.sleep(0.5)
        
        return {
            'success': True,
            'tx_hash': f"0x{''.join([str(random.randint(0, 9)) for _ in range(64)])}",
            'amount_in': trade_params['amount'],
            'amount_out': int(simulated_output),
            'slippage': slippage,
            'fees': int(fees),
            'execution_time': time.time(),
            'protocol': 'SIMULATION',
            'paper_trading': True
        }
    
    async def get_portfolio_balance(self) -> Dict:
        """Get portfolio balances for all tracked tokens"""
        tokens = {
            'WETH': '0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2',
            'USDC': '0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48',
            'USDT': '0xdAC17F958D2ee523a2206206994597C13D831ec7'
        }
        
        balances = {}
        for symbol, address in tokens.items():
            balance = await self.dex_traders[DEXProtocol.UNISWAP_V2].get_token_balance(
                address, self.wallet_address
            )
            balances[symbol] = balance
        
        # Add native ETH balance
        balances['ETH'] = self.web3.eth.get_balance(self.wallet_address)
        
        return balances