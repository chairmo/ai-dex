"""
Main AI Trading Analyzer - Orchestrates all analysis components
"""

import asyncio
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime

from src.core.constants import TradingAction, SignalStrength, RiskLevel
from src.utils.logger import setup_logger
from .technical_analysis import TechnicalAnalyzer
from .ml_predictor import MLPricePredictor
from .sentiment_analyzer import SentimentAnalyzer

class AITradingAnalyzer:
    """
    Main AI analyzer that combines technical, ML, and sentiment analysis
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Initialize analysis components
        self.technical_analyzer = TechnicalAnalyzer()
        self.ml_predictor = MLPricePredictor()
        self.sentiment_analyzer = SentimentAnalyzer()
        
        # Analysis weights (can be optimized)
        self.weights = {
            'technical': 0.5,
            'ml': 0.3,
            'sentiment': 0.2
        }
        
        self.logger.info("AI Trading Analyzer initialized")
    
    async def analyze_market_data(self, market_data: Dict) -> Dict:
        """
        Comprehensive market analysis combining all AI components
        
        Args:
            market_data: Dictionary containing price, volume, and other market data
            
        Returns:
            Trading signal with action, confidence, and risk assessment
        """
        try:
            self.logger.debug("Starting comprehensive market analysis")
            
            # Run all analyses in parallel
            technical_task = asyncio.create_task(
                self.technical_analyzer.analyze(market_data)
            )
            ml_task = asyncio.create_task(
                self.ml_predictor.predict(market_data)
            )
            sentiment_task = asyncio.create_task(
                self.sentiment_analyzer.analyze_sentiment(market_data)
            )
            
            # Wait for all analyses to complete
            technical_result, ml_result, sentiment_result = await asyncio.gather(
                technical_task, ml_task, sentiment_task,
                return_exceptions=True
            )
            
            # Handle exceptions in individual analyses
            if isinstance(technical_result, Exception):
                self.logger.error(f"Technical analysis failed: {technical_result}")
                technical_result = {'signal': 'HOLD', 'confidence': 0, 'strength': 1}
            
            if isinstance(ml_result, Exception):
                self.logger.error(f"ML prediction failed: {ml_result}")
                ml_result = {'prediction': 'HOLD', 'confidence': 0}
            
            if isinstance(sentiment_result, Exception):
                self.logger.error(f"Sentiment analysis failed: {sentiment_result}")
                sentiment_result = {'sentiment': 'NEUTRAL', 'score': 0}
            
            # Combine signals with weighted average
            combined_signal = await self.combine_signals(
                technical_result, ml_result, sentiment_result
            )
            
            # Generate final trading recommendation
            final_signal = await self.generate_final_signal(combined_signal, market_data)
            
            self.logger.info(
                f"Analysis complete: {final_signal['action']} with "
                f"confidence {final_signal['confidence']:.2f}"
            )
            
            return final_signal
            
        except Exception as e:
            self.logger.error(f"Error in market analysis: {e}")
            return self.get_default_signal()
    
    async def combine_signals(self, technical: Dict, ml: Dict, sentiment: Dict) -> Dict:
        """
        Combine signals from different analysis methods with weighted averaging
        """
        # Convert all signals to numerical scores (-1 for SELL, 0 for HOLD, +1 for BUY)
        technical_score = self.signal_to_score(technical.get('signal', 'HOLD'))
        ml_score = self.signal_to_score(ml.get('prediction', 'HOLD'))
        sentiment_score = self.sentiment_to_score(sentiment.get('sentiment', 'NEUTRAL'))
        
        # Calculate weighted combined score
        combined_score = (
            technical_score * self.weights['technical'] * technical.get('confidence', 0) +
            ml_score * self.weights['ml'] * ml.get('confidence', 0) +
            sentiment_score * self.weights['sentiment'] * sentiment.get('score', 0)
        )
        
        # Calculate overall confidence
        total_confidence = (
            self.weights['technical'] * technical.get('confidence', 0) +
            self.weights['ml'] * ml.get('confidence', 0) +
            self.weights['sentiment'] * sentiment.get('score', 0) * 0.5  # Sentiment confidence is different
        )
        
        # Normalize confidence to 0-1 range
        confidence = min(1.0, max(0.0, total_confidence))
        
        return {
            'combined_score': combined_score,
            'confidence': confidence,
            'component_signals': {
                'technical': technical,
                'ml': ml,
                'sentiment': sentiment
            }
        }
    
    def signal_to_score(self, signal: str) -> float:
        """Convert signal string to numerical score"""
        signal_map = {
            'STRONG_BUY': 1.0,
            'BUY': 0.7,
            'WEAK_BUY': 0.3,
            'HOLD': 0.0,
            'WEAK_SELL': -0.3,
            'SELL': -0.7,
            'STRONG_SELL': -1.0
        }
        return signal_map.get(signal.upper(), 0.0)
    
    def sentiment_to_score(self, sentiment: str) -> float:
        """Convert sentiment to numerical score"""
        sentiment_map = {
            'VERY_BULLISH': 1.0,
            'BULLISH': 0.5,
            'NEUTRAL': 0.0,
            'BEARISH': -0.5,
            'VERY_BEARISH': -1.0
        }
        return sentiment_map.get(sentiment.upper(), 0.0)
    
    async def generate_final_signal(self, combined_signal: Dict, market_data: Dict) -> Dict:
        """
        Generate final trading signal based on combined analysis
        """
        score = combined_signal['combined_score']
        confidence = combined_signal['confidence']
        
        # Determine action based on score and confidence threshold
        if confidence < 0.3:  # Low confidence
            action = TradingAction.HOLD
            strength = SignalStrength.VERY_WEAK
        elif score > 0.3 and confidence >= 0.6:
            action = TradingAction.BUY
            strength = self.score_to_strength(score)
        elif score < -0.3 and confidence >= 0.6:
            action = TradingAction.SELL
            strength = self.score_to_strength(abs(score))
        else:
            action = TradingAction.HOLD
            strength = SignalStrength.NEUTRAL
        
        # Determine risk level
        risk_level = self.assess_risk_level(combined_signal, market_data)
        
        # Calculate position size suggestion (0-1 representing portfolio percentage)
        position_size = await self.suggest_position_size(confidence, strength, risk_level)
        
        return {
            'timestamp': datetime.now(),
            'action': action,
            'strength': strength,
            'confidence': confidence,
            'risk_level': risk_level,
            'position_size': position_size,
            'symbol': market_data.get('symbol', 'UNKNOWN'),
            'current_price': market_data.get('price', 0),
            'analysis_metadata': combined_signal['component_signals'],
            'key_levels': await self.extract_key_levels(combined_signal, market_data)
        }
    
    def score_to_strength(self, score: float) -> SignalStrength:
        """Convert numerical score to signal strength"""
        if score >= 0.8:
            return SignalStrength.VERY_STRONG
        elif score >= 0.6:
            return SignalStrength.STRONG
        elif score >= 0.4:
            return SignalStrength.NEUTRAL
        elif score >= 0.2:
            return SignalStrength.WEAK
        else:
            return SignalStrength.VERY_WEAK
    
    def assess_risk_level(self, combined_signal: Dict, market_data: Dict) -> RiskLevel:
        """Assess overall risk level for the trade"""
        volatility = market_data.get('volatility', 0)
        confidence = combined_signal['confidence']
        
        if volatility > 0.1 and confidence < 0.6:  # High volatility, low confidence
            return RiskLevel.VERY_HIGH
        elif volatility > 0.05 or confidence < 0.7:
            return RiskLevel.HIGH
        elif volatility > 0.02 or confidence < 0.8:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW
    
    async def suggest_position_size(self, confidence: float, strength: SignalStrength, risk_level: RiskLevel) -> float:
        """Suggest position size based on confidence, strength, and risk"""
        base_size = 0.02  # Base 2% position
        
        # Adjust for confidence
        confidence_multiplier = confidence
        
        # Adjust for signal strength
        strength_multiplier = {
            SignalStrength.VERY_WEAK: 0.25,
            SignalStrength.WEAK: 0.5,
            SignalStrength.NEUTRAL: 0.75,
            SignalStrength.STRONG: 1.0,
            SignalStrength.VERY_STRONG: 1.25
        }.get(strength, 0.5)
        
        # Adjust for risk level
        risk_multiplier = {
            RiskLevel.LOW: 1.2,
            RiskLevel.MEDIUM: 1.0,
            RiskLevel.HIGH: 0.7,
            RiskLevel.VERY_HIGH: 0.3
        }.get(risk_level, 0.5)
        
        suggested_size = base_size * confidence_multiplier * strength_multiplier * risk_multiplier
        
        # Apply limits
        return max(0.005, min(suggested_size, 0.1))  # Between 0.5% and 10%
    
    async def extract_key_levels(self, combined_signal: Dict, market_data: Dict) -> Dict:
        """Extract key support and resistance levels"""
        technical = combined_signal['component_signals']['technical']
        
        return {
            'support_levels': technical.get('support_levels', []),
            'resistance_levels': technical.get('resistance_levels', []),
            'pivot_points': technical.get('pivot_points', {}),
            'trend_direction': technical.get('trend_direction', 'SIDEWAYS')
        }
    
    def get_default_signal(self) -> Dict:
        """Return default HOLD signal when analysis fails"""
        return {
            'timestamp': datetime.now(),
            'action': TradingAction.HOLD,
            'strength': SignalStrength.VERY_WEAK,
            'confidence': 0.0,
            'risk_level': RiskLevel.HIGH,
            'position_size': 0.0,
            'symbol': 'UNKNOWN',
            'current_price': 0,
            'analysis_metadata': {},
            'key_levels': {
                'support_levels': [],
                'resistance_levels': [],
                'pivot_points': {},
                'trend_direction': 'UNKNOWN'
            }
        }
    
    async def update_weights(self, performance_data: Dict):
        """
        Update analysis weights based on recent performance
        """
        # Simple weight adjustment based on recent accuracy
        # In production, this could use more sophisticated reinforcement learning
        
        tech_accuracy = performance_data.get('technical_accuracy', 0.5)
        ml_accuracy = performance_data.get('ml_accuracy', 0.5)
        sentiment_accuracy = performance_data.get('sentiment_accuracy', 0.5)
        
        total_accuracy = tech_accuracy + ml_accuracy + sentiment_accuracy
        
        if total_accuracy > 0:
            self.weights['technical'] = tech_accuracy / total_accuracy
            self.weights['ml'] = ml_accuracy / total_accuracy
            self.weights['sentiment'] = sentiment_accuracy / total_accuracy
        
        self.logger.info(f"Updated analysis weights: {self.weights}")