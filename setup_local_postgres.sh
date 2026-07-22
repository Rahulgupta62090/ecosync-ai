#!/bin/bash
# Setup local PostgreSQL for EcoSync

echo "=========================================="
echo "  EcoSync - Local PostgreSQL Setup"
echo "=========================================="

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker first:"
    echo "   https://www.docker.com/products/docker-desktop"
    exit 1
fi

echo "✅ Docker found"

# Check if container already exists
if docker ps -a --format '{{.Names}}' | grep -q '^ecosync-postgres$'; then
    echo "⚠️  Container 'ecosync-postgres' already exists"
    read -p "Do you want to remove it and create fresh? (y/n): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "🗑️  Removing old container..."
        docker stop ecosync-postgres 2>/dev/null
        docker rm ecosync-postgres 2>/dev/null
    else
        echo "Starting existing container..."
        docker start ecosync-postgres
        echo "✅ PostgreSQL is running!"
        exit 0
    fi
fi

# Create new PostgreSQL container
echo "🐳 Creating PostgreSQL container..."
docker run --name ecosync-postgres \
    -e POSTGRES_USER=ecosync \
    -e POSTGRES_PASSWORD=ecosync123 \
    -e POSTGRES_DB=ecosync \
    -p 5432:5432 \
    -d postgres:15

# Wait for PostgreSQL to be ready
echo "⏳ Waiting for PostgreSQL to start..."
sleep 3

# Test connection
if docker exec ecosync-postgres pg_isready -U ecosync > /dev/null 2>&1; then
    echo "✅ PostgreSQL is ready!"
else
    echo "⚠️  PostgreSQL is starting... (this may take a few more seconds)"
    sleep 3
fi

echo ""
echo "=========================================="
echo "  ✅ Setup Complete!"
echo "=========================================="
echo ""
echo "📝 Next steps:"
echo ""
echo "1. Update your .env file with these values:"
echo ""
echo "   POSTGRES_USER=ecosync"
echo "   POSTGRES_PASSWORD=ecosync123"
echo "   POSTGRES_DB=ecosync"
echo "   POSTGRES_HOST=localhost"
echo "   POSTGRES_PORT=5432"
echo ""
echo "2. Run the demo:"
echo "   python quick_demo_small_data.py"
echo ""
echo "📊 Container management:"
echo "   Start:  docker start ecosync-postgres"
echo "   Stop:   docker stop ecosync-postgres"
echo "   Remove: docker rm -f ecosync-postgres"
echo "   Logs:   docker logs ecosync-postgres"
echo ""
