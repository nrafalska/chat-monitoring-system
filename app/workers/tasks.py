from celery import Task
from app.workers.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.models import Message, MessageStatus
from app.core.config import get_settings
import logging
import asyncio
from sqlalchemy import select
from typing import Optional

logger = logging.getLogger(__name__)
settings = get_settings()


class AsyncTask(Task):
    """Base task that handles async operations."""
    
    def __call__(self, *args, **kwargs):
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(self.run(*args, **kwargs))


@celery_app.task(bind=True, base=AsyncTask, max_retries=3)
async def process_message_async(self, message_id: str):
    """
    Process message asynchronously:
    - Perform sentiment analysis
    - Generate embeddings
    - Extract topics/entities
    """
    
    try:
        async with AsyncSessionLocal() as db:
            # Get message
            result = await db.execute(
                select(Message).where(Message.id == message_id)
            )
            message = result.scalar_one_or_none()
            
            if not message:
                logger.error(f"Message {message_id} not found")
                return
            
            # Skip if already processed
            if message.status == MessageStatus.PROCESSED:
                return
            
            # Perform sentiment analysis
            sentiment_score = None
            if settings.ENABLE_SENTIMENT_ANALYSIS and message.content:
                sentiment_score = await analyze_sentiment(message.content)
                message.sentiment_score = sentiment_score
            
            # Generate embeddings for semantic search
            if message.content:
                # Would use actual embedding model here
                # embedding = await generate_embedding(message.content)
                # message.embedding = embedding
                pass
            
            # Update status
            message.status = MessageStatus.PROCESSED
            
            await db.commit()
            logger.info(f"Processed message {message_id}")
            
    except Exception as e:
        logger.error(f"Error processing message {message_id}: {e}")
        raise self.retry(exc=e, countdown=60)


async def analyze_sentiment(text: str) -> int:
    """
    Analyze sentiment of text.
    Returns score from -100 (negative) to 100 (positive).
    """
    
    try:
        if settings.OPENAI_API_KEY:
            # Use OpenAI for sentiment analysis
            import openai
            client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            
            response = await client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {
                        "role": "system",
                        "content": "Analyze the sentiment of the following text. Respond with only a number from -100 (very negative) to 100 (very positive)."
                    },
                    {"role": "user", "content": text[:1000]}  # Limit length
                ],
                temperature=0,
                max_tokens=10
            )
            
            score_text = response.choices[0].message.content.strip()
            score = int(score_text)
            return max(-100, min(100, score))  # Clamp to range
            
        elif settings.ANTHROPIC_API_KEY:
            # Use Anthropic Claude for sentiment analysis
            import anthropic
            client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
            
            response = await client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=10,
                messages=[
                    {
                        "role": "user",
                        "content": f"Analyze the sentiment of this text and respond with only a number from -100 (very negative) to 100 (very positive):\n\n{text[:1000]}"
                    }
                ]
            )
            
            score_text = response.content[0].text.strip()
            score = int(score_text)
            return max(-100, min(100, score))
        
        else:
            # Fallback: simple keyword-based sentiment
            positive_words = ['good', 'great', 'excellent', 'happy', 'love', 'thanks', 'awesome']
            negative_words = ['bad', 'terrible', 'hate', 'angry', 'sad', 'disappointed', 'awful']
            
            text_lower = text.lower()
            positive_count = sum(1 for word in positive_words if word in text_lower)
            negative_count = sum(1 for word in negative_words if word in text_lower)
            
            if positive_count == 0 and negative_count == 0:
                return 0
            
            score = ((positive_count - negative_count) / (positive_count + negative_count)) * 100
            return int(score)
            
    except Exception as e:
        logger.error(f"Sentiment analysis error: {e}")
        return 0  # Neutral


@celery_app.task(bind=True, base=AsyncTask)
async def generate_conversation_summary(self, conversation_id: str):
    """Generate summary for a conversation."""
    
    try:
        async with AsyncSessionLocal() as db:
            from app.models.models import Conversation
            
            # Get conversation with messages
            result = await db.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
            conversation = result.scalar_one_or_none()
            
            if not conversation:
                return
            
            # Get messages
            messages_result = await db.execute(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.timestamp)
                .limit(100)
            )
            messages = messages_result.scalars().all()
            
            if not messages:
                return
            
            # Generate summary using LLM
            if settings.ENABLE_SUMMARIZATION:
                summary = await summarize_conversation(messages)
                conversation.summary = summary
                
                await db.commit()
                logger.info(f"Generated summary for conversation {conversation_id}")
            
    except Exception as e:
        logger.error(f"Error generating summary for conversation {conversation_id}: {e}")


async def summarize_conversation(messages) -> str:
    """Summarize a conversation using LLM."""
    
    try:
        # Combine messages into context
        context = "\n".join([
            f"{msg.sender_name}: {msg.content}"
            for msg in messages
            if msg.content
        ])[:4000]  # Limit context length
        
        if settings.OPENAI_API_KEY:
            import openai
            client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            
            response = await client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {
                        "role": "system",
                        "content": "Summarize the following conversation in 2-3 sentences, highlighting key points and decisions."
                    },
                    {"role": "user", "content": context}
                ],
                temperature=0.3,
                max_tokens=150
            )
            
            return response.choices[0].message.content.strip()
        
        elif settings.ANTHROPIC_API_KEY:
            import anthropic
            client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
            
            response = await client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=150,
                messages=[
                    {
                        "role": "user",
                        "content": f"Summarize this conversation in 2-3 sentences, highlighting key points:\n\n{context}"
                    }
                ]
            )
            
            return response.content[0].text.strip()
        
        else:
            # Simple fallback
            return f"Conversation with {len(messages)} messages"
            
    except Exception as e:
        logger.error(f"Summarization error: {e}")
        return "Summary unavailable"


@celery_app.task
def cleanup_old_webhook_logs():
    """Clean up webhook logs older than 30 days."""
    from datetime import datetime, timedelta
    from app.models.models import WebhookLog
    
    async def _cleanup():
        async with AsyncSessionLocal() as db:
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            from sqlalchemy import delete
            await db.execute(
                delete(WebhookLog).where(WebhookLog.received_at < cutoff_date)
            )
            await db.commit()
            logger.info("Cleaned up old webhook logs")
    
    loop = asyncio.get_event_loop()
    loop.run_until_complete(_cleanup())


# Periodic tasks
celery_app.conf.beat_schedule = {
    'cleanup-webhook-logs': {
        'task': 'app.workers.tasks.cleanup_old_webhook_logs',
        'schedule': 86400.0,  # Daily
    },
}
