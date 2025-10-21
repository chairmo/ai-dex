"""
Strategy Runner for managing multiple trading strategies
"""

import asyncio
from typing import Dict, List, Optional
from datetime import datetime

from src.core.constants import TradingAction
from src.utils.logger import setup_logger
from .base_strategy import BaseStrategy

class StrategyRunner:
    """
    Manages and runs multiple trading strategies
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Strategy management
        self.strategies = {}
        self.active_strategies = {}
        self.strategy_weights = {}
        self.strategy_performance = {}
        
        # Signal aggregation
        self.signal_history = []
        self.consensus_threshold = 0.6  # 60% agreement needed
        
    async def register_strategy(self, strategy: BaseStrategy, weight: float = 1.0):
        """
        Register a trading strategy
        
        Args:
            strategy: Strategy instance to register
            weight: Strategy weight for signal aggregation
        """
        try:
            strategy_name = strategy.name
            
            if strategy_name in self.strategies:
                self.logger.warning(f"Strategy {strategy_name} already registered, updating")
            
            self.strategies[strategy_name] = strategy
            self.strategy_weights[strategy_name] = weight
            self.strategy_performance[strategy_name] = {
                'signals_generated': 0,
                'profitable_signals': 0,
                'total_pnl': 0,
                'last_signal_time': None
            }
            
            self.logger.info(f"Strategy {strategy_name} registered with weight {weight}")
            
        except Exception as e:
            self.logger.error(f"Strategy registration failed: {e}")
            raise
    
    async def unregister_strategy(self, strategy_name: str):
        """
        Unregister a trading strategy
        
        Args:
            strategy_name: Name of strategy to unregister
        """
        try:
            if strategy_name in self.strategies:
                del self.strategies[strategy_name]
                del self.strategy_weights[strategy_name]
                del self.strategy_performance[strategy_name]
                
                if strategy_name in self.active_strategies:
                    del self.active_strategies[strategy_name]
                
                self.logger.info(f"Strategy {strategy_name} unregistered")
            else:
                self.logger.warning(f"Strategy {strategy_name} not found")
                
        except Exception as e:
            self.logger.error(f"Strategy unregistration failed: {e}")
    
    async def enable_strategy(self, strategy_name: str):
        """
        Enable a strategy
        
        Args:
            strategy_name: Name of strategy to enable
        """
        try:
            if strategy_name in self.strategies:
                await self.strategies[strategy_name].enable()
                self.active_strategies[strategy_name] = self.strategies[strategy_name]
                self.logger.info(f"Strategy {strategy_name} enabled")
            else:
                self.logger.warning(f"Strategy {strategy_name} not found")
                
        except Exception as e:
            self.logger.error(f"Strategy enable failed: {e}")
    
    async def disable_strategy(self, strategy_name: str):
        """
        Disable a strategy
        
        Args:
            strategy_name: Name of strategy to disable
        """
        try:
            if strategy_name in self.active_strategies:
                await self.strategies[strategy_name].disable()
                del self.active_strategies[strategy_name]
                self.logger.info(f"Strategy {strategy_name} disabled")
            else:
                self.logger.warning(f"Strategy {strategy_name} not found or already disabled")
                
        except Exception as e:
            self.logger.error(f"Strategy disable failed: {e}")
    
    async def generate_consensus_signal(self, market_data: Dict) -> Dict:
        """
        Generate consensus signal from all active strategies
        
        Args:
            market_data: Market data for signal generation
            
        Returns:
            Consensus trading signal
        """
        try:
            if not self.active_strategies:
                self.logger.warning("No active strategies available")
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Generate signals from all active strategies
            strategy_signals = []
            
            for strategy_name, strategy in self.active_strategies.items():
                try:
                    signal = await strategy.generate_signal(market_data)
                    
                    if signal and await strategy.validate_signal(signal):
                        strategy_signals.append({
                            'strategy': strategy_name,
                            'signal': signal,
                            'weight': self.strategy_weights.get(strategy_name, 1.0)
                        })
                        
                        # Update strategy performance tracking
                        self.strategy_performance[strategy_name]['signals_generated'] += 1
                        self.strategy_performance[strategy_name]['last_signal_time'] = datetime.now()
                        
                except Exception as e:
                    self.logger.error(f"Signal generation failed for {strategy_name}: {e}")
            
            if not strategy_signals:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Aggregate signals
            consensus_signal = await self.aggregate_signals(strategy_signals, market_data)
            
            # Store signal history
            self.signal_history.append({
                'timestamp': datetime.now(),
                'strategy_signals': strategy_signals,
                'consensus_signal': consensus_signal,
                'market_data': market_data
            })
            
            # Keep only recent history
            if len(self.signal_history) > 1000:
                self.signal_history = self.signal_history[-1000:]
            
            return consensus_signal
            
        except Exception as e:
            self.logger.error(f"Consensus signal generation failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    async def aggregate_signals(self, strategy_signals: List[Dict], market_data: Dict) -> Dict:
        """
        Aggregate signals from multiple strategies
        
        Args:
            strategy_signals: List of strategy signals
            market_data: Market data for context
            
        Returns:
            Aggregated consensus signal
        """
        try:
            # Calculate weighted votes for each action
            action_votes = {
                TradingAction.BUY: 0,
                TradingAction.SELL: 0,
                TradingAction.HOLD: 0
            }
            
            total_weight = 0
            total_confidence = 0
            
            for signal_data in strategy_signals:
                signal = signal_data['signal']
                weight = signal_data['weight']
                confidence = signal.get('confidence', 0)
                
                action = signal['action']
                if action in action_votes:
                    action_votes[action] += weight * confidence
                    total_weight += weight
                    total_confidence += confidence
            
            if total_weight == 0:
                return {'action': TradingAction.HOLD, 'confidence': 0}
            
            # Normalize votes
            for action in action_votes:
                action_votes[action] /= total_weight
            
            # Find winning action
            winning_action = max(action_votes.items(), key=lambda x: x[1])
            winning_action_type, winning_score = winning_action
            
            # Calculate consensus confidence
            consensus_confidence = winning_score
            
            # Apply consensus threshold
            if winning_score < self.consensus_threshold:
                winning_action_type = TradingAction.HOLD
                consensus_confidence = 0.1
            
            # Calculate average signal strength
            strengths = [s['signal'].get('strength') for s in strategy_signals 
                        if s['signal'].get('strength') and s['signal']['action'] == winning_action_type]
            
            avg_strength = self.calculate_average_strength(strengths) if strengths else None
            
            return {
                'action': winning_action_type,
                'confidence': consensus_confidence,
                'strength': avg_strength,
                'symbol': market_data.get('symbol', 'UNKNOWN'),
                'strategy_count': len(strategy_signals),
                'winning_score': winning_score,
                'action_votes': action_votes,
                'timestamp': datetime.now(),
                'strategy_details': [
                    {
                        'strategy': s['strategy'],
                        'action': s['signal']['action'],
                        'confidence': s['signal'].get('confidence', 0),
                        'strength': s['signal'].get('strength')
                    }
                    for s in strategy_signals
                ]
            }
            
        except Exception as e:
            self.logger.error(f"Signal aggregation failed: {e}")
            return {'action': TradingAction.HOLD, 'confidence': 0}
    
    def calculate_average_strength(self, strengths: List) -> Optional:
        """
        Calculate average signal strength from multiple strategies
        """
        try:
            if not strengths:
                return None
            
            # Convert strengths to numerical values for averaging
            strength_values = []
            for strength in strengths:
                if hasattr(strength, 'value'):
                    # It's an enum, get numerical value
                    strength_values.append(strength.value)
                else:
                    # Assume it's already numerical
                    strength_values.append(strength)
            
            avg_value = sum(strength_values) / len(strength_values)
            
            # Convert back to strength category (simplified)
            if avg_value >= 4:
                from src.core.constants import SignalStrength
                return SignalStrength.VERY_STRONG
            elif avg_value >= 3:
                from src.core.constants import SignalStrength
                return SignalStrength.STRONG
            elif avg_value >= 2:
                from src.core.constants import SignalStrength
                return SignalStrength.NEUTRAL
            else:
                from src.core.constants import SignalStrength
                return SignalStrength.WEAK
                
        except Exception as e:
            self.logger.error(f"Strength calculation failed: {e}")
            return None
    
    async def update_strategy_weights(self, performance_data: Dict):
        """
        Update strategy weights based on performance
        
        Args:
            performance_data: Performance data for weight adjustment
        """
        try:
            for strategy_name, performance in performance_data.items():
                if strategy_name in self.strategy_weights:
                    # Simple weight adjustment based on performance
                    win_rate = performance.get('win_rate', 0.5)
                    sharpe_ratio = performance.get('sharpe_ratio', 0)
                    
                    # Calculate new weight (simplified)
                    new_weight = 1.0 + (win_rate - 0.5) * 2 + sharpe_ratio * 0.5
                    new_weight = max(0.1, min(new_weight, 3.0))  # Clamp between 0.1 and 3.0
                    
                    self.strategy_weights[strategy_name] = new_weight
                    self.logger.info(f"Updated {strategy_name} weight to {new_weight:.2f}")
                    
        except Exception as e:
            self.logger.error(f"Strategy weight update failed: {e}")
    
    async def get_strategy_status(self) -> Dict:
        """
        Get status of all strategies
        
        Returns:
            Strategy status information
        """
        try:
            status = {
                'total_strategies': len(self.strategies),
                'active_strategies': len(self.active_strategies),
                'strategy_details': {},
                'performance_summary': self.strategy_performance
            }
            
            for strategy_name, strategy in self.strategies.items():
                strategy_status = await strategy.get_strategy_status()
                status['strategy_details'][strategy_name] = {
                    'is_active': strategy_name in self.active_strategies,
                    'weight': self.strategy_weights.get(strategy_name, 1.0),
                    'status': strategy_status
                }
            
            return status
            
        except Exception as e:
            self.logger.error(f"Strategy status retrieval failed: {e}")
            return {}
    
    async def cleanup(self):
        """Cleanup all strategies"""
        try:
            for strategy_name, strategy in self.strategies.items():
                await strategy.cleanup()
            
            self.logger.info("All strategies cleaned up")
            
        except Exception as e:
            self.logger.error(f"Strategy cleanup failed: {e}")