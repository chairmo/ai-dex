"""
Machine Learning Price Predictor
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
import joblib
from typing import Dict, Optional
import os

from src.utils.logger import setup_logger

class MLPricePredictor:
    """
    Machine learning model for price prediction and trend classification
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.model = None
        self.scaler = StandardScaler()
        self.feature_columns = []
        self.model_path = "data/models/ml_models/price_predictor.joblib"
        
    async def initialize(self):
        """Initialize or load the ML model"""
        try:
            if os.path.exists(self.model_path):
                await self.load_model()
                self.logger.info("ML model loaded from disk")
            else:
                self.logger.info("No pre-trained model found, will train when data is available")
        except Exception as e:
            self.logger.error(f"Error initializing ML predictor: {e}")
    
    async def predict(self, market_data: Dict) -> Dict:
        """
        Predict price movement using ML model
        
        Args:
            market_data: Market data dictionary
            
        Returns:
            Prediction results
        """
        try:
            if self.model is None:
                return {'prediction': 'HOLD', 'confidence': 0, 'error': 'Model not trained'}
            
            # Prepare features
            features = await self.prepare_features(market_data)
            if features is None or len(features) == 0:
                return {'prediction': 'HOLD', 'confidence': 0, 'error': 'No features'}
            
            # Make prediction
            prediction, confidence = await self.make_prediction(features)
            
            return {
                'prediction': prediction,
                'confidence': confidence,
                'model_type': 'RandomForest',
                'features_used': len(self.feature_columns)
            }
            
        except Exception as e:
            self.logger.error(f"ML prediction error: {e}")
            return {'prediction': 'HOLD', 'confidence': 0, 'error': str(e)}
    
    async def prepare_features(self, market_data: Dict) -> Optional[pd.DataFrame]:
        """Prepare features for ML model"""
        try:
            if 'ohlcv' not in market_data or not market_data['ohlcv']:
                return None
            
            # Convert to DataFrame
            df = pd.DataFrame(
                market_data['ohlcv'],
                columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
            )
            
            if len(df) < 50:  # Need sufficient data
                return None
            
            # Calculate technical indicators as features
            features = pd.DataFrame()
            
            # Price-based features
            features['returns_1'] = df['close'].pct_change(1)
            features['returns_5'] = df['close'].pct_change(5)
            features['returns_10'] = df['close'].pct_change(10)
            features['volatility_20'] = df['close'].pct_change().rolling(20).std()
            
            # Moving averages
            features['sma_10'] = df['close'].rolling(10).mean()
            features['sma_20'] = df['close'].rolling(20).mean()
            features['sma_50'] = df['close'].rolling(50).mean()
            features['ema_12'] = df['close'].ewm(span=12).mean()
            features['ema_26'] = df['close'].ewm(span=26).mean()
            
            # RSI
            features['rsi'] = self.calculate_rsi(df['close'])
            
            # MACD
            macd, signal = self.calculate_macd(df['close'])
            features['macd'] = macd
            features['macd_signal'] = signal
            
            # Bollinger Bands
            bb_upper, bb_lower = self.calculate_bollinger_bands(df['close'])
            features['bb_position'] = (df['close'] - bb_lower) / (bb_upper - bb_lower)
            
            # Volume features
            features['volume_sma'] = df['volume'].rolling(20).mean()
            features['volume_ratio'] = df['volume'] / features['volume_sma']
            
            # Support and resistance levels (simplified)
            features['support_level'] = df['low'].rolling(20).min()
            features['resistance_level'] = df['high'].rolling(20).max()
            features['price_vs_support'] = df['close'] / features['support_level']
            features['price_vs_resistance'] = df['close'] / features['resistance_level']
            
            # Drop NaN values
            features = features.dropna()
            
            # Use only the most recent row for prediction
            if len(features) > 0:
                return features.iloc[[-1]]  # Return last row as DataFrame
            else:
                return None
                
        except Exception as e:
            self.logger.error(f"Feature preparation error: {e}")
            return None
    
    def calculate_rsi(self, prices: pd.Series, period: int = 14) -> pd.Series:
        """Calculate RSI indicator"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return rsi
    
    def calculate_macd(self, prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
        """Calculate MACD indicator"""
        ema_fast = prices.ewm(span=fast).mean()
        ema_slow = prices.ewm(span=slow).mean()
        macd = ema_fast - ema_slow
        macd_signal = macd.ewm(span=signal).mean()
        return macd, macd_signal
    
    def calculate_bollinger_bands(self, prices: pd.Series, period: int = 20, std: int = 2) -> tuple:
        """Calculate Bollinger Bands"""
        sma = prices.rolling(period).mean()
        rolling_std = prices.rolling(period).std()
        upper_band = sma + (rolling_std * std)
        lower_band = sma - (rolling_std * std)
        return upper_band, lower_band
    
    async def make_prediction(self, features: pd.DataFrame) -> tuple:
        """Make prediction using trained model"""
        try:
            # Ensure we have the right features
            if not all(col in features.columns for col in self.feature_columns):
                self.logger.warning("Feature mismatch, retraining model may be needed")
                return 'HOLD', 0.0
            
            # Select and scale features
            X = features[self.feature_columns]
            X_scaled = self.scaler.transform(X)
            
            # Predict probability
            probabilities = self.model.predict_proba(X_scaled)[0]
            prediction = self.model.predict(X_scaled)[0]
            
            # Convert numerical prediction to label
            prediction_label = 'BUY' if prediction == 1 else 'SELL' if prediction == 2 else 'HOLD'
            confidence = max(probabilities)
            
            return prediction_label, confidence
            
        except Exception as e:
            self.logger.error(f"Prediction error: {e}")
            return 'HOLD', 0.0
    
    async def train_model(self, features: pd.DataFrame, targets: pd.Series):
        """Train the ML model"""
        try:
            # Prepare targets (1: BUY, 0: HOLD, 2: SELL)
            # Based on future price movement
            price_changes = targets.pct_change(5).shift(-5)  # 5-period future change
            targets_class = pd.cut(price_changes, 
                                 bins=[-np.inf, -0.01, 0.01, np.inf], 
                                 labels=[2, 0, 1])  # 2: SELL, 0: HOLD, 1: BUY
            
            # Remove NaN values
            valid_idx = ~targets_class.isna()
            X = features[valid_idx]
            y = targets_class[valid_idx].astype(int)
            
            if len(X) < 100:  # Need sufficient data
                self.logger.warning("Insufficient data for training")
                return
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42, stratify=y
            )
            
            # Scale features
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                min_samples_split=5,
                min_samples_leaf=2,
                random_state=42,
                class_weight='balanced'
            )
            
            self.model.fit(X_train_scaled, y_train)
            self.feature_columns = features.columns.tolist()
            
            # Evaluate model
            train_score = self.model.score(X_train_scaled, y_train)
            test_score = self.model.score(X_test_scaled, y_test)
            
            self.logger.info(f"Model trained - Train accuracy: {train_score:.3f}, Test accuracy: {test_score:.3f}")
            
            # Save model
            await self.save_model()
            
        except Exception as e:
            self.logger.error(f"Model training error: {e}")
    
    async def save_model(self):
        """Save trained model to disk"""
        try:
            os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
            model_data = {
                'model': self.model,
                'scaler': self.scaler,
                'feature_columns': self.feature_columns
            }
            joblib.dump(model_data, self.model_path)
            self.logger.info(f"Model saved to {self.model_path}")
        except Exception as e:
            self.logger.error(f"Error saving model: {e}")
    
    async def load_model(self):
        """Load trained model from disk"""
        try:
            model_data = joblib.load(self.model_path)
            self.model = model_data['model']
            self.scaler = model_data['scaler']
            self.feature_columns = model_data['feature_columns']
            self.logger.info("Model loaded successfully")
        except Exception as e:
            self.logger.error(f"Error loading model: {e}")
    
    async def update_model(self, new_data: pd.DataFrame, new_targets: pd.Series):
        """Update model with new data (online learning)"""
        try:
            if self.model is None:
                await self.train_model(new_data, new_targets)
            else:
                # Online learning implementation would go here
                # For simplicity, we'll retrain periodically
                self.logger.info("Online learning not implemented, retraining needed")
        except Exception as e:
            self.logger.error(f"Model update error: {e}")