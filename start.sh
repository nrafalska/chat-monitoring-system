#!/bin/bash

echo "🚀 Chat Monitoring System - Quick Start"
echo "========================================"
echo ""

# Check if .env exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your API keys!"
    echo ""
    echo "Minimum required:"
    echo "  - TELEGRAM_BOT_TOKEN (get from @BotFather on Telegram)"
    echo "  - OPENAI_API_KEY or ANTHROPIC_API_KEY (optional, for analytics)"
    echo ""
    read -p "Press Enter after editing .env to continue..."
fi

echo ""
echo "🐳 Starting Docker containers..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 10

# Wait for API to be ready
echo "Checking API health..."
for i in {1..30}; do
    if curl -s http://localhost:8000/api/v1/health > /dev/null 2>&1; then
        echo "✅ API is ready!"
        break
    fi
    echo "Waiting... ($i/30)"
    sleep 2
done

echo ""
echo "=================================================="
echo "✅ Chat Monitoring System is running!"
echo "=================================================="
echo ""
echo "📚 Access Points:"
echo "  - API:            http://localhost:8000"
echo "  - API Docs:       http://localhost:8000/docs"
echo "  - Flower (Tasks): http://localhost:5555"
echo "  - Prometheus:     http://localhost:9090"
echo ""
echo "🧪 Run tests:"
echo "  ./test_system.sh"
echo ""
echo "📊 View logs:"
echo "  docker-compose logs -f api"
echo ""
echo "🛑 Stop system:"
echo "  docker-compose down"
echo ""
echo "📖 Next steps:"
echo "  1. Create an organization: POST /api/v1/organizations"
echo "  2. Add a channel: POST /api/v1/channels"
echo "  3. Set up webhook with your platform"
echo "  4. Start receiving messages!"
echo ""
echo "See README.md for detailed instructions."
