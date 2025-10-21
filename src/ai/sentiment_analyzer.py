"""
Market Sentiment Analyzer
"""

import aiohttp
import asyncio
from typing import Dict, List
import re
from textblob import TextBlob
import numpy as np

from src.utils.logger import setup_logger

class SentimentAnalyzer:
    """
    Analyze market sentiment from various sources
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        self.session = None
        
    async def initialize(self):
        """Initialize sentiment analyzer"""
        self.session = aiohttp.ClientSession()
        self.logger.info("Sentiment Analyzer initialized")
    
    async def analyze_sentiment(self, market_data: Dict) -> Dict:
        """
        Analyze market sentiment from multiple sources
        
        Args:
            market_data: Market data dictionary
            
        Returns:
            Sentiment analysis results
        """
        try:
            sentiment_sources = {}
            
            # Analyze from multiple sources
            twitter_sentiment = await self.analyze_twitter_sentiment(market_data.get('symbol', 'ETH'))
            news_sentiment = await self.analyze_news_sentiment(market_data.get('symbol', 'ETH'))
            social_sentiment = await self.analyze_social_sentiment(market_data.get('symbol', 'ETH'))
            
            # Combine sentiments
            combined_sentiment = await self.combine_sentiments([
                twitter_sentiment,
                news_sentiment, 
                social_sentiment
            ])
            
            return {
                'sentiment': combined_sentiment['overall_sentiment'],
                'score': combined_sentiment['sentiment_score'],
                'confidence': combined_sentiment['confidence'],
                'sources': {
                    'twitter': twitter_sentiment,
                    'news': news_sentiment,
                    'social': social_sentiment
                }
            }
            
        except Exception as e:
            self.logger.error(f"Sentiment analysis error: {e}")
            return self.get_default_sentiment()
    
    async def analyze_twitter_sentiment(self, symbol: str) -> Dict:
        """Analyze sentiment from Twitter (simulated)"""
        try:
            # In production, this would use Twitter API
            # For now, simulate with mock data
            mock_tweets = [
                f"${symbol} looking bullish today! Great buying opportunity.",
                f"Concerned about ${symbol} short-term volatility.",
                f"${symbol} breaking out of resistance levels!",
                f"Market sentiment for ${symbol} seems mixed currently.",
                f"Bullish on ${symbol} long-term prospects."
            ]
            
            sentiments = []
            for tweet in mock_tweets:
                analysis = TextBlob(tweet)
                sentiments.append(analysis.sentiment.polarity)
            
            avg_sentiment = np.mean(sentiments) if sentiments else 0
            sentiment_category = self.score_to_sentiment(avg_sentiment)
            
            return {
                'source': 'twitter',
                'score': avg_sentiment,
                'sentiment': sentiment_category,
                'sample_size': len(mock_tweets),
                'confidence': min(len(mock_tweets) / 10, 1.0)  # Based on sample size
            }
            
        except Exception as e:
            self.logger.warning(f"Twitter sentiment analysis failed: {e}")
            return {'source': 'twitter', 'score': 0, 'sentiment': 'NEUTRAL', 'confidence': 0}
    
    async def analyze_news_sentiment(self, symbol: str) -> Dict:
        """Analyze sentiment from news sources (simulated)"""
        try:
            # Simulate news sentiment analysis
            mock_news = [
                f"Positive developments for {symbol} as adoption increases.",
                f"Regulatory concerns weigh on {symbol} market.",
                f"Technical analysis shows {symbol} in accumulation phase.",
                f"Market analysts divided on {symbol} short-term outlook."
            ]
            
            sentiments = []
            for news in mock_news:
                analysis = TextBlob(news)
                sentiments.append(analysis.sentiment.polarity)
            
            avg_sentiment = np.mean(sentiments) if sentiments else 0
            sentiment_category = self.score_to_sentiment(avg_sentiment)
            
            return {
                'source': 'news',
                'score': avg_sentiment,
                'sentiment': sentiment_category,
                'sample_size': len(mock_news),
                'confidence': 0.7  # News typically has higher confidence
            }
            
        except Exception as e:
            self.logger.warning(f"News sentiment analysis failed: {e}")
            return {'source': 'news', 'score': 0, 'sentiment': 'NEUTRAL', 'confidence': 0}
    
    async def analyze_social_sentiment(self, symbol: str) -> Dict:
        """Analyze sentiment from social media (simulated)"""
        try:
            # Simulate social media sentiment from Reddit, Discord, etc.
            mock_social = [
                f"🚀 ${symbol} to the moon!",
                f"Be careful with ${symbol} right now.",
                f"Strong community support for ${symbol}",
                f"${symbol} facing some headwinds",
                f"Bullish formation on ${symbol} chart"
            ]
            
            sentiments = []
            for post in mock_social:
                # Clean social media text
                clean_post = re.sub(r'[^\w\s]', '', post)
                analysis = TextBlob(clean_post)
                sentiments.append(analysis.sentiment.polarity)
            
            avg_sentiment = np.mean(sentiments) if sentiments else 0
            sentiment_category = self.score_to_sentiment(avg_sentiment)
            
            return {
                'source': 'social',
                'score': avg_sentiment,
                'sentiment': sentiment_category,
                'sample_size': len(mock_social),
                'confidence': 0.6
            }
            
        except Exception as e:
            self.logger.warning(f"Social sentiment analysis failed: {e}")
            return {'source': 'social', 'score': 0, 'sentiment': 'NEUTRAL', 'confidence': 0}
    
    async def combine_sentiments(self, sentiment_sources: List[Dict]) -> Dict:
        """Combine sentiments from multiple sources"""
        try:
            if not sentiment_sources:
                return {'overall_sentiment': 'NEUTRAL', 'sentiment_score': 0, 'confidence': 0}
            
            weighted_score = 0
            total_confidence = 0
            
            for source in sentiment_sources:
                weight = source.get('confidence', 0)
                weighted_score += source.get('score', 0) * weight
                total_confidence += weight
            
            if total_confidence > 0:
                overall_score = weighted_score / total_confidence
            else:
                overall_score = 0
            
            overall_sentiment = self.score_to_sentiment(overall_score)
            overall_confidence = min(total_confidence / len(sentiment_sources), 1.0)
            
            return {
                'overall_sentiment': overall_sentiment,
                'sentiment_score': overall_score,
                'confidence': overall_confidence,
                'sources_count': len(sentiment_sources)
            }
            
        except Exception as e:
            self.logger.error(f"Sentiment combination error: {e}")
            return {'overall_sentiment': 'NEUTRAL', 'sentiment_score': 0, 'confidence': 0}
    
    def score_to_sentiment(self, score: float) -> str:
        """Convert numerical score to sentiment category"""
        if score >= 0.3:
            return 'VERY_BULLISH'
        elif score >= 0.1:
            return 'BULLISH'
        elif score <= -0.3:
            return 'VERY_BEARISH'
        elif score <= -0.1:
            return 'BEARISH'
        else:
            return 'NEUTRAL'
    
    async def get_fear_greed_index(self) -> Dict:
        """Get Crypto Fear & Greed Index (simulated)"""
        # In production, this would fetch from alternative.me/crypto/fear-and-greed-index/
        import random
        
        return {
            'value': random.randint(25, 75),  # Simulated value
            'sentiment': random.choice(['Extreme Fear', 'Fear', 'Neutral', 'Greed', 'Extreme Greed']),
            'last_updated': '2024-01-01',  # Simulated
            'source': 'simulated'
        }
    
    def get_default_sentiment(self) -> Dict:
        """Return default sentiment when analysis fails"""
        return {
            'sentiment': 'NEUTRAL',
            'score': 0,
            'confidence': 0,
            'sources': {}
        }
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.session:
            await self.session.close()