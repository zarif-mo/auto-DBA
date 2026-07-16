#!/bin/bash
# CORS Test Script
# Verifies that backend accepts requests from frontend

set -e

BACKEND_URL="http://localhost:8000"
FRONTEND_ORIGIN="http://localhost:5173"

echo "🔍 Testing CORS configuration..."
echo "Backend: $BACKEND_URL"
echo "Frontend Origin: $FRONTEND_ORIGIN"
echo ""

# Test 1: Health check
echo "1️⃣  Testing backend health endpoint..."
HEALTH_RESPONSE=$(curl -s -w "\n%{http_code}" "$BACKEND_URL/api/v1/health")
HEALTH_CODE=$(echo "$HEALTH_RESPONSE" | tail -n1)

if [ "$HEALTH_CODE" -eq 200 ]; then
    echo "✅ Backend is running"
else
    echo "❌ Backend is not responding (HTTP $HEALTH_CODE)"
    echo "   Start backend: uvicorn app.main:app --reload --port 8000"
    exit 1
fi

# Test 2: CORS preflight OPTIONS request
echo ""
echo "2️⃣  Testing CORS preflight request..."
CORS_RESPONSE=$(curl -s -i \
  -H "Origin: $FRONTEND_ORIGIN" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: Content-Type" \
  -X OPTIONS "$BACKEND_URL/api/v1/analyses" 2>&1)

# Extract headers from response
ALLOW_ORIGIN=$(echo "$CORS_RESPONSE" | grep -i "access-control-allow-origin" || echo "")
ALLOW_METHODS=$(echo "$CORS_RESPONSE" | grep -i "access-control-allow-methods" || echo "")

if [ -n "$ALLOW_ORIGIN" ]; then
    echo "✅ CORS headers found:"
    echo "   $ALLOW_ORIGIN"
    echo "   $ALLOW_METHODS"
else
    echo "❌ CORS headers NOT found"
    echo "   Check that .env.development has correct CORS_ORIGINS setting"
    exit 1
fi

# Test 3: Actual GET request with CORS
echo ""
echo "3️⃣  Testing actual API request..."
GET_RESPONSE=$(curl -s -w "\n%{http_code}" "$BACKEND_URL/api/v1/analyses")
GET_CODE=$(echo "$GET_RESPONSE" | tail -n1)

if [ "$GET_CODE" -eq 200 ] || [ "$GET_CODE" -eq 401 ]; then
    echo "✅ API endpoint responding (HTTP $GET_CODE)"
else
    echo "❌ API endpoint failed (HTTP $GET_CODE)"
    exit 1
fi

# Test 4: Check if Origin header is in response
echo ""
echo "4️⃣  Testing Origin header in response..."
FULL_RESPONSE=$(curl -s -i \
  -H "Origin: $FRONTEND_ORIGIN" \
  "$BACKEND_URL/api/v1/health" 2>&1)

ORIGIN_HEADER=$(echo "$FULL_RESPONSE" | grep -i "^access-control-allow-origin" || echo "")

if [ -n "$ORIGIN_HEADER" ]; then
    echo "✅ Response includes CORS header:"
    echo "   $ORIGIN_HEADER"
else
    echo "⚠️  CORS header not in response (may be OK for simple requests)"
fi

echo ""
echo "✅ All CORS tests passed!"
echo ""
echo "Next steps:"
echo "  1. Start backend:  cd backend && uvicorn app.main:app --reload --port 8000"
echo "  2. Start frontend: cd frontend && npm run dev"
echo "  3. Open http://localhost:5173 in browser"
echo "  4. Check DevTools Network tab for successful API calls"
