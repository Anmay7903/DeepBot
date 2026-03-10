#!/bin/bash

# Telegram File Bot Docker Runner
set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Functions
log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date +'%M:%S')] $1${NC}"
}

error() {
    echo -e "${RED}[$(date +'%M:%S')] ERROR: $1${NC}"
}

# Check if .env exists
if [ ! -f .env ]; then
    error ".env file not found. Creating from template..."
    cat > .env << EOF
# Telegram Bot Configuration
ADMIN_BOT_TOKEN=your_bot_token_here
ADMIN_ID=your_telegram_id_here
BOT_USERNAME=ANIME_VIVEX_BOT
INTRO_IMAGE_URL=https://example.com/intro.jpg

# Docker Specific
PORT=8080
LOG_LEVEL=INFO
EOF
    warn "Please edit .env file with your actual credentials"
    exit 1
fi

# Load environment variables
export $(grep -v '^#' .env | xargs)

case "$1" in
    "build")
        log "Building Docker image..."
        docker build -t anime-vivex-bot .
        ;;
    "up")
        log "Starting bot in development mode..."
        docker-compose -f docker-compose.yml up -d
        ;;
    "up-prod")
        log "Starting bot in production mode..."
        docker-compose -f docker-compose.prod.yml up -d
        ;;
    "down")
        log "Stopping bot..."
        docker-compose down
        ;;
    "logs")
        docker-compose logs -f
        ;;
    "restart")
        log "Restarting bot..."
        docker-compose restart
        ;;
    "status")
        log "Container status:"
        docker-compose ps
        ;;
    "shell")
        log "Opening shell in container..."
        docker-compose exec telegram-bot bash
        ;;
    "clean")
        log "Cleaning up Docker resources..."
        docker-compose down -v
        docker system prune -f
        ;;
    "update")
        log "Updating bot..."
        docker-compose down
        docker-compose build --no-cache
        docker-compose up -d
        ;;
    *)
        echo "Usage: $0 {build|up|up-prod|down|logs|restart|status|shell|clean|update}"
        echo ""
        echo "Commands:"
        echo "  build     - Build Docker image"
        echo "  up        - Start in development mode"
        echo "  up-prod   - Start in production mode"
        echo "  down      - Stop bot"
        echo "  logs      - View logs"
        echo "  restart   - Restart bot"
        echo "  status    - Check status"
        echo "  shell     - Open shell in container"
        echo "  clean     - Clean up Docker resources"
        echo "  update    - Update and restart bot"
        exit 1
        ;;
esac