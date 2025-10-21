"""
Configuration management for the trading bot
"""

import os
import yaml
from typing import Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

class Config:
    """
    Configuration manager that loads settings from YAML files and environment variables
    """
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Config, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._config = {}
        self._environment = os.getenv('ENVIRONMENT', 'development')
        self._load_configuration()
        self._initialized = True
    
    def _load_configuration(self):
        """Load configuration from files and environment variables"""
        try:
            # Load base configuration
            base_config_path = f"config/environments/base.yaml"
            with open(base_config_path, 'r') as file:
                self._config = yaml.safe_load(file)
            
            # Load environment-specific configuration
            env_config_path = f"config/environments/{self._environment}.yaml"
            if os.path.exists(env_config_path):
                with open(env_config_path, 'r') as file:
                    env_config = yaml.safe_load(file)
                    self._merge_configs(self._config, env_config)
            
            # Override with environment variables
            self._override_with_env_vars()
            
            print(f"✅ Configuration loaded for environment: {self._environment}")
            
        except Exception as e:
            print(f"❌ Error loading configuration: {e}")
            raise
    
    def _merge_configs(self, base: Dict, update: Dict):
        """Recursively merge two configuration dictionaries"""
        for key, value in update.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                self._merge_configs(base[key], value)
            else:
                base[key] = value
    
    def _override_with_env_vars(self):
        """Override configuration with environment variables"""
        # Trading settings
        if os.getenv('TRADING_ENABLED'):
            self._config['trading']['enabled'] = os.getenv('TRADING_ENABLED').lower() == 'true'
        
        if os.getenv('PAPER_TRADING'):
            self._config['trading']['paper_trading'] = os.getenv('PAPER_TRADING').lower() == 'true'
        
        if os.getenv('DEFAULT_SLIPPAGE'):
            self._config['trading']['default_slippage'] = float(os.getenv('DEFAULT_SLIPPAGE'))
        
        # Risk management
        if os.getenv('MAX_POSITION_SIZE'):
            self._config['risk']['max_position_size'] = float(os.getenv('MAX_POSITION_SIZE'))
        
        # Blockchain settings
        if os.getenv('ETH_RPC_URL_MAINNET'):
            self._config['blockchain']['rpc_urls'] = {
                'ethereum_mainnet': os.getenv('ETH_RPC_URL_MAINNET'),
                'ethereum_sepolia': os.getenv('ETH_RPC_URL_SEPOLIA', ''),
                'bsc_mainnet': os.getenv('BSC_RPC_URL', ''),
                'polygon_mainnet': os.getenv('POLYGON_RPC_URL', '')
            }
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value using dot notation
        
        Args:
            key: Configuration key in dot notation (e.g., 'trading.enabled')
            default: Default value if key not found
            
        Returns:
            Configuration value
        """
        keys = key.split('.')
        value = self._config
        
        try:
            for k in keys:
                value = value[k]
            return value
        except (KeyError, TypeError):
            return default
    
    def set(self, key: str, value: Any):
        """
        Set configuration value using dot notation
        
        Args:
            key: Configuration key in dot notation
            value: Value to set
        """
        keys = key.split('.')
        config = self._config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
    
    @property
    def environment(self) -> str:
        """Get current environment"""
        return self._environment
    
    @property
    def is_production(self) -> bool:
        """Check if running in production"""
        return self._environment == 'production'
    
    @property
    def is_development(self) -> bool:
        """Check if running in development"""
        return self._environment == 'development'
    
    def get_private_key(self) -> str:
        """Safely get private key from environment"""
        private_key = os.getenv('TRADER_PRIVATE_KEY')
        if not private_key:
            raise ValueError("TRADER_PRIVATE_KEY environment variable not set")
        return private_key
    
    def get_rpc_url(self, network: str = None) -> str:
        """Get RPC URL for specified network"""
        network = network or self.get('blockchain.network', 'ethereum_sepolia')
        rpc_urls = self.get('blockchain.rpc_urls', {})
        
        if network not in rpc_urls:
            raise ValueError(f"RPC URL not configured for network: {network}")
        
        return rpc_urls[network]

# Global configuration instance
config = Config()