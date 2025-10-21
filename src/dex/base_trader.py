"""
Base DEX Trader class with common functionality
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from web3 import Web3
from web3.contract import Contract

from src.core.config import config
from src.core.constants import DEXProtocol, TradingAction
from src.utils.logger import setup_logger

class BaseDEXTrader(ABC):
    """
    Abstract base class for DEX traders
    """
    
    def __init__(self, web3: Web3, protocol: DEXProtocol):
        self.web3 = web3
        self.protocol = protocol
        self.logger = setup_logger(__name__)
        self.contract = None
        self.gas_limit = config.get('blockchain.gas_limit', 300000)
        
    @abstractmethod
    async def initialize(self):
        """Initialize the trader with contract addresses"""
        pass
    
    @abstractmethod
    async def get_price(self, token_in: str, token_out: str, amount: int) -> Dict:
        """Get current price for token swap"""
        pass
    
    @abstractmethod
    async def execute_swap(self, trade_params: Dict) -> Dict:
        """Execute token swap"""
        pass
    
    def load_contract(self, address: str, abi: List) -> Contract:
        """Load smart contract"""
        try:
            checksum_address = Web3.to_checksum_address(address)
            contract = self.web3.eth.contract(
                address=checksum_address,
                abi=abi
            )
            self.logger.debug(f"Loaded contract at {address}")
            return contract
        except Exception as e:
            self.logger.error(f"Error loading contract {address}: {e}")
            raise
    
    def validate_trade_params(self, trade_params: Dict) -> bool:
        """Validate trade parameters"""
        required_fields = ['token_in', 'token_out', 'amount', 'slippage']
        
        for field in required_fields:
            if field not in trade_params:
                self.logger.error(f"Missing required field: {field}")
                return False
        
        if trade_params['amount'] <= 0:
            self.logger.error("Trade amount must be positive")
            return False
        
        if not (0 < trade_params['slippage'] <= 100):
            self.logger.error("Slippage must be between 0 and 100")
            return False
        
        return True
    
    async def estimate_gas(self, transaction: Dict) -> int:
        """Estimate gas for transaction"""
        try:
            gas_estimate = self.web3.eth.estimate_gas(transaction)
            return min(int(gas_estimate * 1.2), self.gas_limit)  # 20% buffer
        except Exception as e:
            self.logger.warning(f"Gas estimation failed: {e}, using default: {self.gas_limit}")
            return self.gas_limit
    
    async def get_gas_price(self) -> int:
        """Get current gas price"""
        try:
            base_fee = self.web3.eth.get_block('latest')['baseFeePerGas']
            priority_fee = self.web3.eth.max_priority_fee
            return int(base_fee + priority_fee * 1.1)  # 10% priority fee buffer
        except Exception as e:
            self.logger.warning(f"Gas price estimation failed: {e}, using default")
            return self.web3.eth.gas_price
    
    def calculate_min_amount_out(self, amount_out: int, slippage: float) -> int:
        """Calculate minimum amount out considering slippage"""
        slippage_bps = int(slippage * 100)  # Convert to basis points
        min_amount = amount_out * (10000 - slippage_bps) // 10000
        return min_amount
    
    async def get_token_balance(self, token_address: str, wallet_address: str) -> int:
        """Get token balance for wallet"""
        try:
            if token_address.lower() == '0xeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee':
                # Native token (ETH)
                return self.web3.eth.get_balance(wallet_address)
            else:
                # ERC20 token
                token_contract = self.load_contract(token_address, self.get_erc20_abi())
                return token_contract.functions.balanceOf(wallet_address).call()
        except Exception as e:
            self.logger.error(f"Error getting token balance: {e}")
            return 0
    
    def get_erc20_abi(self) -> List:
        """Get standard ERC20 ABI"""
        return [
            {
                "constant": True,
                "inputs": [{"name": "_owner", "type": "address"}],
                "name": "balanceOf",
                "outputs": [{"name": "balance", "type": "uint256"}],
                "type": "function"
            },
            {
                "constant": False,
                "inputs": [
                    {"name": "_to", "type": "address"},
                    {"name": "_value", "type": "uint256"}
                ],
                "name": "transfer",
                "outputs": [{"name": "", "type": "bool"}],
                "type": "function"
            },
            {
                "constant": False,
                "inputs": [
                    {"name": "_spender", "type": "address"},
                    {"name": "_value", "type": "uint256"}
                ],
                "name": "approve",
                "outputs": [{"name": "", "type": "bool"}],
                "type": "function"
            },
            {
                "constant": True,
                "inputs": [
                    {"name": "_owner", "type": "address"},
                    {"name": "_spender", "type": "address"}
                ],
                "name": "allowance",
                "outputs": [{"name": "", "type": "uint256"}],
                "type": "function"
            }
        ]