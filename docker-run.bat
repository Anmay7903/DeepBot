@echo off
chcp 65001 >nul
title Telegram File Bot Docker Manager

echo 🤖 Telegram File Bot Docker Manager
echo.

if "%1"=="" (
    echo Usage: docker-run.bat [command]
    echo.
    echo Commands:
    echo   build     - Build Docker image
    echo   up        - Start in development mode
    echo   up-prod   - Start in production mode
    echo   down      - Stop bot
    echo   logs      - View logs
    echo   restart   - Restart bot
    echo   status    - Check status
    echo   shell     - Open shell in container
    echo   clean     - Clean up Docker resources
    echo   update    - Update and restart bot
    goto :eof
)

if "%1"=="build" (
    echo 🔨 Building Docker image...
    docker build -t anime-vivex-bot .
    goto :eof
)

if "%1"=="up" (
    echo 🚀 Starting bot in development mode...
    docker-compose -f docker-compose.yml up -d
    goto :eof
)

if "%1"=="up-prod" (
    echo 🚀 Starting bot in production mode...
    docker-compose -f docker-compose.prod.yml up -d
    goto :eof
)

if "%1"=="down" (
    echo 🛑 Stopping bot...
    docker-compose down
    goto :eof
)

if "%1"=="logs" (
    echo 📋 Showing logs...
    docker-compose logs -f
    goto :eof
)

if "%1"=="restart" (
    echo 🔄 Restarting bot...
    docker-compose restart
    goto :eof
)

if "%1"=="status" (
    echo 📊 Container status:
    docker-compose ps
    goto :eof
)

if "%1"=="shell" (
    echo 🐚 Opening shell in container...
    docker-compose exec telegram-bot bash
    goto :eof
)

if "%1"=="clean" (
    echo 🧹 Cleaning up Docker resources...
    docker-compose down -v
    docker system prune -f
    goto :eof
)

if "%1"=="update" (
    echo 🔄 Updating bot...
    docker-compose down
    docker-compose build --no-cache
    docker-compose up -d
    goto :eof
)

echo ❌ Unknown command: %1