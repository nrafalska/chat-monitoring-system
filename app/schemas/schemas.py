from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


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


# Organization Schemas
class OrganizationBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    settings: Optional[Dict[str, Any]] = {}


class OrganizationCreate(OrganizationBase):
    pass


class OrganizationResponse(OrganizationBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    created_at: datetime
    updated_at: Optional[datetime]
    is_active: bool


# Channel Schemas
class ChannelBase(BaseModel):
    channel_type: ChannelType
    channel_id: str
    channel_name: Optional[str] = None
    config: Optional[Dict[str, Any]] = {}


class ChannelCreate(ChannelBase):
    organization_id: str
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None


class ChannelUpdate(BaseModel):
    channel_name: Optional[str] = None
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class ChannelResponse(ChannelBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    organization_id: str
    webhook_verified: bool
    is_active: bool
    created_at: datetime
    last_sync_at: Optional[datetime]


# Participant Schemas
class ParticipantBase(BaseModel):
    name: Optional[str] = None
    username: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class ParticipantResponse(ParticipantBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    organization_id: str
    external_ids: Dict[str, str]
    avatar_url: Optional[str]
    first_seen_at: datetime
    last_seen_at: Optional[datetime]


# Message Schemas
class AttachmentSchema(BaseModel):
    type: str
    url: str
    name: Optional[str] = None
    size: Optional[int] = None


class MessageBase(BaseModel):
    content: Optional[str] = None
    content_type: str = "text"
    attachments: List[AttachmentSchema] = []
    direction: str = "inbound"


class MessageCreate(MessageBase):
    channel_id: str
    external_message_id: str
    sender_name: Optional[str] = None
    sender_external_id: Optional[str] = None
    timestamp: datetime
    conversation_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = {}


class MessageResponse(MessageBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    organization_id: str
    channel_id: str
    conversation_id: Optional[str]
    participant_id: Optional[str]
    external_message_id: str
    sender_name: Optional[str]
    timestamp: datetime
    created_at: datetime
    status: MessageStatus
    sentiment_score: Optional[int]


# Conversation Schemas
class ConversationBase(BaseModel):
    title: Optional[str] = None
    external_thread_id: Optional[str] = None


class ConversationResponse(ConversationBase):
    model_config = ConfigDict(from_attributes=True)
    
    id: str
    organization_id: str
    participant_count: int
    message_count: int
    started_at: datetime
    last_message_at: Optional[datetime]
    is_active: bool
    sentiment_score: Optional[int]
    summary: Optional[str]
    tags: List[str]


class ConversationWithMessages(ConversationResponse):
    messages: List[MessageResponse] = []


# Query Schemas
class MessageQueryParams(BaseModel):
    channel_id: Optional[str] = None
    conversation_id: Optional[str] = None
    participant_id: Optional[str] = None
    channel_type: Optional[ChannelType] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    status: Optional[MessageStatus] = None
    search_query: Optional[str] = None
    limit: int = Field(default=50, le=500)
    offset: int = Field(default=0, ge=0)


class ConversationQueryParams(BaseModel):
    channel_id: Optional[str] = None
    participant_id: Optional[str] = None
    is_active: Optional[bool] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = Field(default=50, le=500)
    offset: int = Field(default=0, ge=0)


# Analytics Schemas
class SentimentAnalysis(BaseModel):
    score: int  # -100 to 100
    label: str  # negative, neutral, positive
    confidence: float


class ConversationSummary(BaseModel):
    conversation_id: str
    summary: str
    key_topics: List[str]
    sentiment: SentimentAnalysis
    message_count: int
    time_window: Dict[str, datetime]


class ChannelAnalytics(BaseModel):
    channel_id: str
    channel_type: ChannelType
    total_messages: int
    total_conversations: int
    active_participants: int
    average_sentiment: Optional[float]
    message_volume_trend: List[Dict[str, Any]]  # Time series data
    top_topics: List[str]


# Webhook Schemas
class WebhookVerification(BaseModel):
    challenge: Optional[str] = None
    hub_mode: Optional[str] = None
    hub_verify_token: Optional[str] = None


# Response wrappers
class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    limit: int
    offset: int
    has_more: bool
