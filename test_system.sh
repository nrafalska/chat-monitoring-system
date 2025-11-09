#!/bin/bash
set -e

echo "🧪 Testing Chat Monitoring System..."
echo ""

BASE_URL="http://localhost:8000"

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Test 1: Health Check
echo "1️⃣  Testing health endpoint..."
HEALTH_RESPONSE=$(curl -s "$BASE_URL/api/v1/health")
if echo "$HEALTH_RESPONSE" | grep -q "healthy"; then
    echo -e "${GREEN}✓ Health check passed${NC}"
else
    echo -e "${RED}✗ Health check failed${NC}"
    exit 1
fi

# Test 2: Create Organization
echo ""
echo "2️⃣  Creating test organization..."
ORG_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/organizations" \
    -H "Content-Type: application/json" \
    -d '{"name": "Test Organization"}')

ORG_ID=$(echo "$ORG_RESPONSE" | grep -o '"id":"[^"]*"' | head -1 | cut -d'"' -f4)

if [ -n "$ORG_ID" ]; then
    echo -e "${GREEN}✓ Organization created: $ORG_ID${NC}"
else
    echo -e "${RED}✗ Failed to create organization${NC}"
    exit 1
fi

# Test 3: List Organizations
echo ""
echo "3️⃣  Listing organizations..."
LIST_RESPONSE=$(curl -s "$BASE_URL/api/v1/organizations")
if echo "$LIST_RESPONSE" | grep -q "$ORG_ID"; then
    echo -e "${GREEN}✓ Organization listed successfully${NC}"
else
    echo -e "${RED}✗ Failed to list organizations${NC}"
    exit 1
fi

# Test 4: Create Channel (mock)
echo ""
echo "4️⃣  Creating test channel..."
CHANNEL_RESPONSE=$(curl -s -X POST "$BASE_URL/api/v1/channels" \
    -H "Content-Type: application/json" \
    -d '{
        "organization_id": "'$ORG_ID'",
        "channel_type": "telegram",
        "channel_id": "test_bot_'$(date +%s)'",
        "channel_name": "Test Telegram Bot",
        "access_token": "test_token_123"
    }')

CHANNEL_ID=$(echo "$CHANNEL_RESPONSE" | grep -o '"id":"[^"]*"' | head -1 | cut -d'"' -f4)

if [ -n "$CHANNEL_ID" ]; then
    echo -e "${GREEN}✓ Channel created: $CHANNEL_ID${NC}"
else
    echo -e "${RED}✗ Failed to create channel${NC}"
    exit 1
fi

# Test 5: List Channels
echo ""
echo "5️⃣  Listing channels..."
CHANNELS_RESPONSE=$(curl -s "$BASE_URL/api/v1/organizations/$ORG_ID/channels")
if echo "$CHANNELS_RESPONSE" | grep -q "$CHANNEL_ID"; then
    echo -e "${GREEN}✓ Channel listed successfully${NC}"
else
    echo -e "${RED}✗ Failed to list channels${NC}"
    exit 1
fi

# Test 6: Query Messages (should be empty)
echo ""
echo "6️⃣  Querying messages..."
MESSAGES_RESPONSE=$(curl -s "$BASE_URL/api/v1/organizations/$ORG_ID/messages?limit=10")
if echo "$MESSAGES_RESPONSE" | grep -q '"items"'; then
    echo -e "${GREEN}✓ Messages endpoint working${NC}"
else
    echo -e "${RED}✗ Messages endpoint failed${NC}"
    exit 1
fi

# Test 7: Check Metrics
echo ""
echo "7️⃣  Checking metrics endpoint..."
METRICS_RESPONSE=$(curl -s "$BASE_URL/metrics")
if echo "$METRICS_RESPONSE" | grep -q "http_requests_total"; then
    echo -e "${GREEN}✓ Metrics endpoint working${NC}"
else
    echo -e "${RED}✗ Metrics endpoint failed${NC}"
    exit 1
fi

# Test 8: API Documentation
echo ""
echo "8️⃣  Checking API documentation..."
DOCS_RESPONSE=$(curl -s "$BASE_URL/docs")
if echo "$DOCS_RESPONSE" | grep -q "swagger"; then
    echo -e "${GREEN}✓ API docs available${NC}"
else
    echo -e "${RED}✗ API docs failed${NC}"
    exit 1
fi

# Cleanup
echo ""
echo "9️⃣  Cleanup: Deleting test channel..."
DELETE_RESPONSE=$(curl -s -X DELETE "$BASE_URL/api/v1/channels/$CHANNEL_ID")
if echo "$DELETE_RESPONSE" | grep -q "deleted"; then
    echo -e "${GREEN}✓ Channel deleted${NC}"
else
    echo -e "${RED}✗ Failed to delete channel${NC}"
fi

echo ""
echo "=================================================="
echo -e "${GREEN}✅ All tests passed!${NC}"
echo "=================================================="
echo ""
echo "📊 System Information:"
echo "  - Organization ID: $ORG_ID"
echo "  - API Docs: $BASE_URL/docs"
echo "  - Health Check: $BASE_URL/api/v1/health"
echo "  - Metrics: $BASE_URL/metrics"
echo ""
echo "🚀 Your system is ready to receive webhooks!"
echo ""
echo "Next steps:"
echo "  1. Set your platform API keys in .env"
echo "  2. Set up webhooks with your bot token"
echo "  3. Send messages to your bot"
echo "  4. Query: $BASE_URL/api/v1/organizations/$ORG_ID/messages"
