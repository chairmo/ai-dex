"""
Uniswap V2/V3 Trader Implementation
"""

import json
import os
from typing import Dict, List
from web3 import Web3

from src.core.constants import DEXProtocol
from src.utils.logger import setup_logger
from .base_trader import BaseDEXTrader

class UniswapV2Trader(BaseDEXTrader):
    """Uniswap V2 trader implementation"""
    
    def __init__(self, web3: Web3, protocol: DEXProtocol):
        super().__init__(web3, protocol)
        self.router_address = None
        self.factory_address = None
        
    async def initialize(self):
        """Initialize Uniswap V2 trader"""
        try:
            # Load contract addresses based on network
            network_id = self.web3.eth.chain_id
            
            if network_id == 1:  # Ethereum Mainnet
                self.router_address = "0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D"
            elif network_id == 11155111:  # Sepolia
                self.router_address = "0xC532a74256D3Db42D0Bf7a0400fEFDbad7694008"
            else:
                raise ValueError(f"Unsupported network: {network_id}")
            
            # Load router contract ABI
            abi_path = os.path.join(os.path.dirname(__file__), 'contract_abis', 'uniswap_v2_router.json')
            with open(abi_path, 'r') as f:
                router_abi = json.load(f)
            
            self.contract = self.load_contract(self.router_address, router_abi)
            self.logger.info(f"Uniswap V2 trader initialized on network {network_id}")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize Uniswap V2 trader: {e}")
            raise
    
    async def get_price(self, token_in: str, token_out: str, amount: int) -> Dict:
        """Get price quote from Uniswap V2"""
        try:
            if token_in == token_out:
                return {
                    'amount_out': amount,
                    'price_impact': 0,
                    'success': True
                }
            
            # Get amounts out
            amounts_out = self.contract.functions.getAmountsOut(
                amount,
                [token_in, token_out]
            ).call()
            
            amount_out = amounts_out[-1]
            
            # Calculate price impact (simplified)
            price_impact = await self.estimate_price_impact(token_in, token_out, amount)
            
            return {
                'amount_out': amount_out,
                'price_impact': price_impact,
                'path': [token_in, token_out],
                'success': True
            }
            
        except Exception as e:
            self.logger.error(f"Price query failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def estimate_price_impact(self, token_in: str, token_out: str, amount: int) -> float:
        """Estimate price impact for trade"""
        try:
            # Simplified price impact estimation
            # In production, this would use pool reserves
            if amount < 1000 * 10**6:  # Less than $1000
                return 0.1  # 0.1% impact
            elif amount < 10000 * 10**6:  # Less than $10,000
                return 0.5  # 0.5% impact
            else:
                return 1.0  # 1.0% impact
        except:
            return 1.0  # Conservative default
    
    async def execute_swap(self, trade_params: Dict) -> Dict:
        """Execute swap on Uniswap V2"""
        try:
            if not self.validate_trade_params(trade_params):
                return {
                    'success': False,
                    'error': 'Invalid trade parameters'
                }
            
            token_in = trade_params['token_in']
            token_out = trade_params['token_out']
            amount_in = trade_params['amount']
            min_amount_out = trade_params['min_amount_out']
            deadline = trade_params['deadline']
            wallet_address = trade_params['wallet_address']
            
            # Build transaction
            if token_in.lower() == '0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee':
                # ETH -> Token
                transaction = self.contract.functions.swapExactETHForTokens(
                    min_amount_out,
                    [token_in, token_out],
                    wallet_address,
                    deadline
                ).build_transaction({
                    'from': wallet_address,
                    'value': amount_in,
                    'gas': self.gas_limit,
                    'gasPrice': await self.get_gas_price(),
                    'nonce': self.web3.eth.get_transaction_count(wallet_address)
                })
            elif token_out.lower() == '0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee':
                # Token -> ETH
                transaction = self.contract.functions.swapExactTokensForETH(
                    amount_in,
                    min_amount_out,
                    [token_in, token_out],
                    wallet_address,
                    deadline
                ).build_transaction({
                    'from': wallet_address,
                    'gas': self.gas_limit,
                    'gasPrice': await self.get_gas_price(),
                    'nonce': self.web3.eth.get_transaction_count(wallet_address)
                })
            else:
                # Token -> Token
                transaction = self.contract.functions.swapExactTokensForTokens(
                    amount_in,
                    min_amount_out,
                    [token_in, token_out],
                    wallet_address,
                    deadline
                ).build_transaction({
                    'from': wallet_address,
                    'gas': self.gas_limit,
                    'gasPrice': await self.get_gas_price(),
                    'nonce': self.web3.eth.get_transaction_count(wallet_address)
                })
            
            # Estimate gas
            transaction['gas'] = await self.estimate_gas(transaction)
            
            # Sign and send transaction
            signed_txn = self.web3.eth.account.sign_transaction(
                transaction, self.private_key
            )
            
            tx_hash = self.web3.eth.send_raw_transaction(signed_txn.rawTransaction)
            
            # Wait for confirmation
            receipt = await self.wait_for_transaction(tx_hash)
            
            if receipt.status == 1:
                return {
                    'success': True,
                    'tx_hash': tx_hash.hex(),
                    'amount_in': amount_in,
                    'amount_out': min_amount_out,  # Actual amount would be from events
                    'gas_used': receipt.gasUsed,
                    'effective_gas_price': receipt.effectiveGasPrice,
                    'protocol': self.protocol.value
                }
            else:
                return {
                    'success': False,
                    'error': 'Transaction failed',
                    'tx_hash': tx_hash.hex()
                }
                
        except Exception as e:
            self.logger.error(f"Swap execution failed: {e}")
            return {
                'success': False,
                'error': str(e)
            }
    
    async def wait_for_transaction(self, tx_hash: str, timeout: int = 120) -> Dict:
        """Wait for transaction confirmation"""
        import asyncio
        import time
        
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                receipt = self.web3.eth.get_transaction_receipt(tx_hash)
                if receipt is not None:
                    return receipt
            except:
                pass
            
            await asyncio.sleep(2)
        
        raise TimeoutError(f"Transaction not confirmed within {timeout} seconds")

class UniswapV3Trader(BaseDEXTrader):
    """Uniswap V3 trader implementation"""
    
    def __init__(self, web3: Web3, protocol: DEXProtocol):
        super().__init__(web3, protocol)
        
    async def initialize(self):
        """Initialize Uniswap V3 trader"""
        # Implementation would be similar to V2 but with V3-specific logic
        self.logger.info("Uniswap V3 trader initialized")
    
    async def get_price(self, token_in: str, token_out: str, amount: int) -> Dict:
        """Get price quote from Uniswap V3"""
        # Uniswap V3 implementation with concentrated liquidity
        return {
            'success': False,
            'error': 'Uniswap V3 not yet implemented'
        }
    
    async def execute_swap(self, trade_params: Dict) -> Dict:
        """Execute swap on Uniswap V3"""
        return {
            'success': False,
            'error': 'Uniswap V3 not yet implemented'
        }