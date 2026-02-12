#!/bin/bash

# SwarmMind - Vultr Deployment Script
# Track 3: Robotic Interaction and Task Execution
# Multi-Robot Negotiation Through AI Dialogue

set -e

echo "=========================================="
echo "  SwarmMind - Vultr Deployment"
echo "  Autonomous Robot Negotiation"
echo "=========================================="

# Check for required environment variable
if [ -z "$GEMINI_API_KEY" ]; then
    echo "Error: GEMINI_API_KEY environment variable is not set"
    echo "Please set it with: export GEMINI_API_KEY=your_key_here"
    exit 1
fi

# Create .env file for docker-compose
echo "GEMINI_API_KEY=$GEMINI_API_KEY" > .env
echo "Created .env file with Gemini API key"

# Build and start containers
echo ""
echo "Building Docker containers..."
docker-compose build --no-cache

echo ""
echo "Starting services..."
docker-compose up -d

echo ""
echo "Waiting for services to be healthy..."
sleep 10

# Check health
echo ""
echo "Checking backend health..."
if curl -s http://localhost:8000/health | grep -q "healthy"; then
    echo "Backend is healthy!"
else
    echo "Warning: Backend health check failed"
fi

echo ""
echo "=========================================="
echo "  Deployment Complete!"
echo "=========================================="
echo ""
echo "Access the application at:"
echo "  - Frontend: http://localhost (or your server IP)"
echo "  - Backend API: http://localhost:8000"
echo ""
echo "To view logs: docker-compose logs -f"
echo "To stop: docker-compose down"
echo ""
