from sqlalchemy import Column, String, Integer, DateTime, Text, JSON, Boolean, ForeignKey, Index, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from enum import Enum
from app.core.database import Base
import uuid


class ChannelType(str, Enum):
    """Supported channel types."""
    TELEGRAM = "telegram"
    FACEBOOK = "facebook"
    INSTAGRAM = "instagram"
    LINKEDIN = "linkedin"
    WECHAT = "wechat"


class MessageStatus(str, Enum):
    """Message processing status."""
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


class Organization(Base):
    """Multi-tenant organization model."""
    __tablename__ = "organizations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    is_active = Column(Boolean, default=True)
    settings = Column(JSON, default=dict)
    
    # Relationships
    channels = relationship("Channel", back_populates="organization", cascade="all, delete-orphan")
    messages = relationship("Message", back_populates="organization")


class Channel(Base):
    """Channel connection for each platform."""
    __tablename__ = "channels"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    channel_type = Column(SQLEnum(ChannelType), nullable=False)
    channel_id = Column(String(255), nullable=False)  # External channel ID
    channel_name = Column(String(255))
    
    # Authentication tokens (encrypted in production)
    access_token = Column(Text)
    refresh_token = Column(Text)
    token_expires_at = Column(DateTime(timezone=True))
    
    # Channel-specific configuration
    config = Column(JSON, default=dict)
    webhook_verified = Column(Boolean, default=False)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_sync_at = Column(DateTime(timezone=True))
    
    # Relationships
    organization = relationship("Organization", back_populates="channels")
    messages = relationship("Message", back_populates="channel", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("ix_channels_org_type", "organization_id", "channel_type"),
        Index("ix_channels_channel_id", "channel_id"),
    )


class Participant(Base):
    """Conversation participant (normalized across channels)."""
    __tablename__ = "participants"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    
    # External IDs from different platforms
    external_ids = Column(JSON, default=dict)  # {channel_type: external_id}
    
    # Normalized participant info
    name = Column(String(255))
    username = Column(String(255))
    email = Column(String(255))
    phone = Column(String(50))
    avatar_url = Column(Text)
    
    # Metadata
    extra_data = Column(JSON, default=dict)
    first_seen_at = Column(DateTime(timezone=True), server_default=func.now())
    last_seen_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    messages = relationship("Message", back_populates="participant")
    
    __table_args__ = (
        Index("ix_participants_org", "organization_id"),
        Index("ix_participants_email", "email"),
    )


class Conversation(Base):
    """Conversation thread (can span multiple channels)."""
    __tablename__ = "conversations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    
    # Thread identification
    external_thread_id = Column(String(255))  # Platform-specific thread ID
    title = Column(String(500))
    
    # Conversation metadata
    participant_count = Column(Integer, default=0)
    message_count = Column(Integer, default=0)
    
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    last_message_at = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True)
    
    # Analytics
    sentiment_score = Column(Integer)  # -100 to 100
    summary = Column(Text)
    tags = Column(JSON, default=list)
    
    # Relationships
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index("ix_conversations_org", "organization_id"),
        Index("ix_conversations_thread", "external_thread_id"),
        Index("ix_conversations_last_message", "last_message_at"),
    )


class Message(Base):
    """Normalized message across all channels."""
    __tablename__ = "messages"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    channel_id = Column(String, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False)
    conversation_id = Column(String, ForeignKey("conversations.id", ondelete="CASCADE"))
    participant_id = Column(String, ForeignKey("participants.id", ondelete="SET NULL"))
    
    # Message identification
    external_message_id = Column(String(255), nullable=False)  # Platform message ID
    
    # Message content
    content = Column(Text)
    content_type = Column(String(50), default="text")  # text, image, video, audio, file
    
    # Attachments
    attachments = Column(JSON, default=list)  # [{type, url, name, size}]
    
    # Metadata
    direction = Column(String(20))  # inbound, outbound
    sender_name = Column(String(255))
    sender_external_id = Column(String(255))
    
    timestamp = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Processing
    status = Column(SQLEnum(MessageStatus), default=MessageStatus.PENDING)
    processed_at = Column(DateTime(timezone=True))
    
    # Analytics
    sentiment_score = Column(Integer)  # -100 to 100
    embedding = Column(JSON)  # Vector embedding for semantic search
    extra_data = Column(JSON, default=dict)
    
    # Relationships
    organization = relationship("Organization", back_populates="messages")
    channel = relationship("Channel", back_populates="messages")
    conversation = relationship("Conversation", back_populates="messages")
    participant = relationship("Participant", back_populates="messages")
    
    __table_args__ = (
        Index("ix_messages_org_channel", "organization_id", "channel_id"),
        Index("ix_messages_conversation", "conversation_id"),
        Index("ix_messages_timestamp", "timestamp"),
        Index("ix_messages_external_id", "external_message_id"),
        Index("ix_messages_status", "status"),
    )


class WebhookLog(Base):
    """Log of webhook deliveries for debugging."""
    __tablename__ = "webhook_logs"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    channel_id = Column(String, ForeignKey("channels.id", ondelete="CASCADE"))
    
    channel_type = Column(SQLEnum(ChannelType), nullable=False)
    event_type = Column(String(100))
    
    payload = Column(JSON)
    headers = Column(JSON)
    
    status_code = Column(Integer)
    error_message = Column(Text)
    
    received_at = Column(DateTime(timezone=True), server_default=func.now())
    processed_at = Column(DateTime(timezone=True))
    
    __table_args__ = (
        Index("ix_webhook_logs_channel", "channel_id"),
        Index("ix_webhook_logs_received", "received_at"),
    )