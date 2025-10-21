# src/utils/math_utils.py
import numpy as np
import pandas as pd
from typing import List, Tuple, Optional
from scipy import stats
import math

class MathUtils:
    """
    Mathematical utility functions for trading and analysis
    """
    
    @staticmethod
    def calculate_portfolio_volatility(weights: List[float], cov_matrix: np.ndarray) -> float:
        """Calculate portfolio volatility"""
        return np.sqrt(np.dot(weights.T, np.dot(cov_matrix, weights)))
    
    @staticmethod
    def calculate_sharpe_ratio(returns: List[float], risk_free_rate: float = 0.0) -> float:
        """Calculate Sharpe ratio"""
        if not returns or np.std(returns) == 0:
            return 0.0
        return (np.mean(returns) - risk_free_rate) / np.std(returns)
    
    @staticmethod
    def calculate_correlation_matrix(returns: pd.DataFrame) -> pd.DataFrame:
        """Calculate correlation matrix from returns DataFrame"""
        return returns.corr()
    
    @staticmethod
    def normalize_data(data: List[float]) -> List[float]:
        """Normalize data to [0, 1] range"""
        if not data:
            return []
        min_val = min(data)
        max_val = max(data)
        if max_val == min_val:
            return [0.5] * len(data)
        return [(x - min_val) / (max_val - min_val) for x in data]
    
    @staticmethod
    def standardize_data(data: List[float]) -> List[float]:
        """Standardize data to have mean=0, std=1"""
        if not data or np.std(data) == 0:
            return [0.0] * len(data)
        mean = np.mean(data)
        std = np.std(data)
        return [(x - mean) / std for x in data]
    
    @staticmethod
    def calculate_rolling_statistics(data: List[float], window: int) -> Tuple[List[float], List[float]]:
        """Calculate rolling mean and standard deviation"""
        if len(data) < window:
            return [], []
        
        means = []
        stds = []
        
        for i in range(window, len(data) + 1):
            window_data = data[i-window:i]
            means.append(np.mean(window_data))
            stds.append(np.std(window_data))
        
        return means, stds
    
    @staticmethod
    def detect_outliers_iqr(data: List[float]) -> List[bool]:
        """Detect outliers using Interquartile Range method"""
        if len(data) < 4:
            return [False] * len(data)
        
        q1 = np.percentile(data, 25)
        q3 = np.percentile(data, 75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        
        return [x < lower_bound or x > upper_bound for x in data]
    
    @staticmethod
    def calculate_confidence_interval(data: List[float], confidence: float = 0.95) -> Tuple[float, float]:
        """Calculate confidence interval for data"""
        if len(data) < 2:
            return 0.0, 0.0
        
        mean = np.mean(data)
        sem = stats.sem(data)
        ci = sem * stats.t.ppf((1 + confidence) / 2., len(data) - 1)
        
        return mean - ci, mean + ci
    
    @staticmethod
    def exponential_smoothing(data: List[float], alpha: float) -> List[float]:
        """Apply exponential smoothing to time series data"""
        if not data:
            return []
        
        smoothed = [data[0]]
        for i in range(1, len(data)):
            smoothed.append(alpha * data[i] + (1 - alpha) * smoothed[i-1])
        
        return smoothed
    
    @staticmethod
    def calculate_entropy(probabilities: List[float]) -> float:
        """Calculate Shannon entropy for probability distribution"""
        if not probabilities:
            return 0.0
        
        # Ensure probabilities sum to 1
        total = sum(probabilities)
        if total == 0:
            return 0.0
        
        normalized_probs = [p / total for p in probabilities]
        entropy = 0.0
        
        for p in normalized_probs:
            if p > 0:
                entropy -= p * math.log2(p)
        
        return entropy
    
    @staticmethod
    def monte_carlo_simulation(initial_value: float, 
                             mean_return: float, 
                             volatility: float, 
                             periods: int, 
                             simulations: int = 1000) -> np.ndarray:
        """Run Monte Carlo simulation for portfolio value"""
        results = np.zeros((simulations, periods))
        
        for i in range(simulations):
            # Generate random returns
            random_returns = np.random.normal(mean_return, volatility, periods)
            
            # Calculate cumulative product
            cumulative_returns = np.cumprod(1 + random_returns)
            results[i] = initial_value * cumulative_returns
        
        return results