"""
Correlation Analysis Engine for Portfolio Assets
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Tuple
import asyncio

from src.utils.logger import setup_logger

class CorrelationEngine:
    """
    Advanced correlation analysis for portfolio risk management
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.correlation_data = {}
        self.historical_correlations = {}
        
    async def analyze_asset_correlations(self, symbols: List[str], 
                                       price_data: Dict) -> Dict:
        """
        Analyze correlations between multiple assets
        
        Args:
            symbols: List of asset symbols
            price_data: Historical price data
            
        Returns:
            Correlation analysis results
        """
        try:
            if len(symbols) < 2:
                return self.get_empty_correlation_analysis(symbols)
            
            # Calculate correlation matrix
            correlation_matrix = await self.calculate_correlation_matrix(symbols, price_data)
            
            # Find highly correlated pairs
            high_corr_pairs = await self.find_high_correlations(correlation_matrix, symbols)
            
            # Calculate correlation clusters
            clusters = await self.find_correlation_clusters(correlation_matrix, symbols)
            
            # Analyze correlation stability
            stability = await self.analyze_correlation_stability(symbols, price_data)
            
            # Calculate diversification metrics
            diversification = await self.calculate_diversification_metrics(correlation_matrix)
            
            return {
                'correlation_matrix': correlation_matrix,
                'high_correlation_pairs': high_corr_pairs,
                'correlation_clusters': clusters,
                'correlation_stability': stability,
                'diversification_metrics': diversification,
                'analysis_timestamp': pd.Timestamp.now()
            }
            
        except Exception as e:
            self.logger.error(f"Correlation analysis failed: {e}")
            return self.get_empty_correlation_analysis(symbols)
    
    async def calculate_correlation_matrix(self, symbols: List[str], price_data: Dict) -> pd.DataFrame:
        """Calculate correlation matrix from price data"""
        try:
            returns_data = {}
            
            for symbol in symbols:
                if symbol in price_data and 'ohlcv' in price_data[symbol]:
                    df = pd.DataFrame(
                        price_data[symbol]['ohlcv'],
                        columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                    )
                    # Calculate returns
                    returns_data[symbol] = df['close'].pct_change().dropna()
            
            # Create returns DataFrame
            returns_df = pd.DataFrame(returns_data)
            
            # Calculate correlation matrix
            correlation_matrix = returns_df.corr()
            
            return correlation_matrix
            
        except Exception as e:
            self.logger.warning(f"Correlation matrix calculation failed: {e}")
            # Return identity matrix as fallback
            return pd.DataFrame(np.eye(len(symbols)), index=symbols, columns=symbols)
    
    async def find_high_correlations(self, correlation_matrix: pd.DataFrame, 
                                   symbols: List[str], threshold: float = 0.7) -> List[Dict]:
        """Find pairs with high correlation"""
        try:
            high_corr_pairs = []
            
            for i, symbol1 in enumerate(symbols):
                for j, symbol2 in enumerate(symbols):
                    if i >= j:  # Avoid duplicates and self-correlation
                        continue
                    
                    correlation = correlation_matrix.iloc[i, j]
                    
                    if abs(correlation) >= threshold:
                        high_corr_pairs.append({
                            'asset1': symbol1,
                            'asset2': symbol2,
                            'correlation': correlation,
                            'strength': 'VERY_HIGH' if abs(correlation) > 0.8 else 'HIGH'
                        })
            
            # Sort by correlation strength (absolute value)
            high_corr_pairs.sort(key=lambda x: abs(x['correlation']), reverse=True)
            
            return high_corr_pairs
            
        except Exception as e:
            self.logger.warning(f"High correlation finding failed: {e}")
            return []
    
    async def find_correlation_clusters(self, correlation_matrix: pd.DataFrame, 
                                      symbols: List[str], min_cluster_size: int = 2) -> List[Dict]:
        """Find clusters of highly correlated assets"""
        try:
            from sklearn.cluster import DBSCAN
            
            # Use correlation matrix for clustering
            corr_values = correlation_matrix.values
            
            # Convert correlations to distances (1 - |correlation|)
            distance_matrix = 1 - np.abs(corr_values)
            
            # Perform clustering
            clustering = DBSCAN(eps=0.3, min_samples=min_cluster_size, metric='precomputed')
            clusters = clustering.fit_predict(distance_matrix)
            
            # Organize results
            cluster_results = []
            unique_clusters = set(clusters)
            
            for cluster_id in unique_clusters:
                if cluster_id == -1:  # Noise points
                    continue
                
                cluster_symbols = [symbols[i] for i in range(len(symbols)) if clusters[i] == cluster_id]
                
                if len(cluster_symbols) >= min_cluster_size:
                    # Calculate average correlation within cluster
                    cluster_correlations = []
                    for i, sym1 in enumerate(cluster_symbols):
                        for j, sym2 in enumerate(cluster_symbols):
                            if i < j:
                                idx1 = symbols.index(sym1)
                                idx2 = symbols.index(sym2)
                                cluster_correlations.append(correlation_matrix.iloc[idx1, idx2])
                    
                    avg_correlation = np.mean(cluster_correlations) if cluster_correlations else 0
                    
                    cluster_results.append({
                        'cluster_id': cluster_id,
                        'assets': cluster_symbols,
                        'size': len(cluster_symbols),
                        'average_correlation': avg_correlation
                    })
            
            return cluster_results
            
        except Exception as e:
            self.logger.warning(f"Correlation clustering failed: {e}")
            return []
    
    async def analyze_correlation_stability(self, symbols: List[str], price_data: Dict,
                                          window_sizes: List[int] = None) -> Dict:
        """Analyze how stable correlations are over time"""
        try:
            if window_sizes is None:
                window_sizes = [30, 90, 180]  # Days
            
            stability_results = {}
            
            for window in window_sizes:
                window_correlations = await self.calculate_rolling_correlations(symbols, price_data, window)
                
                if window_correlations is not None:
                    # Calculate correlation stability (variance of correlations over time)
                    correlation_variance = window_correlations.var().mean()
                    stability_score = max(0, 1 - correlation_variance)  # Higher = more stable
                    
                    stability_results[f'{window}_day'] = {
                        'stability_score': stability_score,
                        'correlation_variance': correlation_variance,
                        'stability_level': self.stability_score_to_level(stability_score)
                    }
            
            return stability_results
            
        except Exception as e:
            self.logger.warning(f"Correlation stability analysis failed: {e}")
            return {}
    
    async def calculate_rolling_correlations(self, symbols: List[str], price_data: Dict,
                                           window: int) -> Optional[pd.DataFrame]:
        """Calculate rolling correlations over time"""
        try:
            returns_data = {}
            
            for symbol in symbols:
                if symbol in price_data and 'ohlcv' in price_data[symbol]:
                    df = pd.DataFrame(
                        price_data[symbol]['ohlcv'],
                        columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                    )
                    returns_data[symbol] = df['close'].pct_change().dropna()
            
            if len(returns_data) < 2:
                return None
            
            returns_df = pd.DataFrame(returns_data)
            
            # Calculate rolling correlations for first pair as representative
            if len(symbols) >= 2:
                symbol1, symbol2 = symbols[0], symbols[1]
                if symbol1 in returns_df.columns and symbol2 in returns_df.columns:
                    rolling_corr = returns_df[symbol1].rolling(window=window).corr(returns_df[symbol2])
                    return rolling_corr.dropna()
            
            return None
            
        except Exception as e:
            self.logger.warning(f"Rolling correlation calculation failed: {e}")
            return None
    
    async def calculate_diversification_metrics(self, correlation_matrix: pd.DataFrame) -> Dict:
        """Calculate portfolio diversification metrics"""
        try:
            corr_values = correlation_matrix.values
            n_assets = len(correlation_matrix)
            
            # Average correlation (excluding diagonal)
            mask = ~np.eye(n_assets, dtype=bool)
            avg_correlation = corr_values[mask].mean()
            
            # Correlation concentration (Herfindahl-like index for correlations)
            corr_abs = np.abs(corr_values[mask])
            corr_concentration = np.sum(corr_abs ** 2) / len(corr_abs)
            
            # Effective number of uncorrelated assets
            # Based on eigenvalue decomposition
            eigenvalues = np.linalg.eigvals(corr_values)
            effective_assets = np.sum(eigenvalues) ** 2 / np.sum(eigenvalues ** 2)
            
            # Diversification ratio (ratio of weighted avg volatility to portfolio volatility)
            # Simplified version for correlation matrix
            diversification_ratio = n_assets / effective_assets if effective_assets > 0 else 1
            
            return {
                'average_correlation': avg_correlation,
                'correlation_concentration': corr_concentration,
                'effective_assets': effective_assets,
                'diversification_ratio': diversification_ratio,
                'diversification_score': max(0, 100 * (1 - abs(avg_correlation)))
            }
            
        except Exception as e:
            self.logger.warning(f"Diversification metrics calculation failed: {e}")
            return {
                'average_correlation': 0,
                'correlation_concentration': 0,
                'effective_assets': len(correlation_matrix),
                'diversification_ratio': 1,
                'diversification_score': 100
            }
    
    def stability_score_to_level(self, score: float) -> str:
        """Convert stability score to descriptive level"""
        if score >= 0.8:
            return 'VERY_STABLE'
        elif score >= 0.6:
            return 'STABLE'
        elif score >= 0.4:
            return 'MODERATE'
        elif score >= 0.2:
            return 'VOLATILE'
        else:
            return 'HIGHLY_VOLATILE'
    
    async def predict_correlation_breakdown(self, symbols: List[str], price_data: Dict) -> Dict:
        """Predict potential correlation breakdowns"""
        try:
            # Simplified correlation breakdown prediction
            # In production, this would use more sophisticated models
            
            breakdown_risk = {}
            
            for symbol in symbols:
                # Calculate recent correlation volatility
                recent_corr_vol = await self.calculate_recent_correlation_volatility(symbol, symbols, price_data)
                
                # Simple heuristic for breakdown risk
                if recent_corr_vol > 0.3:
                    risk_level = 'HIGH'
                elif recent_corr_vol > 0.2:
                    risk_level = 'MEDIUM'
                elif recent_corr_vol > 0.1:
                    risk_level = 'LOW'
                else:
                    risk_level = 'VERY_LOW'
                
                breakdown_risk[symbol] = {
                    'correlation_volatility': recent_corr_vol,
                    'breakdown_risk': risk_level,
                    'warning': risk_level in ['HIGH', 'MEDIUM']
                }
            
            return breakdown_risk
            
        except Exception as e:
            self.logger.warning(f"Correlation breakdown prediction failed: {e}")
            return {}
    
    async def calculate_recent_correlation_volatility(self, target_symbol: str, all_symbols: List[str],
                                                     price_data: Dict, lookback_days: int = 30) -> float:
        """Calculate recent correlation volatility for a symbol"""
        try:
            if target_symbol not in all_symbols:
                return 0.0
            
            # Get other symbols
            other_symbols = [s for s in all_symbols if s != target_symbol]
            
            if not other_symbols:
                return 0.0
            
            # Calculate rolling correlations with other symbols
            rolling_corrs = []
            
            for other_symbol in other_symbols:
                rolling_corr = await self.calculate_rolling_correlations([target_symbol, other_symbol], price_data, 5)
                if rolling_corr is not None:
                    rolling_corrs.append(rolling_corr)
            
            if not rolling_corrs:
                return 0.0
            
            # Calculate volatility of correlations
            all_rolling_corrs = pd.concat(rolling_corrs, axis=1)
            correlation_volatility = all_rolling_corrs.std(axis=1).mean()
            
            return correlation_volatility
            
        except Exception as e:
            self.logger.warning(f"Recent correlation volatility calculation failed: {e}")
            return 0.0
    
    def get_empty_correlation_analysis(self, symbols: List[str]) -> Dict:
        """Return empty correlation analysis results"""
        return {
            'correlation_matrix': pd.DataFrame(np.eye(len(symbols)), index=symbols, columns=symbols),
            'high_correlation_pairs': [],
            'correlation_clusters': [],
            'correlation_stability': {},
            'diversification_metrics': {
                'average_correlation': 0,
                'correlation_concentration': 0,
                'effective_assets': len(symbols),
                'diversification_ratio': 1,
                'diversification_score': 100
            },
            'analysis_timestamp': pd.Timestamp.now()
        }