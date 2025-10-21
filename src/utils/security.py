"""
Security Utilities for Safe Trading Operations
"""

import os
import hashlib
import hmac
import base64
from typing import Optional
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from src.utils.logger import setup_logger

class SecurityManager:
    """
    Security manager for encryption, decryption, and secure operations
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.fernet = None
        self.initialize_encryption()
    
    def initialize_encryption(self):
        """Initialize encryption system"""
        try:
            # Get encryption key from environment or generate one
            encryption_key = os.getenv('ENCRYPTION_KEY')
            
            if not encryption_key:
                self.logger.warning("No ENCRYPTION_KEY found in environment, generating temporary key")
                encryption_key = Fernet.generate_key()
            
            self.fernet = Fernet(encryption_key)
            self.logger.info("Encryption system initialized")
            
        except Exception as e:
            self.logger.error(f"Encryption initialization failed: {e}")
            raise
    
    def encrypt_private_key(self, private_key: str, password: str) -> Optional[str]:
        """
        Encrypt private key with password
        
        Args:
            private_key: Private key to encrypt
            password: Encryption password
            
        Returns:
            Encrypted private key
        """
        try:
            if not private_key or not password:
                raise ValueError("Private key and password are required")
            
            # Derive key from password
            salt = os.urandom(16)
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
            
            # Encrypt private key
            fernet = Fernet(key)
            encrypted_key = fernet.encrypt(private_key.encode())
            
            # Combine salt and encrypted data
            encrypted_data = salt + encrypted_key
            
            return base64.urlsafe_b64encode(encrypted_data).decode()
            
        except Exception as e:
            self.logger.error(f"Private key encryption failed: {e}")
            return None
    
    def decrypt_private_key(self, encrypted_key: str, password: str) -> Optional[str]:
        """
        Decrypt private key with password
        
        Args:
            encrypted_key: Encrypted private key
            password: Decryption password
            
        Returns:
            Decrypted private key
        """
        try:
            if not encrypted_key or not password:
                raise ValueError("Encrypted key and password are required")
            
            # Decode base64
            encrypted_data = base64.urlsafe_b64decode(encrypted_key.encode())
            
            # Extract salt and encrypted key
            salt = encrypted_data[:16]
            encrypted_key_data = encrypted_data[16:]
            
            # Derive key from password
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
            
            # Decrypt private key
            fernet = Fernet(key)
            decrypted_key = fernet.decrypt(encrypted_key_data)
            
            return decrypted_key.decode()
            
        except Exception as e:
            self.logger.error(f"Private key decryption failed: {e}")
            return None
    
    def hash_sensitive_data(self, data: str) -> str:
        """
        Hash sensitive data for storage
        
        Args:
            data: Data to hash
            
        Returns:
            Hashed data
        """
        try:
            return hashlib.sha256(data.encode()).hexdigest()
        except Exception as e:
            self.logger.error(f"Data hashing failed: {e}")
            raise
    
    def validate_api_key(self, api_key: str, expected_hash: str) -> bool:
        """
        Validate API key against stored hash
        
        Args:
            api_key: API key to validate
            expected_hash: Expected hash value
            
        Returns:
            Whether API key is valid
        """
        try:
            actual_hash = self.hash_sensitive_data(api_key)
            return hmac.compare_digest(actual_hash, expected_hash)
        except Exception as e:
            self.logger.error(f"API key validation failed: {e}")
            return False
    
    def secure_erase(self, data: str):
        """
        Securely erase sensitive data from memory
        """
        try:
            # Overwrite data in memory (simplified implementation)
            # In production, this would use more secure memory management
            data = '0' * len(data)
            del data
        except Exception as e:
            self.logger.error(f"Secure erase failed: {e}")
    
    def generate_secure_password(self, length: int = 32) -> str:
        """
        Generate secure random password
        
        Args:
            length: Password length
            
        Returns:
            Secure random password
        """
        try:
            return base64.urlsafe_b64encode(os.urandom(length)).decode()[:length]
        except Exception as e:
            self.logger.error(f"Password generation failed: {e}")
            raise
    
    def validate_transaction_safety(self, transaction_data: dict) -> dict:
        """
        Validate transaction for safety concerns
        
        Args:
            transaction_data: Transaction data to validate
            
        Returns:
            Validation results
        """
        try:
            issues = []
            
            # Check for suspicious amounts
            amount = transaction_data.get('amount', 0)
            if amount <= 0:
                issues.append('Invalid transaction amount')
            
            # Check for suspicious addresses
            to_address = transaction_data.get('to_address', '')
            if not to_address or len(to_address) != 42:  # Standard Ethereum address length
                issues.append('Invalid recipient address')
            
            # Check gas limits
            gas_limit = transaction_data.get('gas_limit', 0)
            if gas_limit > 1000000:  # Arbitrary high limit
                issues.append('Suspiciously high gas limit')
            
            # Check for known malicious contracts
            malicious_contracts = [
                '0x7a250d5630B4cF539739dF2C5dAcb4c659F2488D',  # Example, would have real list
            ]
            
            if to_address in malicious_contracts:
                issues.append('Recipient address is in known malicious contracts list')
            
            return {
                'is_safe': len(issues) == 0,
                'issues': issues,
                'recommendation': 'Proceed with caution' if issues else 'Transaction appears safe'
            }
            
        except Exception as e:
            self.logger.error(f"Transaction safety validation failed: {e}")
            return {
                'is_safe': False,
                'issues': [f'Validation error: {str(e)}'],
                'recommendation': 'Do not proceed'
            }