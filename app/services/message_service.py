from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, desc, cast
from sqlalchemy.dialects.postgresql import JSONB
from typing import List, Optional, Dict, Any
from datetime import datetime
import logging

from app.models.models import (
    Message, Channel, Conversation, Participant,
    MessageStatus, Organization
)
from app.schemas.schemas import (
    MessageCreate, MessageResponse, MessageQueryParams,
    ConversationResponse, ParticipantResponse, PaginatedResponse
)

logger = logging.getLogger(__name__)


class MessageService:
    """Service for managing messages across all channels."""
    
    @staticmethod
    async def create_message(
        db: AsyncSession,
        message_data: MessageCreate,
        organization_id: str
    ) -> Message:
        """Create a new message with idempotency."""
        
        # Check if message already exists (idempotency)
        result = await db.execute(
            select(Message).where(
                and_(
                    Message.channel_id == message_data.channel_id,
                    Message.external_message_id == message_data.external_message_id
                )
            )
        )
        existing_message = result.scalar_one_or_none()
        
        if existing_message:
            logger.info(f"Message {message_data.external_message_id} already exists")
            return existing_message
        
        # Get or create participant
        participant = None
        if message_data.sender_external_id:
            participant = await MessageService._get_or_create_participant(
                db,
                organization_id,
                message_data.sender_external_id,
                message_data.sender_name
            )
        
        # Get or create conversation
        conversation = None
        if message_data.conversation_id:
            conversation = await MessageService._get_or_create_conversation(
                db,
                organization_id,
                message_data.conversation_id
            )
        
        # Create message
        message = Message(
            organization_id=organization_id,
            channel_id=message_data.channel_id,
            conversation_id=conversation.id if conversation else None,
            participant_id=participant.id if participant else None,
            external_message_id=message_data.external_message_id,
            content=message_data.content,
            content_type=message_data.content_type,
            attachments=[att.model_dump() for att in message_data.attachments],
            direction=message_data.direction,
            sender_name=message_data.sender_name,
            sender_external_id=message_data.sender_external_id,
            timestamp=message_data.timestamp,
            status=MessageStatus.PENDING,
            extra_data=message_data.metadata or {}
        )
        
        db.add(message)
        await db.flush()
        
        # Update conversation
        if conversation:
            conversation.message_count = (conversation.message_count or 0) + 1
            conversation.last_message_at = message.timestamp
        
        await db.commit()
        await db.refresh(message)
        
        logger.info(f"Created message {message.id} from channel {message_data.channel_id}")
        return message
    
    @staticmethod
    async def _get_or_create_participant(
        db: AsyncSession,
        organization_id: str,
        external_id: str,
        name: Optional[str] = None
    ) -> Participant:
        """Get or create a participant."""
        
        # Try to find existing participant using JSON operator
        result = await db.execute(
            select(Participant).where(
                and_(
                    Participant.organization_id == organization_id,
                    cast(Participant.external_ids, JSONB).has_key(external_id)
                )
            )
        )
        participant = result.scalar_one_or_none()
        
        if not participant:
            participant = Participant(
                organization_id=organization_id,
                external_ids={external_id: external_id},
                name=name
            )
            db.add(participant)
            await db.flush()
        
        return participant
    
    @staticmethod
    async def _get_or_create_conversation(
        db: AsyncSession,
        organization_id: str,
        external_thread_id: str
    ) -> Conversation:
        """Get or create a conversation."""
        
        result = await db.execute(
            select(Conversation).where(
                and_(
                    Conversation.organization_id == organization_id,
                    Conversation.external_thread_id == external_thread_id
                )
            )
        )
        conversation = result.scalar_one_or_none()
        
        if not conversation:
            conversation = Conversation(
                organization_id=organization_id,
                external_thread_id=external_thread_id
            )
            db.add(conversation)
            await db.flush()
        
        return conversation
    
    @staticmethod
    async def query_messages(
        db: AsyncSession,
        organization_id: str,
        params: MessageQueryParams
    ) -> PaginatedResponse:
        """Query messages with filters and pagination."""
        
        query = select(Message).where(Message.organization_id == organization_id)
        
        # Apply filters
        if params.channel_id:
            query = query.where(Message.channel_id == params.channel_id)
        
        if params.conversation_id:
            query = query.where(Message.conversation_id == params.conversation_id)
        
        if params.participant_id:
            query = query.where(Message.participant_id == params.participant_id)
        
        if params.start_date:
            query = query.where(Message.timestamp >= params.start_date)
        
        if params.end_date:
            query = query.where(Message.timestamp <= params.end_date)
        
        if params.status:
            query = query.where(Message.status == params.status)
        
        if params.search_query:
            query = query.where(Message.content.ilike(f"%{params.search_query}%"))
        
        # Get total count
        count_query = select(func.count()).select_from(query.subquery())
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Apply ordering and pagination
        query = query.order_by(desc(Message.timestamp))
        query = query.limit(params.limit).offset(params.offset)
        
        # Execute query
        result = await db.execute(query)
        messages = result.scalars().all()
        
        return PaginatedResponse(
            items=[MessageResponse.model_validate(msg) for msg in messages],
            total=total,
            limit=params.limit,
            offset=params.offset,
            has_more=(params.offset + params.limit) < total
        )
    
    @staticmethod
    async def get_message_by_id(
        db: AsyncSession,
        organization_id: str,
        message_id: str
    ) -> Optional[Message]:
        """Get a single message by ID."""
        
        result = await db.execute(
            select(Message).where(
                and_(
                    Message.organization_id == organization_id,
                    Message.id == message_id
                )
            )
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def update_message_status(
        db: AsyncSession,
        message_id: str,
        status: MessageStatus,
        sentiment_score: Optional[int] = None
    ) -> Optional[Message]:
        """Update message processing status."""
        
        result = await db.execute(
            select(Message).where(Message.id == message_id)
        )
        message = result.scalar_one_or_none()
        
        if message:
            message.status = status
            message.processed_at = datetime.utcnow()
            if sentiment_score is not None:
                message.sentiment_score = sentiment_score
            
            await db.commit()
            await db.refresh(message)
        
        return message