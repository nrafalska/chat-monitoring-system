from fastapi import APIRouter, Request, HTTPException, Depends, Header, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import hmac
import hashlib
import logging

from app.core.database import get_db
from app.core.config import get_settings
from app.models.models import Channel, WebhookLog, ChannelType
from app.services.message_service import MessageService
from app.integrations.telegram import TelegramIntegration
from app.integrations.facebook import FacebookIntegration, InstagramIntegration
from app.workers.tasks import process_message_async

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = logging.getLogger(__name__)
settings = get_settings()


@router.get("/telegram/{channel_id}")
async def telegram_webhook_verification(channel_id: str):
    """Telegram doesn't require GET verification, but we provide endpoint info."""
    return {"status": "ok", "channel_id": channel_id}


@router.post("/telegram/{channel_id}")
async def telegram_webhook(
    channel_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Handle Telegram webhook updates."""
    
    try:
        # Get channel
        from sqlalchemy import select
        result = await db.execute(
            select(Channel).where(Channel.id == channel_id)
        )
        channel = result.scalar_one_or_none()
        
        if not channel or channel.channel_type != ChannelType.TELEGRAM:
            raise HTTPException(status_code=404, detail="Channel not found")
        
        # Parse webhook payload
        payload = await request.json()
        
        # Log webhook
        webhook_log = WebhookLog(
            channel_id=channel_id,
            channel_type=ChannelType.TELEGRAM,
            event_type="message",
            payload=payload,
            headers=dict(request.headers),
            status_code=200
        )
        db.add(webhook_log)
        await db.commit()
        
        # Process message
        integration = TelegramIntegration(channel.access_token)
        message_data = integration.normalize_message(payload, channel_id)
        
        if message_data:
            # Create message synchronously for immediate response
            message = await MessageService.create_message(
                db, message_data, channel.organization_id
            )
            
            # Process analytics asynchronously
            background_tasks.add_task(
                process_message_async.delay,
                message.id
            )
        
        return {"ok": True}
        
    except Exception as e:
        logger.error(f"Telegram webhook error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/facebook/{channel_id}")
async def facebook_webhook_verification(
    channel_id: str,
    hub_mode: Optional[str] = None,
    hub_challenge: Optional[str] = None,
    hub_verify_token: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """Verify Facebook webhook subscription."""
    
    if hub_mode == "subscribe" and hub_verify_token == settings.FACEBOOK_VERIFY_TOKEN:
        logger.info(f"Facebook webhook verified for channel {channel_id}")
        
        # Mark channel as verified
        from sqlalchemy import select, update
        await db.execute(
            update(Channel)
            .where(Channel.id == channel_id)
            .values(webhook_verified=True)
        )
        await db.commit()
        
        return int(hub_challenge) if hub_challenge else {"ok": True}
    
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/facebook/{channel_id}")
async def facebook_webhook(
    channel_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db)
):
    """Handle Facebook/Instagram webhook events."""
    
    try:
        # Get channel
        from sqlalchemy import select
        result = await db.execute(
            select(Channel).where(Channel.id == channel_id)
        )
        channel = result.scalar_one_or_none()
        
        if not channel:
            raise HTTPException(status_code=404, detail="Channel not found")
        
        # Verify signature
        body = await request.body()
        if x_hub_signature and settings.FACEBOOK_APP_SECRET:
            expected_signature = "sha256=" + hmac.new(
                settings.FACEBOOK_APP_SECRET.encode(),
                body,
                hashlib.sha256
            ).hexdigest()
            
            if not hmac.compare_digest(expected_signature, x_hub_signature):
                raise HTTPException(status_code=403, detail="Invalid signature")
        
        payload = await request.json()
        
        # Log webhook
        webhook_log = WebhookLog(
            channel_id=channel_id,
            channel_type=channel.channel_type,
            event_type="message",
            payload=payload,
            headers=dict(request.headers),
            status_code=200
        )
        db.add(webhook_log)
        await db.commit()
        
        # Process messages
        if channel.channel_type == ChannelType.FACEBOOK:
            integration = FacebookIntegration(channel.access_token)
        else:  # Instagram
            integration = InstagramIntegration(channel.access_token)
        
        messages = integration.normalize_message(payload, channel_id)
        
        for message_data in messages:
            message = await MessageService.create_message(
                db, message_data, channel.organization_id
            )
            
            # Process analytics asynchronously
            background_tasks.add_task(
                process_message_async.delay,
                message.id
            )
        
        return {"ok": True}
        
    except Exception as e:
        logger.error(f"Facebook/Instagram webhook error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/linkedin/{channel_id}")
async def linkedin_webhook_verification(channel_id: str):
    """LinkedIn webhook verification."""
    return {"status": "ok", "channel_id": channel_id}


@router.post("/linkedin/{channel_id}")
async def linkedin_webhook(
    channel_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Handle LinkedIn webhook events."""
    
    try:
        payload = await request.json()
        
        # Log webhook
        webhook_log = WebhookLog(
            channel_id=channel_id,
            channel_type=ChannelType.LINKEDIN,
            event_type="message",
            payload=payload,
            headers=dict(request.headers),
            status_code=200
        )
        db.add(webhook_log)
        await db.commit()
        
        # LinkedIn webhook processing would go here
        # Similar pattern to other integrations
        
        return {"ok": True}
        
    except Exception as e:
        logger.error(f"LinkedIn webhook error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/wechat/{channel_id}")
async def wechat_webhook(
    channel_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """Handle WeChat webhook events."""
    
    try:
        payload = await request.json()
        
        # Log webhook
        webhook_log = WebhookLog(
            channel_id=channel_id,
            channel_type=ChannelType.WECHAT,
            event_type="message",
            payload=payload,
            headers=dict(request.headers),
            status_code=200
        )
        db.add(webhook_log)
        await db.commit()
        
        # WeChat webhook processing would go here
        
        return {"ok": True}
        
    except Exception as e:
        logger.error(f"WeChat webhook error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
