# Multi-Channel Chat Monitoring System

Production-ready backend system for monitoring and analyzing conversations across multiple messaging platforms (Telegram, Facebook, Instagram, LinkedIn, WeChat).

## 🎯 Features

- **Multi-Platform Support**: Telegram, Facebook, Instagram, LinkedIn, WeChat
- **Real-time Message Processing**: Webhook-based instant message capture
- **Sentiment Analysis**: Automated sentiment scoring for messages
- **Multi-Tenant Architecture**: Support for multiple organizations
- **Conversation Threading**: Automatic conversation grouping
- **Participant Management**: Unified participant profiles across platforms
- **RESTful API**: Comprehensive API with OpenAPI/Swagger documentation
- **Asynchronous Processing**: Celery-based task queue for analytics
- **Monitoring & Metrics**: Prometheus metrics and Flower dashboard
- **Scalable Design**: Docker-based microservices architecture

## 🏗️ Architecture

### Tech Stack

- **Backend**: FastAPI (Python 3.11)
- **Database**: PostgreSQL 15 with asyncpg
- **Cache**: Redis 7
- **Task Queue**: Celery with Redis broker
- **Vector DB**: Qdrant (for semantic search)
- **Monitoring**: Prometheus + Flower
- **Container Orchestration**: Docker Compose

### System Components

\\\
┌─────────────┐     ┌──────────────┐     ┌───────────────┐
│  Telegram   │────▶│   FastAPI    │────▶│  PostgreSQL   │
│  Facebook   │     │   Backend    │     │   Database    │
│  Instagram  │     └──────────────┘     └───────────────┘
│  LinkedIn   │            │
│   WeChat    │            ▼
└─────────────┘     ┌──────────────┐     ┌───────────────┐
                    │    Celery    │────▶│     Redis     │
                    │   Workers    │     │     Cache     │
                    └──────────────┘     └───────────────┘
\\\

## 🚀 Quick Start

### Prerequisites

- Docker & Docker Compose
- Git

### Installation

1. **Clone the repository**
\\\ash
git clone <your-repo-url>
cd chat-monitoring-system
\\\

2. **Create environment file**
\\\ash
cp .env.example .env
# Edit .env with your API keys
\\\

3. **Start the system**
\\\ash
docker-compose up -d
\\\

4. **Run database migrations**
\\\ash
docker-compose exec api alembic upgrade head
\\\

5. **Access the API**
- API Documentation: http://localhost:8000/docs
- Flower Dashboard: http://localhost:5555
- Prometheus: http://localhost:9090

## 📖 API Usage

### Create Organization

\\\ash
curl -X POST http://localhost:8000/api/v1/organizations \
  -H "Content-Type: application/json" \
  -d '{"name": "My Company"}'
\\\

### Create Channel

\\\ash
curl -X POST http://localhost:8000/api/v1/channels \
  -H "Content-Type: application/json" \
  -d '{
    "organization_id": "org-id",
    "channel_type": "telegram",
    "channel_id": "bot-username",
    "channel_name": "My Bot",
    "access_token": "your-bot-token"
  }'
\\\

### Setup Telegram Webhook

\\\ash
curl "https://api.telegram.org/bot<BOT_TOKEN>/setWebhook?url=<YOUR_DOMAIN>/webhooks/telegram/<CHANNEL_ID>"
\\\

### Query Messages

\\\ash
curl "http://localhost:8000/api/v1/organizations/<ORG_ID>/messages?limit=10"
\\\

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| \DATABASE_URL\ | PostgreSQL connection string | - |
| \REDIS_URL\ | Redis connection string | - |
| \OPENAI_API_KEY\ | OpenAI API key (optional) | - |
| \ANTHROPIC_API_KEY\ | Anthropic API key (optional) | - |
| \TELEGRAM_BOT_TOKEN\ | Telegram bot token | - |
| \FACEBOOK_APP_SECRET\ | Facebook app secret | - |

## 📊 Monitoring

### Flower Dashboard
Access Celery task monitoring at http://localhost:5555

### Prometheus Metrics
Access metrics at http://localhost:9090

### Health Check
\\\ash
curl http://localhost:8000/api/v1/health
\\\

## 🧪 Testing

\\\ash
# Run tests
docker-compose exec api pytest

# Run with coverage
docker-compose exec api pytest --cov=app --cov-report=html
\\\

## 📁 Project Structure

\\\
chat-monitoring-system/
├── app/
│   ├── api/           # API routes and endpoints
│   ├── core/          # Core configuration
│   ├── models/        # Database models
│   ├── schemas/       # Pydantic schemas
│   ├── services/      # Business logic
│   ├── integrations/  # Platform integrations
│   └── workers/       # Celery tasks
├── alembic/           # Database migrations
├── monitoring/        # Prometheus config
├── tests/            # Test suite
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
\\\

## 🔐 Security

- API keys stored as environment variables
- Webhook signature verification
- SQL injection protection via SQLAlchemy ORM
- Rate limiting on API endpoints
- Multi-tenant data isolation

## 🚢 Deployment

### Production Checklist

- [ ] Set strong \SECRET_KEY\
- [ ] Configure proper \DATABASE_URL\
- [ ] Set up SSL/TLS certificates
- [ ] Configure reverse proxy (nginx)
- [ ] Set up backup strategy
- [ ] Configure logging
- [ ] Set up monitoring alerts

## 📈 Performance

- Async database operations
- Connection pooling
- Redis caching
- Background task processing
- Horizontal scalability

## 🤝 Contributing

1. Fork the repository
2. Create feature branch
3. Commit changes
4. Push to branch
5. Create Pull Request

## 📄 License

MIT License

## 👥 Author

Anastasia - [GitHub](https://github.com/your-username)

## 🙏 Acknowledgments

- FastAPI framework
- SQLAlchemy ORM
- Celery distributed task queue
- Docker containerization
