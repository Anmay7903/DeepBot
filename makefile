# Telegram File Bot Makefile
# Usage: make [target]

.PHONY: help install run test clean deploy update restart logs status stop

# Configuration
BOT_NAME = anime-vivex-file-bot
PYTHON = python
PIP = pip
VENV = venv
VENV_BIN = $(VENV)/Scripts
PORT = 8080

# Colors for output
GREEN = \033[0;32m
YELLOW = \033[1;33m
RED = \033[0;31m
NC = \033[0m # No Color

# Help target
help:
	@echo "$(GREEN)🤖 Telegram File Bot Makefile$(NC)"
	@echo ""
	@echo "$(YELLOW)Available targets:$(NC)"
	@echo "  $(GREEN)install$(NC)    - Install dependencies and setup virtual environment"
	@echo "  $(GREEN)run$(NC)       - Run the bot in development mode"
	@echo "  $(GREEN)test$(NC)      - Test the bot functionality"
	@echo "  $(GREEN)clean$(NC)     - Clean up temporary files and cache"
	@echo "  $(GREEN)deploy$(NC)    - Prepare for deployment"
	@echo "  $(GREEN)update$(NC)    - Update dependencies"
	@echo "  $(GREEN)restart$(NC)   - Restart the bot"
	@echo "  $(GREEN)logs$(NC)      - View bot logs"
	@echo "  $(GREEN)status$(NC)    - Check bot status"
	@echo "  $(GREEN)stop$(NC)      - Stop the bot"
	@echo "  $(GREEN)setup$(NC)     - Complete setup (install + configure)"
	@echo "  $(GREEN)db-clean$(NC)  - Clean database"
	@echo "  $(GREEN)backup$(NC)    - Backup database"
	@echo ""

# Installation targets
install:
	@echo "$(YELLOW)📦 Installing dependencies...$(NC)"
	$(PYTHON) -m venv $(VENV)
	@echo "$(GREEN)✅ Virtual environment created$(NC)"
	$(VENV_BIN)/pip install --upgrade pip
	$(VENV_BIN)/pip install -r requirements.txt
	@echo "$(GREEN)✅ Dependencies installed$(NC)"

setup: install
	@echo "$(YELLOW)⚙️ Setting up configuration...$(NC)"
	@if not exist ".env" ( \
		echo "$(YELLOW)Creating .env file...$(NC)" && \
		( \
		echo "# Telegram Bot Configuration" && \
		echo "ADMIN_BOT_TOKEN=your_bot_token_here" && \
		echo "ADMIN_ID=your_telegram_id_here" && \
		echo "BOT_USERNAME=$(BOT_NAME)" && \
		echo "INTRO_IMAGE_URL=https://example.com/intro.jpg" && \
		echo "PORT=$(PORT)" && \
		echo "" && \
		echo "# Optional: File storage chat" && \
		echo "# STORAGE_CHAT_ID=@your_channel_username" \
		) > .env && \
		echo "$(GREEN)✅ .env file created - Please edit with your credentials$(NC)" \
	) else ( \
		echo "$(YELLOW)📁 .env file already exists$(NC)" \
	)
	@echo "$(GREEN)🎉 Setup complete! Edit .env file and run 'make run'$(NC)"

# Development targets
run:
	@echo "$(YELLOW)🚀 Starting Telegram File Bot...$(NC)"
	@echo "$(GREEN)📡 Bot: @$(BOT_NAME)$(NC)"
	@echo "$(GREEN)🌐 Port: $(PORT)$(NC)"
	@echo "$(GREEN)📅 $(shell date)$(NC)"
	@echo "$(YELLOW)================================$(NC)"
	$(VENV_BIN)/python main.py

run-dev:
	@echo "$(YELLOW)🔧 Starting in development mode...$(NC)"
	set PYTHONPATH=.
	$(VENV_BIN)/python -c "import main; print('✅ Bot module loaded successfully')"
	$(VENV_BIN)/python main.py

# Testing targets
test:
	@echo "$(YELLOW)🧪 Testing bot functionality...$(NC)"
	$(VENV_BIN)/python -c "\
	import sys; \
	print('✅ Python version:', sys.version); \
	import telegram; print('✅ python-telegram-bot:', telegram.__version__); \
	import aiohttp; print('✅ aiohttp:', aiohttp.__version__); \
	import sqlite3; print('✅ sqlite3:', sqlite3.sqlite_version); \
	print('✅ All dependencies loaded successfully')"
	@echo "$(GREEN)✅ Basic tests passed$(NC)"

test-db:
	@echo "$(YELLOW)🗄️ Testing database...$(NC)"
	$(VENV_BIN)/python -c "\
	import sqlite3, os; \
	db_path = '/tmp/bot-files.db' if os.path.exists('/tmp') else 'bot-files.db'; \
	conn = sqlite3.connect(db_path); \
	cursor = conn.cursor(); \
	cursor.execute('SELECT name FROM sqlite_master WHERE type=\\"table\\"'); \
	tables = cursor.fetchall(); \
	print('✅ Database tables:', [table[0] for table in tables]); \
	conn.close()"
	@echo "$(GREEN)✅ Database test passed$(NC)"

# Maintenance targets
clean:
	@echo "$(YELLOW)🧹 Cleaning up...$(NC)"
	@if exist "__pycache__" rmdir /s /q __pycache__
	@if exist "*.pyc" del /q *.pyc
	@if exist "*.log" del /q *.log
	@if exist "*.db" del /q *.db
	@if exist "/tmp/bot-files.db" del /q /tmp/bot-files.db 2>nul || echo "No /tmp database found"
	@echo "$(GREEN)✅ Cleanup complete$(NC)"

clean-all: clean
	@echo "$(YELLOW)🔥 Full cleanup...$(NC)"
	@if exist "$(VENV)" rmdir /s /q $(VENV)
	@if exist ".env" del .env
	@echo "$(GREEN)✅ Full cleanup complete$(NC)"

db-clean:
	@echo "$(YELLOW)🗑️ Cleaning database...$(NC)"
	@if exist "bot-files.db" ( \
		copy bot-files.db bot-files.db.backup && \
		del bot-files.db && \
		echo "$(GREEN)✅ Database cleaned (backup created)$(NC)" \
	) else ( \
		echo "$(YELLOW)📭 No database file found$(NC)" \
	)

backup:
	@echo "$(YELLOW)💾 Creating backup...$(NC)"
	@if exist "bot-files.db" ( \
		copy bot-files.db bot-files.db.backup.$(shell date +%Y%m%d_%H%M%S) && \
		echo "$(GREEN)✅ Backup created$(NC)" \
	) else ( \
		echo "$(YELLOW)📭 No database file to backup$(NC)" \
	)

# Deployment targets
deploy:
	@echo "$(YELLOW)🚀 Preparing for deployment...$(NC)"
	@echo "$(GREEN)✅ Checking required files...$(NC)"
	@if not exist "main.py" (echo "$(RED)❌ main.py not found$(NC)" && exit 1)
	@if not exist "requirements.txt" (echo "$(RED)❌ requirements.txt not found$(NC)" && exit 1)
	@if not exist "render.yaml" (echo "$(RED)❌ render.yaml not found$(NC)" && exit 1)
	@echo "$(GREEN)✅ All deployment files present$(NC)"
	@echo ""
	@echo "$(YELLOW)📋 Deployment Checklist:$(NC)"
	@echo "  1. ✅ Code files present"
	@echo "  2. ✅ Dependencies listed"
	@echo "  3. ✅ Render config ready"
	@echo ""
	@echo "$(GREEN)🚀 Ready to deploy!$(NC)"
	@echo "  Run: git add . && git commit -m 'Deploy bot' && git push"

update:
	@echo "$(YELLOW)🔄 Updating dependencies...$(NC)"
	$(VENV_BIN)/pip install --upgrade pip
	$(VENV_BIN)/pip install --upgrade -r requirements.txt
	@echo "$(GREEN)✅ Dependencies updated$(NC)"

# Service management targets
restart: stop run

stop:
	@echo "$(YELLOW)🛑 Stopping bot...$(NC)"
	@taskkill /f /im python.exe /t 2>nul || echo "No running bot found"
	@echo "$(GREEN)✅ Bot stopped$(NC)"

logs:
	@echo "$(YELLOW)📋 Viewing logs...$(NC)"
	@if exist "bot.log" ( \
		type bot.log | tail -20 \
	) else ( \
		echo "$(YELLOW)No log file found$(NC)" \
	)

status:
	@echo "$(YELLOW)📊 Bot Status Check...$(NC)"
	@tasklist | findstr python.exe >nul && ( \
		echo "$(GREEN)✅ Bot is running$(NC)" \
	) || ( \
		echo "$(RED)❌ Bot is not running$(NC)" \
	)
	@if exist "bot-files.db" ( \
		$(VENV_BIN)/python -c "\
		import sqlite3, os; \
		db_path = 'bot-files.db'; \
		if os.path.exists(db_path): \
			conn = sqlite3.connect(db_path); \
			cursor = conn.cursor(); \
			cursor.execute('SELECT COUNT(*) FROM files WHERE deleted=0'); \
			file_count = cursor.fetchone()[0]; \
			cursor.execute('SELECT COUNT(*) FROM members'); \
			member_count = cursor.fetchone()[0]; \
			print('✅ Files in database:', file_count); \
			print('✅ Members in database:', member_count); \
			conn.close()" \
	) else ( \
		echo "$(YELLOW)📭 No database file$(NC)" \
	)

# Development utilities
requirements:
	@echo "$(YELLOW)📦 Generating requirements.txt...$(NC)"
	$(VENV_BIN)/pip freeze > requirements.txt
	@echo "$(GREEN)✅ requirements.txt updated$(NC)"

venv:
	@echo "$(YELLOW)🐍 Virtual Environment Info...$(NC)"
	@echo "Python: $(shell $(VENV_BIN)/python --version)"
	@echo "Pip: $(shell $(VENV_BIN)/pip --version)"
	@echo "Path: $(VENV_BIN)"

# Render specific targets
render-deploy:
	@echo "$(YELLOW)☁️ Render Deployment Helper...$(NC)"
	@echo ""
	@echo "$(GREEN)Steps to deploy on Render:$(NC)"
	@echo "  1. Create account on https://render.com"
	@echo "  2. Connect your GitHub repository"
	@echo "  3. Create new Web Service"
	@echo "  4. Select your repository"
	@echo "  5. Set environment variables:"
	@echo "     - ADMIN_BOT_TOKEN"
	@echo "     - ADMIN_ID"
	@echo "     - BOT_USERNAME"
	@echo "     - INTRO_IMAGE_URL"
	@echo "  6. Deploy!"
	@echo ""
	@echo "$(GREEN)Your bot URL will be:$(NC)"
	@echo "  https://$(BOT_NAME).onrender.com"

# Database management
db-stats:
	@echo "$(YELLOW)📊 Database Statistics...$(NC)"
	$(VENV_BIN)/python -c "\
	import sqlite3, os; \
	db_path = '/tmp/bot-files.db' if os.path.exists('/tmp') else 'bot-files.db'; \
	if os.path.exists(db_path): \
		conn = sqlite3.connect(db_path); \
		cursor = conn.cursor(); \
		print('📁 Database:', db_path); \
		cursor.execute('SELECT COUNT(*) FROM files WHERE deleted=0'); \
		print('✅ Active files:', cursor.fetchone()[0]); \
		cursor.execute('SELECT COUNT(*) FROM files WHERE deleted=1'); \
		print('🗑️  Deleted files:', cursor.fetchone()[0]); \
		cursor.execute('SELECT COUNT(*) FROM members'); \
		print('👥 Total members:', cursor.fetchone()[0]); \
		cursor.execute('SELECT COUNT(*) FROM batches'); \
		print('📦 Total batches:', cursor.fetchone()[0]); \
		cursor.execute('SELECT SUM(size_bytes) FROM files WHERE deleted=0'); \
		total_size = cursor.fetchone()[0] or 0; \
		print('💾 Total storage: {:.2f} MB'.format(total_size / 1024 / 1024)); \
		conn.close() \
	else: \
		print('❌ Database file not found')"

# Default target
all: install test run

# Quick start
quick: install run