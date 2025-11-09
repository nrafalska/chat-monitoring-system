import httpx
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from app.core.config import get_settings
from app.schemas.schemas import MessageCreate, AttachmentSchema

logger = logging.getLogger(__name__)
settings = get_settings()


class FacebookIntegration:
    """Facebook Messenger and Instagram integration via Meta Graph API."""
    
    def __init__(self, access_token: str, page_id: Optional[str] = None):
        self.access_token = access_token
        self.page_id = page_id
        self.base_url = "https://graph.facebook.com/v18.0"
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def subscribe_webhook(self, page_id: str, fields: List[str] = None) -> Dict[str, Any]:
        """Subscribe page to webhook events."""
        if fields is None:
            fields = ["messages", "messaging_postbacks", "messaging_optins"]
        
        url = f"{self.base_url}/{page_id}/subscribed_apps"
        params = {
            "access_token": self.access_token,
            "subscribed_fields": ",".join(fields),
        }
        
        response = await self.client.post(url, params=params)
        response.raise_for_status()
        return response.json()
    
    async def send_message(
        self,
        recipient_id: str,
        message_text: str,
        messaging_type: str = "RESPONSE"
    ) -> Dict[str, Any]:
        """Send a message via Facebook Messenger."""
        url = f"{self.base_url}/me/messages"
        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": message_text},
            "messaging_type": messaging_type,
        }
        params = {"access_token": self.access_token}
        
        response = await self.client.post(url, json=payload, params=params)
        response.raise_for_status()
        return response.json()
    
    async def get_user_profile(self, user_id: str) -> Dict[str, Any]:
        """Get user profile information."""
        url = f"{self.base_url}/{user_id}"
        params = {
            "fields": "first_name,last_name,profile_pic",
            "access_token": self.access_token,
        }
        
        response = await self.client.get(url, params=params)
        response.raise_for_status()
        return response.json()
    
    def normalize_message(self, webhook_entry: Dict[str, Any], channel_id: str) -> List[MessageCreate]:
        """Convert Facebook webhook entry to normalized messages."""
        messages = []
        
        try:
            for entry in webhook_entry.get("entry", []):
                for messaging_event in entry.get("messaging", []):
                    # Handle regular messages
                    if "message" in messaging_event:
                        msg = messaging_event["message"]
                        sender = messaging_event["sender"]
                        recipient = messaging_event["recipient"]
                        
                        # Determine direction
                        direction = "inbound" if sender["id"] != self.page_id else "outbound"
                        
                        # Extract content
                        content = msg.get("text", "")
                        attachments = []
                        
                        # Process attachments
                        for attachment in msg.get("attachments", []):
                            att_type = attachment.get("type", "file")
                            payload = attachment.get("payload", {})
                            
                            attachments.append(AttachmentSchema(
                                type=att_type,
                                url=payload.get("url", ""),
                                name=attachment.get("name"),
                            ))
                        
                        messages.append(MessageCreate(
                            channel_id=channel_id,
                            external_message_id=msg.get("mid", f"fb_{messaging_event['timestamp']}"),
                            content=content,
                            content_type="text" if not attachments else attachments[0].type,
                            attachments=attachments,
                            sender_name=None,  # Fetch separately via get_user_profile
                            sender_external_id=sender["id"],
                            timestamp=datetime.fromtimestamp(messaging_event["timestamp"] / 1000),
                            conversation_id=sender["id"] if direction == "inbound" else recipient["id"],
                            direction=direction,
                            metadata={
                                "is_echo": msg.get("is_echo", False),
                                "app_id": msg.get("app_id"),
                            }
                        ))
        except Exception as e:
            logger.error(f"Failed to normalize Facebook message: {e}")
        
        return messages
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()


class InstagramIntegration(FacebookIntegration):
    """Instagram messaging integration (uses same Graph API)."""
    
    def normalize_message(self, webhook_entry: Dict[str, Any], channel_id: str) -> List[MessageCreate]:
        """Convert Instagram webhook entry to normalized messages."""
        messages = []
        
        try:
            for entry in webhook_entry.get("entry", []):
                for messaging_event in entry.get("messaging", []):
                    if "message" in messaging_event:
                        msg = messaging_event["message"]
                        sender = messaging_event["sender"]
                        
                        content = msg.get("text", "")
                        attachments = []
                        
                        # Instagram attachments
                        for attachment in msg.get("attachments", []):
                            att_type = attachment.get("type", "image")
                            payload = attachment.get("payload", {})
                            
                            attachments.append(AttachmentSchema(
                                type=att_type,
                                url=payload.get("url", ""),
                            ))
                        
                        messages.append(MessageCreate(
                            channel_id=channel_id,
                            external_message_id=msg.get("mid", f"ig_{messaging_event['timestamp']}"),
                            content=content,
                            content_type="text" if not attachments else attachments[0].type,
                            attachments=attachments,
                            sender_name=None,
                            sender_external_id=sender["id"],
                            timestamp=datetime.fromtimestamp(messaging_event["timestamp"] / 1000),
                            conversation_id=sender["id"],
                            direction="inbound",
                            metadata={
                                "platform": "instagram",
                            }
                        ))
        except Exception as e:
            logger.error(f"Failed to normalize Instagram message: {e}")
        
        return messages
