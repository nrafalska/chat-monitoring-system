import httpx
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from app.core.config import get_settings
from app.schemas.schemas import MessageCreate, AttachmentSchema

logger = logging.getLogger(__name__)
settings = get_settings()


class TelegramIntegration:
    """Telegram Bot API integration."""
    
    def __init__(self, bot_token: str):
        self.bot_token = bot_token
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.client = httpx.AsyncClient(timeout=30.0)
    
    async def set_webhook(self, webhook_url: str) -> Dict[str, Any]:
        """Set webhook URL for receiving updates."""
        try:
            response = await self.client.post(
                f"{self.base_url}/setWebhook",
                json={
                    "url": webhook_url,
                    "allowed_updates": ["message", "edited_message", "channel_post"],
                }
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Failed to set Telegram webhook: {e}")
            raise
    
    async def get_webhook_info(self) -> Dict[str, Any]:
        """Get current webhook status."""
        response = await self.client.get(f"{self.base_url}/getWebhookInfo")
        response.raise_for_status()
        return response.json()
    
    async def send_message(
        self,
        chat_id: str,
        text: str,
        reply_to_message_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send a text message."""
        payload = {
            "chat_id": chat_id,
            "text": text,
        }
        if reply_to_message_id:
            payload["reply_to_message_id"] = reply_to_message_id
        
        response = await self.client.post(
            f"{self.base_url}/sendMessage",
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    def normalize_message(self, update: Dict[str, Any], channel_id: str) -> Optional[MessageCreate]:
        """Convert Telegram update to normalized message."""
        try:
            message = update.get("message") or update.get("edited_message") or update.get("channel_post")
            if not message:
                return None
            
            # Extract message content
            content = message.get("text") or message.get("caption", "")
            
            # Process attachments
            attachments = []
            for attachment_type in ["photo", "video", "document", "audio", "voice"]:
                if attachment_type in message:
                    attachment_data = message[attachment_type]
                    if isinstance(attachment_data, list):
                        # For photos, get highest resolution
                        attachment_data = max(attachment_data, key=lambda x: x.get("file_size", 0))
                    
                    attachments.append(AttachmentSchema(
                        type=attachment_type,
                        url=attachment_data.get("file_id"),  # Store file_id, can download later
                        name=attachment_data.get("file_name"),
                        size=attachment_data.get("file_size"),
                    ))
            
            # Get sender info
            sender = message.get("from", {})
            sender_name = f"{sender.get('first_name', '')} {sender.get('last_name', '')}".strip()
            
            return MessageCreate(
                channel_id=channel_id,
                external_message_id=str(message["message_id"]),
                content=content,
                content_type="text" if not attachments else attachments[0].type,
                attachments=attachments,
                sender_name=sender_name or sender.get("username"),
                sender_external_id=str(sender.get("id")),
                timestamp=datetime.fromtimestamp(message["date"]),
                conversation_id=str(message["chat"]["id"]),
                direction="inbound",
                metadata={
                    "chat_type": message["chat"]["type"],
                    "chat_title": message["chat"].get("title"),
                    "is_bot": sender.get("is_bot", False),
                }
            )
        except Exception as e:
            logger.error(f"Failed to normalize Telegram message: {e}")
            return None
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
