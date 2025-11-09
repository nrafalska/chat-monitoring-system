from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, desc
from typing import List, Optional
from datetime import datetime, timedelta

from app.core.database import get_db
from app.models.models import (
    Organization, Channel, Message, Conversation, Participant, ChannelType
)
from app.schemas.schemas import (
    OrganizationCreate, OrganizationResponse,
    ChannelCreate, ChannelResponse, ChannelUpdate,
    MessageResponse, MessageQueryParams, PaginatedResponse,
    ConversationResponse, ConversationQueryParams,
    ParticipantResponse, ChannelAnalytics
)
from app.services.message_service import MessageService

router = APIRouter(prefix="/api/v1", tags=["api"])


# Organization endpoints
@router.post("/organizations", response_model=OrganizationResponse)
async def create_organization(
    org_data: OrganizationCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new organization."""
    org = Organization(**org_data.model_dump())
    db.add(org)
    await db.commit()
    await db.refresh(org)
    return org


@router.get("/organizations", response_model=List[OrganizationResponse])
async def list_organizations(db: AsyncSession = Depends(get_db)):
    """List all organizations."""
    result = await db.execute(select(Organization))
    return result.scalars().all()


@router.get("/organizations/{org_id}", response_model=OrganizationResponse)
async def get_organization(org_id: str, db: AsyncSession = Depends(get_db)):
    """Get organization by ID."""
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


# Channel endpoints
@router.post("/channels", response_model=ChannelResponse)
async def create_channel(
    channel_data: ChannelCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new channel connection."""
    
    # Verify organization exists
    result = await db.execute(
        select(Organization).where(Organization.id == channel_data.organization_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Organization not found")
    
    channel = Channel(**channel_data.model_dump())
    db.add(channel)
    await db.commit()
    await db.refresh(channel)
    return channel


@router.get("/organizations/{org_id}/channels", response_model=List[ChannelResponse])
async def list_channels(
    org_id: str,
    channel_type: Optional[ChannelType] = None,
    db: AsyncSession = Depends(get_db)
):
    """List all channels for an organization."""
    query = select(Channel).where(Channel.organization_id == org_id)
    
    if channel_type:
        query = query.where(Channel.channel_type == channel_type)
    
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/channels/{channel_id}", response_model=ChannelResponse)
async def get_channel(channel_id: str, db: AsyncSession = Depends(get_db)):
    """Get channel by ID."""
    result = await db.execute(
        select(Channel).where(Channel.id == channel_id)
    )
    channel = result.scalar_one_or_none()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    return channel


@router.patch("/channels/{channel_id}", response_model=ChannelResponse)
async def update_channel(
    channel_id: str,
    update_data: ChannelUpdate,
    db: AsyncSession = Depends(get_db)
):
    """Update channel configuration."""
    result = await db.execute(
        select(Channel).where(Channel.id == channel_id)
    )
    channel = result.scalar_one_or_none()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    
    for field, value in update_data.model_dump(exclude_unset=True).items():
        setattr(channel, field, value)
    
    await db.commit()
    await db.refresh(channel)
    return channel


@router.delete("/channels/{channel_id}")
async def delete_channel(channel_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a channel."""
    result = await db.execute(
        select(Channel).where(Channel.id == channel_id)
    )
    channel = result.scalar_one_or_none()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")
    
    await db.delete(channel)
    await db.commit()
    return {"status": "deleted", "channel_id": channel_id}


# Message endpoints
@router.get("/organizations/{org_id}/messages", response_model=PaginatedResponse)
async def query_messages(
    org_id: str,
    channel_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    participant_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    search_query: Optional[str] = None,
    limit: int = Query(50, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """Query messages with filters and pagination."""
    
    params = MessageQueryParams(
        channel_id=channel_id,
        conversation_id=conversation_id,
        participant_id=participant_id,
        start_date=start_date,
        end_date=end_date,
        search_query=search_query,
        limit=limit,
        offset=offset
    )
    
    return await MessageService.query_messages(db, org_id, params)


@router.get("/messages/{message_id}", response_model=MessageResponse)
async def get_message(
    message_id: str,
    org_id: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Get a single message by ID."""
    message = await MessageService.get_message_by_id(db, org_id, message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    return message


# Conversation endpoints
@router.get("/organizations/{org_id}/conversations", response_model=PaginatedResponse)
async def query_conversations(
    org_id: str,
    channel_id: Optional[str] = None,
    is_active: Optional[bool] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = Query(50, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """Query conversations with filters."""
    
    query = select(Conversation).where(Conversation.organization_id == org_id)
    
    if is_active is not None:
        query = query.where(Conversation.is_active == is_active)
    
    if start_date:
        query = query.where(Conversation.started_at >= start_date)
    
    if end_date:
        query = query.where(Conversation.last_message_at <= end_date)
    
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # Apply ordering and pagination
    query = query.order_by(desc(Conversation.last_message_at))
    query = query.limit(limit).offset(offset)
    
    result = await db.execute(query)
    conversations = result.scalars().all()
    
    return PaginatedResponse(
        items=[ConversationResponse.model_validate(conv) for conv in conversations],
        total=total,
        limit=limit,
        offset=offset,
        has_more=(offset + limit) < total
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationResponse)
async def get_conversation(
    conversation_id: str,
    org_id: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Get conversation by ID."""
    result = await db.execute(
        select(Conversation).where(
            and_(
                Conversation.id == conversation_id,
                Conversation.organization_id == org_id
            )
        )
    )
    conversation = result.scalar_one_or_none()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_conversation_messages(
    conversation_id: str,
    org_id: str = Query(...),
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db)
):
    """Get all messages in a conversation."""
    result = await db.execute(
        select(Message)
        .where(
            and_(
                Message.conversation_id == conversation_id,
                Message.organization_id == org_id
            )
        )
        .order_by(Message.timestamp)
        .limit(limit)
    )
    return result.scalars().all()


# Participant endpoints
@router.get("/organizations/{org_id}/participants", response_model=List[ParticipantResponse])
async def list_participants(
    org_id: str,
    limit: int = Query(100, le=500),
    db: AsyncSession = Depends(get_db)
):
    """List all participants for an organization."""
    result = await db.execute(
        select(Participant)
        .where(Participant.organization_id == org_id)
        .order_by(desc(Participant.last_seen_at))
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/participants/{participant_id}", response_model=ParticipantResponse)
async def get_participant(
    participant_id: str,
    org_id: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """Get participant by ID."""
    result = await db.execute(
        select(Participant).where(
            and_(
                Participant.id == participant_id,
                Participant.organization_id == org_id
            )
        )
    )
    participant = result.scalar_one_or_none()
    if not participant:
        raise HTTPException(status_code=404, detail="Participant not found")
    return participant


# Analytics endpoints
@router.get("/organizations/{org_id}/analytics/channels", response_model=List[ChannelAnalytics])
async def get_channel_analytics(
    org_id: str,
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db)
):
    """Get analytics for all channels."""
    
    start_date = datetime.utcnow() - timedelta(days=days)
    
    # Get channels
    channels_result = await db.execute(
        select(Channel).where(Channel.organization_id == org_id)
    )
    channels = channels_result.scalars().all()
    
    analytics = []
    for channel in channels:
        # Count messages
        messages_count = await db.execute(
            select(func.count(Message.id))
            .where(
                and_(
                    Message.channel_id == channel.id,
                    Message.timestamp >= start_date
                )
            )
        )
        total_messages = messages_count.scalar()
        
        # Count conversations
        conversations_count = await db.execute(
            select(func.count(Conversation.id.distinct()))
            .select_from(Message)
            .join(Conversation)
            .where(
                and_(
                    Message.channel_id == channel.id,
                    Message.timestamp >= start_date
                )
            )
        )
        total_conversations = conversations_count.scalar()
        
        # Get average sentiment
        sentiment_avg = await db.execute(
            select(func.avg(Message.sentiment_score))
            .where(
                and_(
                    Message.channel_id == channel.id,
                    Message.sentiment_score.isnot(None),
                    Message.timestamp >= start_date
                )
            )
        )
        avg_sentiment = sentiment_avg.scalar()
        
        analytics.append(ChannelAnalytics(
            channel_id=channel.id,
            channel_type=channel.channel_type,
            total_messages=total_messages or 0,
            total_conversations=total_conversations or 0,
            active_participants=0,  # Would need more complex query
            average_sentiment=float(avg_sentiment) if avg_sentiment else None,
            message_volume_trend=[],  # Would generate time series
            top_topics=[]  # Would extract from content
        ))
    
    return analytics


@router.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.utcnow()}
