"""
Advanced Alert System with multiple notification channels
"""

import smtplib
import requests
from typing import Dict, List, Optional
from email.mime.text import MimeText
from email.mime.multipart import MimeMultipart

from src.core.config import config
from src.utils.logger import setup_logger

class AlertSystem:
    """
    Multi-channel alert system for notifications
    """
    
    def __init__(self):
        self.logger = setup_logger(__name__)
        
        # Notification channels
        self.channels = {
            'console': True,
            'email': False,
            'telegram': False,
            'slack': False,
            'webhook': False
        }
        
        # Channel configurations
        self.email_config = {}
        self.telegram_config = {}
        self.slack_config = {}
        self.webhook_config = {}
        
        self.load_configurations()
    
    def load_configurations(self):
        """Load alert system configurations"""
        try:
            # Email configuration
            self.email_config = {
                'smtp_server': config.get('alerts.email.smtp_server', ''),
                'smtp_port': config.get('alerts.email.smtp_port', 587),
                'username': config.get('alerts.email.username', ''),
                'password': config.get('alerts.email.password', ''),
                'from_address': config.get('alerts.email.from_address', ''),
                'to_addresses': config.get('alerts.email.to_addresses', [])
            }
            
            # Telegram configuration
            self.telegram_config = {
                'bot_token': config.get('alerts.telegram.bot_token', ''),
                'chat_id': config.get('alerts.telegram.chat_id', '')
            }
            
            # Slack configuration
            self.slack_config = {
                'webhook_url': config.get('alerts.slack.webhook_url', '')
            }
            
            # Webhook configuration
            self.webhook_config = {
                'url': config.get('alerts.webhook.url', ''),
                'headers': config.get('alerts.webhook.headers', {})
            }
            
            # Enable channels based on configuration
            self.channels['email'] = bool(self.email_config.get('smtp_server'))
            self.channels['telegram'] = bool(self.telegram_config.get('bot_token'))
            self.channels['slack'] = bool(self.slack_config.get('webhook_url'))
            self.channels['webhook'] = bool(self.webhook_config.get('url'))
            
            self.logger.info(f"Alert system initialized with channels: {[k for k, v in self.channels.items() if v]}")
            
        except Exception as e:
            self.logger.error(f"Alert system configuration failed: {e}")
    
    async def send_alert(self, alert_data: Dict):
        """
        Send alert through all configured channels
        
        Args:
            alert_data: Alert information dictionary
        """
        try:
            # Format message for different channels
            formatted_message = self.format_alert_message(alert_data)
            
            # Send through enabled channels
            if self.channels['console']:
                await self.send_console_alert(alert_data, formatted_message)
            
            if self.channels['email'] and alert_data.get('severity') in ['CRITICAL', 'WARNING']:
                await self.send_email_alert(alert_data, formatted_message)
            
            if self.channels['telegram'] and alert_data.get('severity') in ['CRITICAL', 'WARNING']:
                await self.send_telegram_alert(alert_data, formatted_message)
            
            if self.channels['slack']:
                await self.send_slack_alert(alert_data, formatted_message)
            
            if self.channels['webhook']:
                await self.send_webhook_alert(alert_data, formatted_message)
                
        except Exception as e:
            self.logger.error(f"Alert sending failed: {e}")
    
    def format_alert_message(self, alert_data: Dict) -> str:
        """Format alert message for different channels"""
        try:
            timestamp = alert_data.get('timestamp', '').strftime('%Y-%m-%d %H:%M:%S') if alert_data.get('timestamp') else 'N/A'
            
            message = f"""
🚨 TRADING BOT ALERT 🚨

Type: {alert_data.get('type', 'UNKNOWN')}
Severity: {alert_data.get('severity', 'UNKNOWN')}
Category: {alert_data.get('category', 'UNKNOWN')}
Time: {timestamp}

Message: {alert_data.get('message', 'No message')}

Bot Status: {alert_data.get('bot_status', 'UNKNOWN')}
Portfolio Value: ${alert_data.get('portfolio_value', 0):,.2f}
            """.strip()
            
            return message
            
        except Exception as e:
            self.logger.error(f"Message formatting failed: {e}")
            return alert_data.get('message', 'Alert notification')
    
    async def send_console_alert(self, alert_data: Dict, formatted_message: str):
        """Send alert to console"""
        try:
            if alert_data.get('severity') == 'CRITICAL':
                self.logger.critical(formatted_message)
            elif alert_data.get('severity') == 'WARNING':
                self.logger.warning(formatted_message)
            else:
                self.logger.info(formatted_message)
                
        except Exception as e:
            self.logger.error(f"Console alert failed: {e}")
    
    async def send_email_alert(self, alert_data: Dict, formatted_message: str):
        """Send alert via email"""
        try:
            if not all([self.email_config.get('smtp_server'), 
                       self.email_config.get('username'),
                       self.email_config.get('password')]):
                return
            
            # Create message
            msg = MimeMultipart()
            msg['From'] = self.email_config['from_address']
            msg['To'] = ', '.join(self.email_config['to_addresses'])
            msg['Subject'] = f"Trading Bot Alert - {alert_data.get('type', 'ALERT')}"
            
            # Add message body
            msg.attach(MimeText(formatted_message, 'plain'))
            
            # Send email
            with smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port']) as server:
                server.starttls()
                server.login(self.email_config['username'], self.email_config['password'])
                server.send_message(msg)
            
            self.logger.info("Email alert sent successfully")
            
        except Exception as e:
            self.logger.error(f"Email alert failed: {e}")
    
    async def send_telegram_alert(self, alert_data: Dict, formatted_message: str):
        """Send alert via Telegram"""
        try:
            if not all([self.telegram_config.get('bot_token'), 
                       self.telegram_config.get('chat_id')]):
                return
            
            url = f"https://api.telegram.org/bot{self.telegram_config['bot_token']}/sendMessage"
            
            payload = {
                'chat_id': self.telegram_config['chat_id'],
                'text': formatted_message,
                'parse_mode': 'HTML'
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                self.logger.info("Telegram alert sent successfully")
            else:
                self.logger.error(f"Telegram alert failed: {response.status_code} - {response.text}")
                
        except Exception as e:
            self.logger.error(f"Telegram alert failed: {e}")
    
    async def send_slack_alert(self, alert_data: Dict, formatted_message: str):
        """Send alert via Slack"""
        try:
            if not self.slack_config.get('webhook_url'):
                return
            
            # Format Slack message
            slack_message = {
                'text': formatted_message,
                'username': 'Trading Bot',
                'icon_emoji': ':robot_face:',
                'attachments': [
                    {
                        'color': 'danger' if alert_data.get('severity') == 'CRITICAL' else 'warning',
                        'fields': [
                            {
                                'title': 'Alert Type',
                                'value': alert_data.get('type', 'UNKNOWN'),
                                'short': True
                            },
                            {
                                'title': 'Severity',
                                'value': alert_data.get('severity', 'UNKNOWN'),
                                'short': True
                            }
                        ]
                    }
                ]
            }
            
            response = requests.post(
                self.slack_config['webhook_url'],
                json=slack_message,
                timeout=10
            )
            
            if response.status_code == 200:
                self.logger.info("Slack alert sent successfully")
            else:
                self.logger.error(f"Slack alert failed: {response.status_code} - {response.text}")
                
        except Exception as e:
            self.logger.error(f"Slack alert failed: {e}")
    
    async def send_webhook_alert(self, alert_data: Dict, formatted_message: str):
        """Send alert via webhook"""
        try:
            if not self.webhook_config.get('url'):
                return
            
            webhook_data = {
                'alert': alert_data,
                'formatted_message': formatted_message,
                'timestamp': alert_data.get('timestamp').isoformat() if alert_data.get('timestamp') else None
            }
            
            response = requests.post(
                self.webhook_config['url'],
                json=webhook_data,
                headers=self.webhook_config.get('headers', {}),
                timeout=10
            )
            
            if response.status_code in [200, 201, 204]:
                self.logger.info("Webhook alert sent successfully")
            else:
                self.logger.error(f"Webhook alert failed: {response.status_code} - {response.text}")
                
        except Exception as e:
            self.logger.error(f"Webhook alert failed: {e}")
    
    async def test_connections(self) -> Dict:
        """Test all alert channel connections"""
        test_results = {}
        
        try:
            # Test email
            if self.channels['email']:
                try:
                    with smtplib.SMTP(self.email_config['smtp_server'], self.email_config['smtp_port']) as server:
                        server.starttls()
                        server.login(self.email_config['username'], self.email_config['password'])
                    test_results['email'] = {'success': True, 'message': 'Connection successful'}
                except Exception as e:
                    test_results['email'] = {'success': False, 'message': str(e)}
            
            # Test Telegram
            if self.channels['telegram']:
                try:
                    url = f"https://api.telegram.org/bot{self.telegram_config['bot_token']}/getMe"
                    response = requests.get(url, timeout=10)
                    if response.status_code == 200:
                        test_results['telegram'] = {'success': True, 'message': 'Connection successful'}
                    else:
                        test_results['telegram'] = {'success': False, 'message': f"API error: {response.status_code}"}
                except Exception as e:
                    test_results['telegram'] = {'success': False, 'message': str(e)}
            
            # Test Slack
            if self.channels['slack']:
                try:
                    response = requests.post(
                        self.slack_config['webhook_url'],
                        json={'text': 'Connection test'},
                        timeout=10
                    )
                    if response.status_code == 200:
                        test_results['slack'] = {'success': True, 'message': 'Connection successful'}
                    else:
                        test_results['slack'] = {'success': False, 'message': f"API error: {response.status_code}"}
                except Exception as e:
                    test_results['slack'] = {'success': False, 'message': str(e)}
            
            # Test Webhook
            if self.channels['webhook']:
                try:
                    response = requests.post(
                        self.webhook_config['url'],
                        json={'test': True},
                        headers=self.webhook_config.get('headers', {}),
                        timeout=10
                    )
                    if response.status_code in [200, 201, 204]:
                        test_results['webhook'] = {'success': True, 'message': 'Connection successful'}
                    else:
                        test_results['webhook'] = {'success': False, 'message': f"API error: {response.status_code}"}
                except Exception as e:
                    test_results['webhook'] = {'success': False, 'message': str(e)}
            
            return test_results
            
        except Exception as e:
            self.logger.error(f"Connection testing failed: {e}")
            return {'error': str(e)}