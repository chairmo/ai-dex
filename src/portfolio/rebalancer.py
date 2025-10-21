"""
Portfolio Rebalancing System
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta
import numpy as np

from src.core.constants import TradingAction
from src.utils.logger import setup_logger

class PortfolioRebalancer:
    """
    Automated portfolio rebalancing system
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Rebalancing parameters
        self.target_allocations = {}
        self.rebalance_threshold = 0.05  # 5% threshold
        self.min_rebalance_interval = timedelta(days=7)  # Weekly minimum
        self.last_rebalance = None
        
    async def set_target_allocations(self, allocations: Dict):
        """
        Set target portfolio allocations
        
        Args:
            allocations: Dictionary of symbol -> target percentage
        """
        try:
            total_allocation = sum(allocations.values())
            
            if abs(total_allocation - 1.0) > 0.01:  # Allow 1% tolerance
                self.logger.warning(f"Target allocations sum to {total_allocation:.3f}, normalizing to 1.0")
                # Normalize allocations
                self.target_allocations = {k: v/total_allocation for k, v in allocations.items()}
            else:
                self.target_allocations = allocations.copy()
            
            self.logger.info(f"Target allocations set: {self.target_allocations}")
            
        except Exception as e:
            self.logger.error(f"Target allocation setting failed: {e}")
            raise
    
    async def check_rebalance_required(self, current_allocations: Dict, 
                                     portfolio_value: float) -> Dict:
        """
        Check if rebalancing is required
        
        Args:
            current_allocations: Current portfolio allocations
            portfolio_value: Total portfolio value
            
        Returns:
            Rebalancing recommendations
        """
        try:
            if not self.target_allocations:
                return {'rebalance_required': False, 'reason': 'No target allocations set'}
            
            # Check minimum time interval
            if self.last_rebalance and (datetime.now() - self.last_rebalance) < self.min_rebalance_interval:
                return {'rebalance_required': False, 'reason': 'Minimum rebalance interval not met'}
            
            rebalance_actions = []
            total_deviation = 0.0
            
            # Check each asset
            for symbol, target_pct in self.target_allocations.items():
                current_pct = current_allocations.get(symbol, {}).get('percentage', 0) / 100  # Convert to decimal
                
                deviation = abs(current_pct - target_pct)
                total_deviation += deviation
                
                if deviation > self.rebalance_threshold:
                    current_value = current_allocations.get(symbol, {}).get('value', 0)
                    target_value = portfolio_value * target_pct
                    value_difference = target_value - current_value
                    
                    if value_difference > 0:
                        action = TradingAction.BUY
                    else:
                        action = TradingAction.SELL
                    
                    rebalance_actions.append({
                        'symbol': symbol,
                        'action': action,
                        'current_allocation': current_pct * 100,
                        'target_allocation': target_pct * 100,
                        'deviation': deviation * 100,
                        'value_difference': abs(value_difference),
                        'quantity': abs(value_difference) / current_allocations.get(symbol, {}).get('current_price', 1)
                    })
            
            # Check cash allocation
            cash_pct = current_allocations.get('CASH', {}).get('percentage', 0) / 100
            cash_target = 1.0 - sum(self.target_allocations.values())  # Remaining for cash
            
            if abs(cash_pct - cash_target) > self.rebalance_threshold:
                total_deviation += abs(cash_pct - cash_target)
                # Cash rebalancing would be handled separately
            
            rebalance_required = len(rebalance_actions) > 0 and total_deviation > 0.1  # 10% total deviation
            
            return {
                'rebalance_required': rebalance_required,
                'total_deviation_percent': total_deviation * 100,
                'actions': rebalance_actions,
                'reason': f"Total deviation {total_deviation*100:.1f}% exceeds threshold" if rebalance_required else "Within tolerance"
            }
            
        except Exception as e:
            self.logger.error(f"Rebalance check failed: {e}")
            return {'rebalance_required': False, 'reason': f'Error: {str(e)}'}
    
    async def generate_rebalance_plan(self, current_allocations: Dict,
                                    portfolio_value: float) -> Dict:
        """
        Generate detailed rebalancing plan
        
        Args:
            current_allocations: Current portfolio allocations
            portfolio_value: Total portfolio value
            
        Returns:
            Comprehensive rebalancing plan
        """
        try:
            check_result = await self.check_rebalance_required(current_allocations, portfolio_value)
            
            if not check_result['rebalance_required']:
                return {
                    'rebalance_required': False,
                    'reason': check_result['reason'],
                    'plan': {}
                }
            
            plan = {
                'timestamp': datetime.now(),
                'current_portfolio_value': portfolio_value,
                'target_allocations': self.target_allocations,
                'rebalance_actions': [],
                'estimated_cash_impact': 0,
                'estimated_fees': 0
            }
            
            total_buy_value = 0
            total_sell_value = 0
            
            for action in check_result['actions']:
                symbol = action['symbol']
                current_price = current_allocations.get(symbol, {}).get('current_price', 1)
                
                rebalance_action = {
                    'symbol': symbol,
                    'action': action['action'],
                    'current_allocation_percent': action['current_allocation'],
                    'target_allocation_percent': action['target_allocation'],
                    'deviation_percent': action['deviation'],
                    'target_value': portfolio_value * (action['target_allocation'] / 100),
                    'current_value': action['current_allocation'] / 100 * portfolio_value,
                    'value_difference': action['value_difference'],
                    'estimated_quantity': action['quantity'],
                    'current_price': current_price
                }
                
                # Estimate fees (0.3% for DEX trades)
                fees = action['value_difference'] * 0.003
                rebalance_action['estimated_fees'] = fees
                plan['estimated_fees'] += fees
                
                if action['action'] == TradingAction.BUY:
                    total_buy_value += action['value_difference']
                else:
                    total_sell_value += action['value_difference']
                
                plan['rebalance_actions'].append(rebalance_action)
            
            # Cash impact
            plan['estimated_cash_impact'] = total_sell_value - total_buy_value - plan['estimated_fees']
            
            # Risk assessment
            plan['risk_assessment'] = await self.assess_rebalance_risk(plan, current_allocations)
            
            # Execution priority
            plan['execution_priority'] = await self.prioritize_rebalance_actions(plan['rebalance_actions'])
            
            return {
                'rebalance_required': True,
                'reason': check_result['reason'],
                'plan': plan
            }
            
        except Exception as e:
            self.logger.error(f"Rebalance plan generation failed: {e}")
            return {'rebalance_required': False, 'reason': f'Error: {str(e)}', 'plan': {}}
    
    async def assess_rebalance_risk(self, rebalance_plan: Dict, 
                                  current_allocations: Dict) -> Dict:
        """Assess risks associated with rebalancing"""
        try:
            risks = []
            
            # Market impact risk
            total_trade_value = sum(action['value_difference'] for action in rebalance_plan['rebalance_actions'])
            portfolio_value = rebalance_plan['current_portfolio_value']
            
            if total_trade_value > portfolio_value * 0.1:  # More than 10% of portfolio
                risks.append({
                    'type': 'MARKET_IMPACT',
                    'severity': 'HIGH',
                    'description': f'Large rebalance ({total_trade_value/portfolio_value*100:.1f}% of portfolio) may impact prices'
                })
            
            # Liquidity risk
            for action in rebalance_plan['rebalance_actions']:
                if action['value_difference'] > 10000:  # Arbitrary threshold
                    risks.append({
                        'type': 'LIQUIDITY',
                        'severity': 'MEDIUM',
                        'description': f'Large {action["action"].value} order for {action["symbol"]} may face liquidity issues'
                    })
            
            # Timing risk
            if len(rebalance_plan['rebalance_actions']) > 5:
                risks.append({
                    'type': 'TIMING',
                    'severity': 'MEDIUM',
                    'description': 'Multiple rebalance actions may lead to execution timing issues'
                })
            
            # Cash balance risk
            cash_impact = rebalance_plan['estimated_cash_impact']
            if cash_impact < -portfolio_value * 0.05:  # More than 5% cash outflow
                risks.append({
                    'type': 'CASH_FLOW',
                    'severity': 'HIGH',
                    'description': f'Significant cash outflow (${abs(cash_impact):.2f}) required'
                })
            
            return {
                'identified_risks': risks,
                'overall_risk_level': 'HIGH' if any(r['severity'] == 'HIGH' for r in risks) else 
                                    'MEDIUM' if any(r['severity'] == 'MEDIUM' for r in risks) else 'LOW',
                'risk_mitigation': await self.suggest_risk_mitigation(risks)
            }
            
        except Exception as e:
            self.logger.warning(f"Rebalance risk assessment failed: {e}")
            return {'identified_risks': [], 'overall_risk_level': 'UNKNOWN', 'risk_mitigation': []}
    
    async def suggest_risk_mitigation(self, risks: List[Dict]) -> List[Dict]:
        """Suggest risk mitigation strategies"""
        mitigations = []
        
        for risk in risks:
            if risk['type'] == 'MARKET_IMPACT':
                mitigations.append({
                    'risk_type': 'MARKET_IMPACT',
                    'strategy': 'EXECUTE_IN_SMALL_CHUNKS',
                    'description': 'Execute large rebalances in smaller chunks over time'
                })
            elif risk['type'] == 'LIQUIDITY':
                mitigations.append({
                    'risk_type': 'LIQUIDITY',
                    'strategy': 'USE_LIMIT_ORDERS',
                    'description': 'Use limit orders and multiple DEXs for better execution'
                })
            elif risk['type'] == 'TIMING':
                mitigations.append({
                    'risk_type': 'TIMING',
                    'strategy': 'STAGGER_EXECUTION',
                    'description': 'Stagger execution across different time periods'
                })
            elif risk['type'] == 'CASH_FLOW':
                mitigations.append({
                    'risk_type': 'CASH_FLOW',
                    'strategy': 'ADJUST_REBALANCE_SIZE',
                    'description': 'Reduce rebalance size or prioritize sells over buys'
                })
        
        return mitigations
    
    async def prioritize_rebalance_actions(self, actions: List[Dict]) -> List[Dict]:
        """Prioritize rebalance actions for execution"""
        try:
            prioritized_actions = []
            
            for action in actions:
                # Calculate priority score
                priority_score = 0
                
                # Higher deviation = higher priority
                priority_score += action['deviation_percent'] * 2
                
                # Larger trades = higher priority (but with caution)
                trade_size_ratio = action['value_difference'] / action['current_value'] if action['current_value'] > 0 else 0
                priority_score += min(trade_size_ratio * 100, 50)  # Cap at 50
                
                # Sells typically have higher priority (raise cash first)
                if action['action'] == TradingAction.SELL:
                    priority_score += 20
                
                action['priority_score'] = priority_score
                prioritized_actions.append(action)
            
            # Sort by priority score (descending)
            prioritized_actions.sort(key=lambda x: x['priority_score'], reverse=True)
            
            # Assign execution order
            for i, action in enumerate(prioritized_actions):
                action['execution_order'] = i + 1
            
            return prioritized_actions
            
        except Exception as e:
            self.logger.warning(f"Action prioritization failed: {e}")
            return actions
    
    async def execute_rebalance(self, rebalance_plan: Dict, 
                              portfolio_manager) -> Dict:
        """
        Execute rebalancing plan
        
        Args:
            rebalance_plan: Generated rebalancing plan
            portfolio_manager: Portfolio manager instance
            
        Returns:
            Execution results
        """
        try:
            if not rebalance_plan.get('rebalance_required', False):
                return {'success': False, 'reason': 'Rebalancing not required'}
            
            execution_results = {
                'timestamp': datetime.now(),
                'total_actions': len(rebalance_plan['plan']['rebalance_actions']),
                'completed_actions': 0,
                'failed_actions': 0,
                'actions_details': [],
                'total_fees': 0,
                'cash_impact': 0
            }
            
            # Execute in priority order
            for action in rebalance_plan['plan']['rebalance_actions']:
                try:
                    # Simulate trade execution
                    # In production, this would call the actual trading system
                    trade_result = await self.simulate_rebalance_trade(action, portfolio_manager)
                    
                    if trade_result['success']:
                        execution_results['completed_actions'] += 1
                        execution_results['total_fees'] += trade_result['fees']
                        execution_results['cash_impact'] += trade_result['cash_impact']
                    else:
                        execution_results['failed_actions'] += 1
                    
                    execution_results['actions_details'].append(trade_result)
                    
                except Exception as e:
                    self.logger.error(f"Rebalance action failed for {action['symbol']}: {e}")
                    execution_results['failed_actions'] += 1
                    execution_results['actions_details'].append({
                        'symbol': action['symbol'],
                        'success': False,
                        'error': str(e)
                    })
            
            # Update last rebalance time
            self.last_rebalance = datetime.now()
            
            execution_results['success'] = execution_results['completed_actions'] > 0
            execution_results['completion_rate'] = (execution_results['completed_actions'] / execution_results['total_actions']) * 100
            
            self.logger.info(
                f"Rebalancing completed: {execution_results['completed_actions']}/"
                f"{execution_results['total_actions']} actions, "
                f"Fees: ${execution_results['total_fees']:.2f}"
            )
            
            return execution_results
            
        except Exception as e:
            self.logger.error(f"Rebalance execution failed: {e}")
            return {'success': False, 'reason': str(e)}
    
    async def simulate_rebalance_trade(self, action: Dict, portfolio_manager) -> Dict:
        """Simulate rebalance trade execution"""
        try:
            # This would be replaced with actual DEX trading in production
            symbol = action['symbol']
            quantity = action['estimated_quantity']
            price = action['current_price']
            fees = action['estimated_fees']
            
            # Simulate trade execution
            trade_result = {
                'symbol': symbol,
                'action': action['action'].value,
                'quantity': quantity,
                'price': price,
                'fees': fees,
                'value': quantity * price,
                'cash_impact': -quantity * price - fees if action['action'] == TradingAction.BUY else quantity * price - fees,
                'success': True,
                'timestamp': datetime.now()
            }
            
            return trade_result
            
        except Exception as e:
            self.logger.error(f"Rebalance trade simulation failed: {e}")
            return {'success': False, 'error': str(e)}
    
    async def get_rebalance_history(self) -> List[Dict]:
        """Get rebalancing history"""
        # This would track actual rebalancing events
        return []