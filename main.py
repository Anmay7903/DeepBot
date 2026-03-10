"""
Telegram File Sharing Bot - Admin Only for Render Deployment
Features:
- Admin upload bot only
- Enhanced for Render hosting with proper process management
- Auto-restart functionality
- Improved large file support (up to 2GB)
- Firebase Realtime Database for member tracking
- File deletion functionality
- Better error handling
- Enhanced member tracking
- Auto-delete only file sharing messages (not admin commands)
- New file ID format (ANMAY-XXXXXX)
- Batch file support
- Members and batch files commands
- NEW: Rename command, files with range, zip batch creation
- NEW: Channel verification system (users must join channels to access files)
- NEW: /channel command to add required channels
- NEW: /removechannel command to remove channels
- NEW: /broadcast command to send messages to all users

Requirements:
- Python 3.10+
- python-telegram-bot v20+ (asyncio interface)
- firebase-admin

Install:
    pip install python-telegram-bot firebase-admin --upgrade

Environment Variables (set in Render dashboard or .env file):
- ADMIN_BOT_TOKEN: Token for admin bot (file upload)
- ADMIN_ID: Your Telegram user ID
- STORAGE_CHAT_ID: Optional, for storing files
- BOT_USERNAME: Your bot username
- INTRO_IMAGE_URL: URL for intro image
- PORT: Port for web server (Render requirement)
- FIREBASE_CREDENTIALS: JSON string of Firebase service account credentials
- FIREBASE_DB_URL: Your Firebase Realtime Database URL

Run:
    python main.py
"""

import asyncio
import logging
import time
import os
import sys
import json
import random
import string
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file

import firebase_admin
from firebase_admin import credentials, db

# Firebase initialization
def init_firebase():
    """Initialize Firebase Admin SDK with enhanced error handling"""
    try:
        # Get Firebase credentials from environment variable
        firebase_creds_json = os.environ.get("FIREBASE_CREDENTIALS")
        firebase_db_url = os.environ.get("FIREBASE_DB_URL")
        
        logger.info(f"Firebase DB URL: {firebase_db_url}")
        logger.info(f"Firebase Creds Available: {bool(firebase_creds_json)}")
        
        if not firebase_creds_json:
            logger.error("FIREBASE_CREDENTIALS environment variable is missing")
            return False
            
        if not firebase_db_url:
            logger.error("FIREBASE_DB_URL environment variable is missing")
            return False
        
        # Parse the JSON credentials with error handling
        try:
            firebase_creds_dict = json.loads(firebase_creds_json)
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in FIREBASE_CREDENTIALS: {e}")
            return False
        
        # Check required fields in credentials
        required_fields = ['type', 'project_id', 'private_key_id', 'private_key', 'client_email', 'client_id']
        for field in required_fields:
            if field not in firebase_creds_dict:
                logger.error(f"Missing required field in Firebase credentials: {field}")
                return False
        
        # Initialize Firebase app
        if not firebase_admin._apps:
            cred = credentials.Certificate(firebase_creds_dict)
            firebase_admin.initialize_app(cred, {
                'databaseURL': firebase_db_url
            })
            logger.info("Firebase app initialized successfully")
        
        # Test database connection
        test_ref = db.reference('/test_connection')
        test_ref.set({'test': True, 'timestamp': time.time()})
        test_ref.delete()
        
        logger.info("Firebase initialized and tested successfully")
        return True
        
    except Exception as e:
        logger.error(f"Firebase initialization error: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

# Firebase database reference
def get_db_ref(path=None):
    """Get Firebase database reference"""
    try:
        ref = db.reference(path) if path else db.reference()
        return ref
    except Exception as e:
        logger.error(f"Error getting database reference: {e}")
        return None

from telegram import Update, Document, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.helpers import escape_markdown
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters, CallbackQueryHandler
from telegram.error import TelegramError, BadRequest

# -----------------------------
# CONFIG - from environment variables
# -----------------------------
ADMIN_BOT_TOKEN = os.environ.get("ADMIN_BOT_TOKEN", "8354069382:AAEWNExt6x8Jn6hGVPkCW36xRpJxFPtqC3U")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "6988262404"))
STORAGE_CHAT_ID = os.environ.get("STORAGE_CHAT_ID", None)
STORAGE_CHAT_ID = int(STORAGE_CHAT_ID) if STORAGE_CHAT_ID else None
BOT_USERNAME = os.environ.get("BOT_USERNAME", "ANIME_VIVEX_BOT")
INTRO_IMAGE_URL = os.environ.get("INTRO_IMAGE_URL", "https://amvverse-anime-card.pages.dev/telegram.jpg")
PORT = int(os.environ.get("PORT", "8080"))
FIREBASE_DB_URL = os.environ.get("FIREBASE_DB_URL", "https://tg-render-firebase-database-default-rtdb.firebaseio.com/")

# Default channel to check (the main channel)
DEFAULT_CHANNEL = "amvverse_updates"  # Without @

# Auto-restart settings
MAX_RESTART_ATTEMPTS = 10
RESTART_DELAY = 5  # seconds

# File size limits (Telegram bot API limit is ~2GB)
MAX_FILE_SIZE = 100 * 1024 * 1024 * 1024  # 2 GB in bytes

# Auto-delete settings (2 minutes for copyright reasons) - ONLY FOR FILE SHARING
AUTO_DELETE_DELAY = 2 * 60  # 2 minutes in seconds

# New ID settings
ID_PREFIX = "ANMAY"
ID_LENGTH = 20  # Length of random part after prefix

# -----------------------------
# Enhanced ID Generation - FIXED VERSION
# -----------------------------
def generate_short_id():
    """Generate a unique short ID with prefix (ANMAY-XXXXXX)"""
    while True:
        # Generate random alphanumeric string
        characters = string.ascii_uppercase + string.digits
        random_part = ''.join(random.choices(characters, k=ID_LENGTH))
        short_id = f"{ID_PREFIX}-{random_part}"
        
        # Check if ID already exists in database
        if not get_file_by_short_id(short_id) and not get_batch_by_short_id(short_id):
            return short_id

def get_file_by_short_id(short_id: str):
    """Get file record by short ID"""
    try:
        ref = get_db_ref(f"files/{short_id}")
        file_data = ref.get()
        if file_data and isinstance(file_data, dict) and not file_data.get('deleted', False):
            file_data['short_id'] = short_id  # Add short_id to the data
            return file_data
        return None
    except Exception as e:
        logger.error(f"Error getting file by short ID: {e}")
        return None

def get_batch_by_short_id(short_id: str):
    """Get batch record by short ID"""
    try:
        ref = get_db_ref(f"batches/{short_id}")
        batch_data = ref.get()
        if batch_data and isinstance(batch_data, dict):
            batch_data['batch_id'] = short_id  # Add batch_id to the data
            return batch_data
        return None
    except Exception as e:
        logger.error(f"Error getting batch by short ID: {e}")
        return None

# -----------------------------
# Logging (Render-safe + local fallback)
# -----------------------------
handlers = [logging.StreamHandler(sys.stdout)]

try:
    # Try local file logging (works when running locally)
    handlers.append(logging.FileHandler("bot.log"))
except PermissionError:
    # On Render, fall back to /tmp if needed
    try:
        handlers.append(logging.FileHandler("/tmp/bot.log"))
    except Exception:
        pass  # stdout only if file not possible

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=handlers
)
logger = logging.getLogger(__name__)

# Prevent token leakage in logs
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)

# -----------------------------
# Database helpers with error handling - ENHANCED FIREBASE VERSION
# -----------------------------
def init_db():
    """Initialize database with proper error handling"""
    try:
        # Initialize Firebase
        if not init_firebase():
            logger.error("Failed to initialize Firebase database")
            return False
        
        logger.info("Firebase database initialized successfully")
        return True
        
    except Exception as e:
        logger.error(f"Database initialization error: {e}")
        return False

def insert_file(tg_file_id: str, origin_filename: str, size_bytes: int, uploader_id: int, stored_chat_id: int, stored_message_id: int) -> str:
    """Insert file and return short_id"""
    try:
        short_id = generate_short_id()
        file_data = {
            'tg_file_id': str(tg_file_id),
            'origin_filename': str(origin_filename) if origin_filename else "unknown",
            'size_bytes': int(size_bytes) if size_bytes else 0,
            'uploader_id': int(uploader_id),
            'stored_chat_id': int(stored_chat_id),
            'stored_message_id': int(stored_message_id),
            'created_at': int(time.time()),
            'deleted': False
        }
        
        ref = get_db_ref(f"files/{short_id}")
        ref.set(file_data)
        logger.info(f"File inserted with short_id: {short_id}")
        return short_id
    except Exception as e:
        logger.error(f"Error inserting file: {e}")
        return None

def get_file_record_by_short_id(short_id: str):
    """Get file record by short ID"""
    return get_file_by_short_id(short_id)

def get_file_record_by_id(fid: int):
    """Get file record by internal ID (for backward compatibility)"""
    try:
        # In Firebase, we don't have numeric IDs, so we need to search all files
        ref = get_db_ref("files")
        all_files = ref.get()
        
        if all_files and isinstance(all_files, dict):
            for short_id, file_data in all_files.items():
                if file_data and isinstance(file_data, dict) and not file_data.get('deleted', False):
                    # Create a pseudo-ID based on timestamp for compatibility
                    pseudo_id = hash(short_id) % 1000000
                    if pseudo_id == fid:
                        file_data['short_id'] = short_id
                        return file_data
        return None
    except Exception as e:
        logger.error(f"Error getting file record by ID: {e}")
        return None

def get_all_files():
    """Get all non-deleted files"""
    try:
        ref = get_db_ref("files")
        all_files = ref.get()
        files_list = []
        
        if all_files and isinstance(all_files, dict):
            for short_id, file_data in all_files.items():
                if (file_data and 
                    isinstance(file_data, dict) and 
                    not file_data.get('deleted', False)):
                    file_data['short_id'] = short_id
                    files_list.append(file_data)
        
        # Sort by creation time (newest first)
        files_list.sort(key=lambda x: x.get('created_at', 0), reverse=True)
        return files_list
    except Exception as e:
        logger.error(f"Error getting all files: {e}")
        return []

def mark_deleted(short_id: str):
    """Mark file as deleted by short ID"""
    try:
        ref = get_db_ref(f"files/{short_id}")
        ref.update({'deleted': True})
        logger.info(f"File {short_id} marked as deleted")
        return True
    except Exception as e:
        logger.error(f"Error marking file as deleted: {e}")
        return False

def create_batch(file_ids: list, batch_name: str, uploader_id: int) -> str:
    """Create a batch and return batch ID"""
    try:
        batch_id = generate_short_id()
        batch_data = {
            'file_ids': file_ids,
            'batch_name': batch_name,
            'uploader_id': uploader_id,
            'created_at': int(time.time())
        }
        
        ref = get_db_ref(f"batches/{batch_id}")
        ref.set(batch_data)
        logger.info(f"Batch created with ID: {batch_id}")
        return batch_id
    except Exception as e:
        logger.error(f"Error creating batch: {e}")
        return None

def get_batch_files(batch_id: str):
    """Get all files in a batch"""
    try:
        batch_record = get_batch_by_short_id(batch_id)
        if not batch_record:
            return []
        
        file_ids = batch_record.get('file_ids', [])
        files = []
        for file_id in file_ids:
            file_record = get_file_record_by_short_id(file_id)
            if file_record:
                files.append(file_record)
        
        return files
    except Exception as e:
        logger.error(f"Error getting batch files: {e}")
        return []

def update_file_name(short_id: str, new_name: str):
    """Update file name in database"""
    try:
        ref = get_db_ref(f"files/{short_id}")
        ref.update({'origin_filename': new_name})
        logger.info(f"File {short_id} renamed to: {new_name}")
        return True
    except Exception as e:
        logger.error(f"Error updating file name: {e}")
        return False

def update_batch_name(batch_id: str, new_name: str):
    """Update batch name in database"""
    try:
        ref = get_db_ref(f"batches/{batch_id}")
        ref.update({'batch_name': new_name})
        logger.info(f"Batch {batch_id} renamed to: {new_name}")
        return True
    except Exception as e:
        logger.error(f"Error updating batch name: {e}")
        return False

# -----------------------------
# Channel Management Functions
# -----------------------------
def get_required_channels():
    """Get all required channels from database"""
    try:
        ref = get_db_ref("channels")
        channels = ref.get()
        if channels and isinstance(channels, dict):
            return channels
        # If no channels in DB, return default channel
        return {DEFAULT_CHANNEL: {"username": DEFAULT_CHANNEL, "added_at": int(time.time())}}
    except Exception as e:
        logger.error(f"Error getting required channels: {e}")
        return {DEFAULT_CHANNEL: {"username": DEFAULT_CHANNEL, "added_at": int(time.time())}}

def add_channel(username: str):
    """Add a required channel"""
    try:
        # Remove @ if present
        username = username.replace('@', '').strip()
        
        ref = get_db_ref(f"channels/{username}")
        channel_data = {
            'username': username,
            'added_at': int(time.time())
        }
        ref.set(channel_data)
        logger.info(f"Channel added: {username}")
        return True
    except Exception as e:
        logger.error(f"Error adding channel: {e}")
        return False

def remove_channel(username: str):
    """Remove a required channel"""
    try:
        # Remove @ if present
        username = username.replace('@', '').strip()
        
        ref = get_db_ref(f"channels/{username}")
        ref.delete()
        logger.info(f"Channel removed: {username}")
        return True
    except Exception as e:
        logger.error(f"Error removing channel: {e}")
        return False

async def check_user_joined_channels(user_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Check if user has joined all required channels"""
    try:
        channels = get_required_channels()
        not_joined = []
        
        for username, data in channels.items():
            try:
                # Try to get chat member status
                member = await context.bot.get_chat_member(chat_id=f"@{username}", user_id=user_id)
                
                # Check if user is member, administrator, or creator
                if member.status in ['member', 'administrator', 'creator']:
                    continue
                else:
                    not_joined.append(username)
            except Exception as e:
                logger.error(f"Error checking channel {username}: {e}")
                # If we can't check, assume they haven't joined
                not_joined.append(username)
        
        return not_joined
    except Exception as e:
        logger.error(f"Error in check_user_joined_channels: {e}")
        return [DEFAULT_CHANNEL]  # Return default channel if error

def get_channel_link(username: str):
    """Get channel invite link"""
    return f"https://t.me/{username}"

# -----------------------------
# Member management functions
# -----------------------------
def get_all_members():
    """Get all members from Firebase database"""
    try:
        ref = get_db_ref("members")
        members = ref.get()
        if members and isinstance(members, dict):
            return members
        return {}
    except Exception as e:
        logger.error(f"Error getting all members: {e}")
        return {}

def get_members_count():
    """Get total number of members from Firebase database"""
    try:
        members = get_all_members()
        return len(members)
    except Exception as e:
        logger.error(f"Error getting members count: {e}")
        return 0

def add_member(user_id: int, username: str, first_name: str):
    """Add a new member to Firebase database"""
    try:
        member_data = {
            'username': str(username) if username else "unknown",
            'first_name': str(first_name) if first_name else "Unknown",
            'joined_at': int(time.time())
        }
        
        ref = get_db_ref(f"members/{user_id}")
        ref.set(member_data)
        logger.info(f"Member added: {user_id}")
        return True
    except Exception as e:
        logger.error(f"Error adding member: {e}")
        return False

def get_all_user_ids():
    """Get all user IDs from database for broadcasting"""
    try:
        members = get_all_members()
        return list(members.keys())
    except Exception as e:
        logger.error(f"Error getting all user IDs: {e}")
        return []

# -----------------------------
# Auto-delete functionality (ONLY FOR FILE SHARING)
# -----------------------------
async def auto_delete_message(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int):
    """Auto-delete a message after the specified delay"""
    await asyncio.sleep(AUTO_DELETE_DELAY)
    try:
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
        logger.info(f"Auto-deleted message {message_id} in chat {chat_id}")
    except Exception as e:
        logger.error(f"Failed to auto-delete message {message_id}: {e}")

# -----------------------------
# Utility functions
# -----------------------------
def human_size(n: int) -> str:
    step = 1024
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size = float(n)
    while size >= step and i < len(units) - 1:
        size /= step
        i += 1
    return f"{size:.2f} {units[i]}"

def format_timestamp(timestamp: int) -> str:
    from datetime import datetime
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")

def build_caption(filename: str, size_bytes: int) -> str:
    import html
    size_hr = human_size(size_bytes)
    channel_invite = "https://t.me/+SJcUauglTx4yNGQ1"
    safe_filename = html.escape(filename)
    safe_size = html.escape(size_hr)
    caption = (
        f"📂 𝙵𝙸𝙻𝙴𝙽𝙰𝙼𝙴 : {safe_filename}\n\n"
        f"⚙️ 𝚂𝙸𝚉𝙴 : {safe_size}\n\n"
        f"𝙹𝙾𝙸𝙽 𝚄𝙿𝙳𝙰𝚃𝙴𝚂 <a href=\"{channel_invite}\">𝙲𝙷𝙰𝙽𝙽𝙴𝙻</a>\n\n"
        f"⚠️ <b>𝙸𝙼𝙿𝙾𝚁𝚃𝙰𝙽𝚃:</b> 𝙿𝚕𝚎𝚊𝚜𝚎 𝚏𝚘𝚛𝚠𝚊𝚛𝚍 𝚏𝚒𝚕𝚎𝚜 𝚝𝚘 𝚢𝚘𝚞𝚛 𝚜𝚊𝚟𝚎𝚍 𝚌𝚑𝚊𝚝 𝚏𝚘𝚕𝚍𝚎𝚛 𝚏𝚘𝚛 𝚙𝚎𝚛𝚖𝚊𝚗𝚎𝚗𝚝 𝚊𝚌𝚌𝚎𝚜𝚜. "
        f"𝚃𝚑𝚒𝚜 𝚌𝚑𝚊𝚝 𝚖𝚎𝚜𝚜𝚊𝚐𝚎 𝚠𝚒𝚕𝚕 𝚋𝚎 𝚊𝚞𝚝𝚘𝚖𝚊𝚝𝚒𝚌𝚊𝚕𝚕𝚢 𝚍𝚎𝚕𝚎𝚝𝚎𝚍 𝚒𝚗 2 𝚖𝚒𝚗𝚞𝚝𝚎𝚜 𝚍𝚞𝚎 𝚝𝚘 𝚌𝚘𝚙𝚢𝚛𝚒𝚐𝚑𝚝 𝚛𝚎𝚊𝚜𝚘𝚗𝚜."
    )
    return caption

def parse_range(range_str: str, max_value: int):
    """Parse range string like '50' or '25-42' and return start, end indices"""
    try:
        if '-' in range_str:
            parts = range_str.split('-')
            if len(parts) == 2:
                start = int(parts[0].strip()) - 1  # Convert to 0-based index
                end = int(parts[1].strip())  # Keep as 1-based for display
                
                # Validate range
                if start < 0 or end > max_value or start >= end:
                    return None, None, "Invalid range. Please provide valid start and end numbers."
                
                return start, end, None
            else:
                return None, None, "Invalid range format. Use 'start-end' or single number."
        else:
            # Single number - return first N files
            count = int(range_str.strip())
            if count <= 0 or count > max_value:
                return None, None, f"Invalid count. Please provide a number between 1 and {max_value}."
            
            return 0, count, None
    except ValueError:
        return None, None, "Invalid range format. Please provide numbers only."

# -----------------------------
# Web server for Render compatibility - FIXED PORT 8080
# -----------------------------
from aiohttp import web

async def health_check(request):
    """Health check endpoint for Render"""
    return web.Response(text="OK", status=200)

async def start_web_server():
    """Start a simple web server to keep the app alive on Render"""
    app = web.Application()
    app.router.add_get('/health', health_check)
    app.router.add_get('/', health_check)
    
    runner = web.AppRunner(app)
    await runner.setup()
    
    # Try port 8080 first, then fallback to other ports
    ports_to_try = [8080, 8081, 8082, 3000, 5000]
    
    for port in ports_to_try:
        try:
            site = web.TCPSite(runner, '0.0.0.0', port)
            await site.start()
            logger.info(f"✅ Web server started successfully on port {port}")
            return port
        except OSError as e:
            if e.errno == 98:  # Address already in use
                logger.warning(f"Port {port} is already in use, trying next port...")
                continue
            else:
                logger.error(f"Failed to start web server on port {port}: {e}")
                raise
    
    # If all specific ports fail, let OS choose any available port
    try:
        site = web.TCPSite(runner, '0.0.0.0', 0)
        await site.start()
        actual_port = site._server.sockets[0].getsockname()[1]
        logger.info(f"✅ Web server started on OS-assigned port {actual_port}")
        return actual_port
    except Exception as e:
        logger.error(f"Failed to start web server on any port: {e}")
        logger.warning("Continuing without web server...")
        return None

# -----------------------------
# Bot Handlers - ENHANCED WITH NEW COMMANDS
# -----------------------------
async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    args = context.args
    
    # Track new member in database
    add_member(user.id, user.username or "unknown", user.first_name or "Unknown")
    
    # Create keyboard buttons for public commands
    keyboard = [
        [InlineKeyboardButton("👨‍💻 𝚂𝚄𝙿𝙿𝙾𝚁𝚃", callback_data="support"),
         InlineKeyboardButton("📢 𝙹𝙾𝙸𝙽 𝙲𝙷𝙰𝙽𝙽𝙴𝙻", url="https://t.me/+SJcUauglTx4yNGQ1")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    if not args:
        intro_text = f"""
🎭 <b>𝙷𝚎𝚕𝚕𝚘 {user.first_name}!</b> 🎭

‎✦ 𝚆𝚎𝚕𝚌𝚘𝚖𝚎 𝚝𝚘 𝙰𝙼𝚅 𝚅𝙴𝚁𝚂𝙴 𝙱𝙾𝚃! ✦ 

↓ <b> 𝐊𝐄𝐘 𝐅𝐄𝐀𝐓𝐔𝐑𝐄𝐒:</b>
‎• 𝙻𝚊𝚝𝚎𝚜𝚝 𝚊𝚍𝚟𝚊𝚗𝚌𝚎𝚍 𝚊𝚗𝚍 𝚙𝚘𝚠𝚎𝚛𝚏𝚞𝚕 𝚏𝚒𝚕𝚎 𝚜𝚝𝚘𝚛𝚎 𝚋𝚘𝚝 + 𝚍𝚘𝚠𝚗𝚕𝚘𝚊𝚍 𝚕𝚒𝚗𝚔 𝚏𝚎𝚊𝚝𝚞𝚛𝚎 + 𝚄𝚁𝙻 𝚜𝚑𝚘𝚛𝚝𝚎𝚗𝚎𝚛 𝚜𝚞𝚙𝚙𝚘𝚛𝚝 + 𝚊𝚞𝚝𝚘 𝚍𝚎𝚕𝚎𝚝𝚎 𝚜𝚞𝚙𝚙𝚘𝚛𝚝 𝚊𝚗𝚍 𝚋𝚎𝚜𝚝 𝚙𝚎𝚛𝚏𝚘𝚛𝚖𝚊𝚗𝚌𝚎
‎
‎➥ 𝙹𝚘𝚒𝚗 𝚘𝚞𝚛 𝚌𝚑𝚊𝚗𝚗𝚎𝚕 𝚏𝚘𝚛 𝚞𝚙𝚍𝚊𝚝𝚎𝚜: <a href=\"https://t.me/+SJcUauglTx4yNGQ1\">𝙰𝙼𝚅 𝚅𝙴𝚁𝚂𝙴 𝚄𝙿𝙳𝙰𝚃𝙴𝚂</a>
        """
        
        try:
            await context.bot.send_photo(
                chat_id=update.effective_chat.id,
                photo=INTRO_IMAGE_URL,
                caption=intro_text,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup
            )
        except Exception as e:
            logger.warning(f"Could not send image, falling back to text: {e}")
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=intro_text,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup
            )
        return
    
    # Handle file and batch requests
    payload = args[0]
    
    if payload.startswith("file_"):
        # Handle single file request (backward compatibility)
        short_id = payload[5:]  # Remove "file_" prefix
        await handle_file_request(update, context, short_id, reply_markup)
    
    elif payload.startswith("BATCH-"):
        # Handle batch request
        batch_id = payload[6:]  # Remove "BATCH-" prefix
        await handle_batch_request(update, context, batch_id, reply_markup)
    
    else:
        # Assume it's a direct short ID
        await handle_file_request(update, context, payload, reply_markup)

async def handle_file_request(update: Update, context: ContextTypes.DEFAULT_TYPE, short_id: str, reply_markup):
    """Handle file request by short ID with channel verification"""
    user = update.effective_user
    
    # Check if user has joined required channels
    not_joined = await check_user_joined_channels(user.id, context)
    
    if not_joined:
        # Create join buttons for each channel
        keyboard = []
        for username in not_joined:
            channel_link = get_channel_link(username)
            keyboard.append([InlineKeyboardButton(f" Join @{username}", url=channel_link)])
        
        # Add refresh button
        keyboard.append([InlineKeyboardButton(" I've Joined - Refresh", callback_data=f"refresh_{short_id}")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        channel_list = "\n".join([f"• @{username}" for username in not_joined])
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"⚠️ <b>Access Restricted</b>\n\n"
                 f"To access this file, you must join our channel(s) first:\n\n"
                 f"{channel_list}\n\n"
                 f"After joining, click the refresh button below.",
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup
        )
        return
    
    # User has joined all channels, proceed with file access
    file_record = get_file_record_by_short_id(short_id)
    
    if not file_record:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="𝙵𝚒𝚕𝚎 𝚗𝚘𝚝 𝚏𝚘𝚞𝚗𝚍 𝚘𝚛 𝚍𝚎𝚕𝚎𝚝𝚎𝚍.",
            reply_markup=reply_markup
        )
        return
    
    if file_record.get('deleted', False):
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="⚠️ 𝚃𝚑𝚒𝚜 𝚏𝚒𝚕𝚎 𝚑𝚊𝚜 𝚋𝚎𝚎𝚗 𝚍𝚎𝚕𝚎𝚝𝚎𝚍.",
            reply_markup=reply_markup
        )
        return
    
    caption = build_caption(file_record['origin_filename'], file_record['size_bytes'])
    try:
        # Send file with auto-delete warning
        message = await context.bot.send_document(
            chat_id=update.effective_chat.id, 
            document=file_record['tg_file_id'], 
            caption=caption, 
            parse_mode=ParseMode.HTML
        )
        
        # Schedule auto-deletion of the file message (ONLY for file sharing)
        asyncio.create_task(auto_delete_message(context, update.effective_chat.id, message.message_id))
        
    except Exception as e:
        logger.exception("Failed to send document to user: %s", e)
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to deliver the file. Please try again later.",
            reply_markup=reply_markup
        )

async def handle_batch_request(update: Update, context: ContextTypes.DEFAULT_TYPE, batch_id: str, reply_markup):
    """Handle batch file request with channel verification"""
    user = update.effective_user
    
    # Check if user has joined required channels
    not_joined = await check_user_joined_channels(user.id, context)
    
    if not_joined:
        # Create join buttons for each channel
        keyboard = []
        for username in not_joined:
            channel_link = get_channel_link(username)
            keyboard.append([InlineKeyboardButton(f" Join @{username}", url=channel_link)])
        
        # Add refresh button with batch prefix
        keyboard.append([InlineKeyboardButton(" I've Joined - Refresh", callback_data=f"refresh_batch_{batch_id}")])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        channel_list = "\n".join([f"• @{username}" for username in not_joined])
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"⚠️ <b>Access Restricted</b>\n\n"
                 f"To access this batch, you must join our channel(s) first:\n\n"
                 f"{channel_list}\n\n"
                 f"After joining, click the refresh button below.",
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup
        )
        return
    
    batch_files = get_batch_files(batch_id)
    
    if not batch_files:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="𝙱𝚊𝚝𝚌𝚑 𝚗𝚘𝚝 𝚏𝚘𝚞𝚗𝚍 𝚘𝚛 𝚎𝚖𝚙𝚝𝚢.",
            reply_markup=reply_markup
        )
        return
    
    # Send each file in the batch
    for file_record in batch_files:
        if file_record.get('deleted', False):
            continue
            
        caption = build_caption(file_record['origin_filename'], file_record['size_bytes'])
        try:
            message = await context.bot.send_document(
                chat_id=update.effective_chat.id, 
                document=file_record['tg_file_id'], 
                caption=caption, 
                parse_mode=ParseMode.HTML
            )
            
            # Schedule auto-deletion (ONLY for file sharing)
            asyncio.create_task(auto_delete_message(context, update.effective_chat.id, message.message_id))
            
            # Small delay between files to avoid rate limiting
            await asyncio.sleep(1)
            
        except Exception as e:
            logger.exception("Failed to send batch document to user: %s", e)
            continue

async def refresh_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle refresh button callback"""
    query = update.callback_query
    await query.answer()
    
    user = update.effective_user
    data = query.data
    
    # Check if user has joined channels now
    not_joined = await check_user_joined_channels(user.id, context)
    
    if not_joined:
        # Still not joined
        keyboard = []
        for username in not_joined:
            channel_link = get_channel_link(username)
            keyboard.append([InlineKeyboardButton(f" Join @{username}", url=channel_link)])
        
        # Keep refresh button
        keyboard.append([InlineKeyboardButton(" I've Joined - Refresh", callback_data=data)])
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        channel_list = "\n".join([f"• @{username}" for username in not_joined])
        await query.edit_message_text(
            text=f"⚠️ <b>Access Restricted</b>\n\n"
                 f"You still haven't joined our channel(s):\n\n"
                 f"{channel_list}\n\n"
                 f"Please join and click refresh again.",
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup
        )
        return
    
    # User has joined, proceed with file/batch access
    if data.startswith("refresh_"):
        payload = data[8:]  # Remove "refresh_" prefix
        
        if payload.startswith("batch_"):
            # Batch refresh
            batch_id = payload[6:]  # Remove "batch_" prefix
            await handle_batch_request(update, context, batch_id, None)
        else:
            # File refresh
            await handle_file_request(update, context, payload, None)

async def batch_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Create a batch of files (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can create batches."
        )
        return
    
    if not context.args:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Usage: /batch <batch_name> <file_id1> <file_id2> ...\n\nExample: /batch \"Season 1\" ANMAY-123456 ANMAY-789012"
        )
        return
    
    # First argument is batch name, rest are file IDs
    batch_name = context.args[0]
    file_ids = context.args[1:]
    
    if not file_ids:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Please provide at least one file ID."
        )
        return
    
    # Validate file IDs
    valid_file_ids = []
    invalid_file_ids = []
    
    for file_id in file_ids:
        file_record = get_file_record_by_short_id(file_id)
        if file_record and not file_record.get('deleted', False):
            valid_file_ids.append(file_id)
        else:
            invalid_file_ids.append(file_id)
    
    if not valid_file_ids:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="No valid file IDs provided."
        )
        return
    
    # Create batch
    batch_id = create_batch(valid_file_ids, batch_name, user.id)
    
    if not batch_id:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to create batch. Please try again."
        )
        return
    
    batch_link = f"https://t.me/{BOT_USERNAME}?start=BATCH-{batch_id}"
    
    response = (
        "✅ <b>Batch Created Successfully!</b>\n\n"
        f"• 📦 Batch Name: {batch_name}\n"
        f"• 📁 Files Included: {len(valid_file_ids)}\n"
        f"• 🔗 Batch Link: {batch_link}\n\n"
    )
    
    if invalid_file_ids:
        response += f"• ❌ Invalid Files: {', '.join(invalid_file_ids)}\n\n"
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=response,
        parse_mode=ParseMode.HTML
    )

async def rename_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Rename file or batch (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can rename files or batches."
        )
        return
    
    if len(context.args) < 2:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Usage: /rename <file_or_batch_id> <new_name>\n\n"
                 "Examples:\n"
                 "/rename ANMAY-123456 \"New File Name.mp4\"\n"
                 "/rename BATCH-789012 \"Season 2 Complete\""
        )
        return
    
    target_id = context.args[0]
    new_name = ' '.join(context.args[1:])
    
    # Check if it's a file
    file_record = get_file_record_by_short_id(target_id)
    if file_record and not file_record.get('deleted', False):
        if update_file_name(target_id, new_name):
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"✅ File renamed successfully!\n\n"
                     f"• 🆔 ID: {target_id}\n"
                     f"• 📂 New Name: {new_name}",
                parse_mode=ParseMode.HTML
            )
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="❌ Failed to rename file. Please try again."
            )
        return
    
    # Check if it's a batch
    batch_record = get_batch_by_short_id(target_id)
    if batch_record:
        if update_batch_name(target_id, new_name):
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"✅ Batch renamed successfully!\n\n"
                     f"• 🆔 ID: {target_id}\n"
                     f"• 📦 New Name: {new_name}",
                parse_mode=ParseMode.HTML
            )
        else:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="❌ Failed to rename batch. Please try again."
            )
        return
    
    # Not found
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="❌ File or batch not found. Please check the ID."
    )

async def files_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List files with optional range (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can list files."
        )
        return
        
    files = get_all_files()
    
    if not files:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="No files uploaded yet."
        )
        return
    
    # Handle range parameter
    if context.args:
        range_str = context.args[0]
        start, end, error_msg = parse_range(range_str, len(files))
        
        if error_msg:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"❌ {error_msg}\n\n"
                     f"Usage:\n"
                     f"/files - Show all files\n"
                     f"/files 50 - Show first 50 files\n"
                     f"/files 25-42 - Show files 25 to 42"
            )
            return
        
        # Apply range
        files = files[start:end]
        range_info = f" ({start+1}-{end} of {len(get_all_files())})"
    else:
        range_info = f" (All {len(files)} files)"
        
    text = f"📁 <b>Files{range_info}</b>\n\n"
    
    for i, file_row in enumerate(files, start=1 if not context.args else start+1):
        file_link = f"https://t.me/{BOT_USERNAME}?start={file_row['short_id']}"
        text += (
            f"{i}. <code>{file_row['short_id']}</code> | "
            f"{escape_markdown(file_row['origin_filename'] or 'unknown', version=2)}\n"
            f"   📦 {human_size(file_row['size_bytes'] or 0)} | "
            f"🕒 {format_timestamp(file_row['created_at'])}\n"
            f"   🔗 {file_link}\n\n"
        )
        
        # Split message if too long
        if len(text) > 3000:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=text,
                parse_mode=ParseMode.HTML
            )
            text = ""
            await asyncio.sleep(0.5)
    
    if text:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=text,
            parse_mode=ParseMode.HTML
        )

async def zip_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Create batch from range of files (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can create zip batches."
        )
        return
    
    if not context.args:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Usage: /zip <range> <batch_name>\n\n"
                 "Examples:\n"
                 "/zip 50 \"First 50 Files\"\n"
                 "/zip 25-42 \"Files 25-42\"\n"
                 "/zip 1-10 \"Top 10 Files\""
        )
        return
    
    if len(context.args) < 2:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Please provide both range and batch name.\n\n"
                 "Example: /zip 25-42 \"Season 1 Episodes\""
        )
        return
    
    range_str = context.args[0]
    batch_name = ' '.join(context.args[1:])
    
    all_files = get_all_files()
    
    if not all_files:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="No files available to create batch."
        )
        return
    
    # Parse range
    start, end, error_msg = parse_range(range_str, len(all_files))
    
    if error_msg:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"❌ {error_msg}\n\n"
                 f"Total files available: {len(all_files)}\n\n"
                 f"Usage:\n"
                 f"/zip 50 \"Batch Name\" - Create batch from first 50 files\n"
                 f"/zip 25-42 \"Batch Name\" - Create batch from files 25 to 42"
        )
        return
    
    # Get file IDs for the range
    selected_files = all_files[start:end]
    file_ids = [file['short_id'] for file in selected_files]
    
    if not file_ids:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="No files found in the specified range."
        )
        return
    
    # Create batch
    batch_id = create_batch(file_ids, batch_name, user.id)
    
    if not batch_id:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to create batch. Please try again."
        )
        return
    
    batch_link = f"https://t.me/{BOT_USERNAME}?start=BATCH-{batch_id}"
    
    total_size = sum(file.get('size_bytes', 0) for file in selected_files)
    
    response = (
        "✅ <b>Zip Batch Created Successfully!</b>\n\n"
        f"• 📦 Batch Name: {batch_name}\n"
        f"• 📁 Files Included: {len(file_ids)}\n"
        f"• 📊 Total Size: {human_size(total_size)}\n"
        f"• 🔢 Range: {start+1}-{end}\n"
        f"• 🔗 Batch Link: {batch_link}\n\n"
        f"<b>Files in this batch:</b>\n"
    )
    
    # Add file list (limited to first 10 to avoid message too long)
    for i, file in enumerate(selected_files[:10], start=1):
        response += f"{i}. {file['origin_filename']}\n"
    
    if len(selected_files) > 10:
        response += f"... and {len(selected_files) - 10} more files\n"
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=response,
        parse_mode=ParseMode.HTML
    )

async def allbatch_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List all batches (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can list batches."
        )
        return
        
    try:
        ref = get_db_ref("batches")
        all_batches = ref.get()
        
        if not all_batches or not isinstance(all_batches, dict):
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="No batches created yet."
            )
            return
        
        text = f"📦 <b>Total Batches: {len(all_batches)}</b>\n\n"
        
        for batch_id, batch_data in all_batches.items():
            if batch_data and isinstance(batch_data, dict):
                batch_name = batch_data.get('batch_name', 'Unnamed')
                file_count = len(batch_data.get('file_ids', []))
                created_at = batch_data.get('created_at', 0)
                batch_link = f"https://t.me/{BOT_USERNAME}?start=BATCH-{batch_id}"
                
                text += (
                    f"• <code>{batch_id}</code> | {batch_name}\n"
                    f"  📁 Files: {file_count} | "
                    f"🕒 {format_timestamp(created_at)}\n"
                    f"  🔗 {batch_link}\n\n"
                )
                
                # Split message if too long
                if len(text) > 3000:
                    await context.bot.send_message(
                        chat_id=update.effective_chat.id,
                        text=text,
                        parse_mode=ParseMode.HTML
                    )
                    text = ""
                    await asyncio.sleep(0.5)
        
        if text:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=text,
                parse_mode=ParseMode.HTML
            )
            
    except Exception as e:
        logger.error(f"Error listing batches: {e}")
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to retrieve batches."
        )

async def members_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show member statistics (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can view member statistics."
        )
        return
        
    try:
        members = get_all_members()
        total_members = len(members)
        
        if total_members == 0:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="No members have used the bot yet."
            )
            return
        
        # Get recent members (last 24 hours)
        current_time = time.time()
        recent_members = 0
        for member_data in members.values():
            if member_data and isinstance(member_data, dict):
                joined_at = member_data.get('joined_at', 0)
                if current_time - joined_at <= 24 * 60 * 60:  # 24 hours
                    recent_members += 1
        
        text = (
            "👥 <b>Member Statistics</b>\n\n"
            f"• 📊 Total Members: <b>{total_members}</b>\n"
            f"• 🆕 Recent Members (24h): <b>{recent_members}</b>\n\n"
            "📈 <b>Recent Members:</b>\n"
        )
        
        # Sort members by join time (newest first)
        sorted_members = sorted(
            [(user_id, member_data) for user_id, member_data in members.items() 
             if member_data and isinstance(member_data, dict)],
            key=lambda x: x[1].get('joined_at', 0),
            reverse=True
        )
        
        # Show top 10 recent members
        for i, (user_id, member_data) in enumerate(sorted_members[:10], 1):
            username = member_data.get('username', 'unknown')
            first_name = member_data.get('first_name', 'Unknown')
            join_time = format_timestamp(member_data.get('joined_at', 0))
            
            text += (
                f"{i}. {first_name} (@{username}) - {join_time}\n"
            )
        
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=text,
            parse_mode=ParseMode.HTML
        )
        
    except Exception as e:
        logger.error(f"Error getting members: {e}")
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to retrieve member statistics."
        )

async def delete_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Delete a file by short ID (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can delete files."
        )
        return
        
    if not context.args:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Usage: /delete <file_id>\n\nExample: /delete ANMAY-123456"
        )
        return
        
    short_id = context.args[0]
    file_record = get_file_record_by_short_id(short_id)
    
    if not file_record:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="File not found."
        )
        return
        
    if file_record.get('deleted', False):
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="File is already deleted."
        )
        return
        
    # Mark as deleted in database
    if mark_deleted(short_id):
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"✅ File <code>{short_id}</code> has been deleted.",
            parse_mode=ParseMode.HTML
        )
    else:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to delete file. Please try again."
        )

async def stats_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show bot statistics (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can view statistics."
        )
        return
        
    files = get_all_files()
    total_files = len(files)
    total_size = sum(f.get('size_bytes', 0) or 0 for f in files)
    total_members = get_members_count()
    
    # Get batch count
    try:
        ref = get_db_ref("batches")
        all_batches = ref.get()
        total_batches = len(all_batches) if all_batches and isinstance(all_batches, dict) else 0
    except:
        total_batches = 0
    
    # Get channel count
    channels = get_required_channels()
    total_channels = len(channels)
    
    text = (
        "📊 <b>Bot Statistics</b>\n\n"
        f"• 👥 Total Members: {total_members}\n"
        f"• 📁 Total Files: {total_files}\n"
        f"• 📦 Total Batches: {total_batches}\n"
        f"• 📢 Required Channels: {total_channels}\n"
        f"• 💾 Total Storage: {human_size(total_size)}\n"
        f"• 🆔 ID Format: {ID_PREFIX}-XXXXXX\n"
        f"• 🚀 Bot Username: @{BOT_USERNAME}\n"
    )
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=text,
        parse_mode=ParseMode.HTML
    )

async def channel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Add a required channel (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can manage channels."
        )
        return
    
    if not context.args:
        # Show current channels
        channels = get_required_channels()
        if not channels:
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="No channels configured. Use /channel <username> to add one."
            )
            return
        
        text = "📢 <b>Required Channels</b>\n\n"
        for username, data in channels.items():
            added_time = format_timestamp(data.get('added_at', 0))
            text += f"• @{username} (added: {added_time})\n"
            text += f"  🔗 {get_channel_link(username)}\n\n"
        
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=text,
            parse_mode=ParseMode.HTML
        )
        return
    
    # Add new channel
    username = context.args[0]
    if add_channel(username):
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"✅ Channel @{username} added to required channels.\n\n"
                 f"Users must join this channel to access files.",
            parse_mode=ParseMode.HTML
        )
    else:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"❌ Failed to add channel @{username}. Please try again."
        )

async def removechannel_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Remove a required channel (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can manage channels."
        )
        return
    
    if not context.args:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Usage: /removechannel <username>\n\nExample: /removechannel amvverse_updates"
        )
        return
    
    username = context.args[0]
    
    # Don't allow removing the default channel
    if username.replace('@', '') == DEFAULT_CHANNEL:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"❌ Cannot remove default channel @{DEFAULT_CHANNEL}."
        )
        return
    
    if remove_channel(username):
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"✅ Channel @{username} removed from required channels."
        )
    else:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"❌ Failed to remove channel @{username}. Please try again."
        )

async def broadcast_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Broadcast message to all users (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin can broadcast messages."
        )
        return
    
    if not context.args:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Usage: /broadcast <message>\n\n"
                 "Example: /broadcast Hello everyone! New files available!\n\n"
                 "To send media, reply to a message with /broadcast"
        )
        return
    
    # Check if replying to a message (for media broadcast)
    if update.message.reply_to_message:
        message_to_broadcast = update.message.reply_to_message
        broadcast_type = "media"
    else:
        message_to_broadcast = None
        broadcast_text = ' '.join(context.args)
        broadcast_type = "text"
    
    # Get all users
    user_ids = get_all_user_ids()
    total_users = len(user_ids)
    
    if total_users == 0:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="No users to broadcast to."
        )
        return
    
    status_msg = await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=f"📢 Broadcasting to {total_users} users...\n\nProgress: 0/{total_users}"
    )
    
    success_count = 0
    fail_count = 0
    
    for i, user_id in enumerate(user_ids, 1):
        try:
            if broadcast_type == "media" and message_to_broadcast:
                # Copy the message (forward without forward header)
                if message_to_broadcast.text:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text=message_to_broadcast.text,
                        entities=message_to_broadcast.entities,
                        parse_mode=ParseMode.HTML
                    )
                elif message_to_broadcast.photo:
                    await context.bot.send_photo(
                        chat_id=user_id,
                        photo=message_to_broadcast.photo[-1].file_id,
                        caption=message_to_broadcast.caption,
                        caption_entities=message_to_broadcast.caption_entities
                    )
                elif message_to_broadcast.video:
                    await context.bot.send_video(
                        chat_id=user_id,
                        video=message_to_broadcast.video.file_id,
                        caption=message_to_broadcast.caption,
                        caption_entities=message_to_broadcast.caption_entities
                    )
                elif message_to_broadcast.document:
                    await context.bot.send_document(
                        chat_id=user_id,
                        document=message_to_broadcast.document.file_id,
                        caption=message_to_broadcast.caption,
                        caption_entities=message_to_broadcast.caption_entities
                    )
                else:
                    # Fallback to text
                    await context.bot.send_message(
                        chat_id=user_id,
                        text="Broadcast message (media type not supported)"
                    )
            else:
                # Send text message
                await context.bot.send_message(
                    chat_id=user_id,
                    text=broadcast_text,
                    parse_mode=ParseMode.HTML
                )
            
            success_count += 1
        except Exception as e:
            logger.error(f"Failed to broadcast to user {user_id}: {e}")
            fail_count += 1
        
        # Update progress every 10 users
        if i % 10 == 0 or i == total_users:
            try:
                await status_msg.edit_text(
                    f"📢 Broadcasting to {total_users} users...\n\n"
                    f"Progress: {i}/{total_users}\n"
                    f"✅ Success: {success_count}\n"
                    f"❌ Failed: {fail_count}"
                )
            except:
                pass
            
            # Small delay to avoid rate limiting
            await asyncio.sleep(0.1)
    
    # Final status
    await status_msg.edit_text(
        f"✅ Broadcast completed!\n\n"
        f"📊 Statistics:\n"
        f"• Total users: {total_users}\n"
        f"• ✅ Success: {success_count}\n"
        f"• ❌ Failed: {fail_count}"
    )

async def support_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle support callback"""
    query = update.callback_query
    await query.answer()
    
    support_text = """
👨‍💻 <b>Support Information</b>

If you need help or have questions, please contact our support team:

• 📧 Email: amvverse@proton.me
• 🔗 Channel: @amvverse_updates

We're here to help! 💫
    """
    
    await query.edit_message_text(
        text=support_text,
        parse_mode=ParseMode.HTML
    )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button callbacks"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "support":
        await support_handler(update, context)
    elif query.data.startswith("refresh_"):
        await refresh_callback_handler(update, context)

async def doc_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle document uploads (admin only)"""
    user = update.effective_user
    if user.id != ADMIN_ID:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Only the admin may upload files."
        )
        return
        
    if not update.message.document:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Please send a document/file as an attachment."
        )
        return
        
    doc: Document = update.message.document
    
    # Check file size
    if doc.file_size and doc.file_size > MAX_FILE_SIZE:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text=f"❌ File too large. Maximum size is {human_size(MAX_FILE_SIZE)}. "
                 f"Your file is {human_size(doc.file_size)}."
        )
        return
        
    store_chat = STORAGE_CHAT_ID or update.effective_chat.id

    try:
        # Forward the file to storage chat
        sent = await context.bot.forward_message(
            chat_id=store_chat,
            from_chat_id=update.effective_chat.id,
            message_id=update.message.message_id
        )
        
        # Get the file_id from the forwarded message
        if sent.document:
            file_id = sent.document.file_id
        else:
            # If it's not a document, try to get it as a video (for MKV files)
            if sent.video:
                file_id = sent.video.file_id
            else:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text="Unsupported file type. Please send a document or video file."
                )
                return

    except BadRequest as e:
        if "file is too big" in str(e).lower():
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text=f"❌ File too large for Telegram. Maximum size is {human_size(MAX_FILE_SIZE)}. "
                     f"Your file is {human_size(doc.file_size)}."
            )
            return
        else:
            logger.exception("Failed to store document: %s", e)
            await context.bot.send_message(
                chat_id=update.effective_chat.id,
                text="Failed to store the document. Make sure the bot can send messages to the storage chat."
            )
            return
    except Exception as e:
        logger.exception("Failed to store document: %s", e)
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to store the document. Make sure the bot can send messages to the storage chat."
        )
        return

    # Insert file with new short ID format
    short_id = insert_file(file_id, doc.file_name or "unknown", doc.file_size or 0, user.id, sent.chat_id, sent.message_id)
    
    if not short_id:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Failed to generate file ID. Please try again."
        )
        return

    # Create shareable links
    file_link = f"https://t.me/{BOT_USERNAME}?start={short_id}"
    legacy_link = f"https://t.me/{BOT_USERNAME}?start=file_{short_id}"  # Backward compatibility
    
    caption_preview = build_caption(doc.file_name or "unknown", doc.file_size or 0)
    
    reply_text = (
        "✅ <b>File Successfully Uploaded!</b>\n\n"
        "📊 <b>Details:</b>\n"
        f"• 📂 File: {escape_markdown(doc.file_name or 'unknown', version=2)}\n"
        f"• 📦 Size: {human_size(doc.file_size or 0)}\n"
        f"• 🆔 Short ID: <code>{short_id}</code>\n\n"
        "🔗 <b>Shareable Links:</b>\n"
        f"• New Format: {file_link}\n"
        f"• Legacy Format: {legacy_link}\n\n"
        "📝 <b>Preview of caption users will see:</b>\n"
        f"{caption_preview}"
    )
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=reply_text,
        parse_mode=ParseMode.HTML
    )

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors in the telegram bot."""
    logger.error(f"Exception while handling an update: {context.error}", exc_info=context.error)
    
    # Don't send error messages to users, just log them
    if update and update.effective_user:
        logger.error(f"Error for user {update.effective_user.id} in chat {update.effective_chat.id}")

# -----------------------------
# Application setup with error handling
# -----------------------------
async def post_init(application):
    """Run after bot is initialized"""
    logger.info("Bot is starting up...")
    
    # Get channel count
    channels = get_required_channels()
    total_channels = len(channels)
    
    # Send startup notification to admin
    try:
        await application.bot.send_message(
            chat_id=ADMIN_ID,
            text="🤖 Bot started successfully!\n\n"
                 f"• 📊 Members: {get_members_count()}\n"
                 f"• 📁 Files: {len(get_all_files())}\n"
                 f"• 📢 Required Channels: {total_channels}\n"
                 f"• 🚀 Ready to serve files!\n"
                 f"• ✨ New features: Channel verification, /channel, /removechannel, /broadcast"
        )
    except Exception as e:
        logger.warning(f"Could not send startup message to admin: {e}")

# -----------------------------
# Main function with auto-restart
# -----------------------------
async def main():
    """Start the bot with auto-restart capability."""
    restart_count = 0
    
    while restart_count < MAX_RESTART_ATTEMPTS:
        try:
            logger.info(f"Starting bot (attempt {restart_count + 1}/{MAX_RESTART_ATTEMPTS})...")
            
            # Initialize database
            if not init_db():
                logger.error("Failed to initialize database. Retrying...")
                restart_count += 1
                await asyncio.sleep(RESTART_DELAY)
                continue
            
            # Build application
            application = ApplicationBuilder().token(ADMIN_BOT_TOKEN).post_init(post_init).build()
            
            # Add handlers
            application.add_handler(CommandHandler("start", start_handler))
            application.add_handler(CommandHandler("batch", batch_handler))
            application.add_handler(CommandHandler("rename", rename_handler))
            application.add_handler(CommandHandler("files", files_handler))
            application.add_handler(CommandHandler("zip", zip_handler))
            application.add_handler(CommandHandler("allbatch", allbatch_handler))
            application.add_handler(CommandHandler("members", members_handler))
            application.add_handler(CommandHandler("delete", delete_handler))
            application.add_handler(CommandHandler("stats", stats_handler))
            application.add_handler(CommandHandler("channel", channel_handler))
            application.add_handler(CommandHandler("removechannel", removechannel_handler))
            application.add_handler(CommandHandler("broadcast", broadcast_handler))
            application.add_handler(MessageHandler(filters.Document.ALL, doc_handler))
            application.add_handler(CallbackQueryHandler(button_handler))
            application.add_error_handler(error_handler)
            
            # Start web server for Render
            await start_web_server()
            
            # Start polling
            await application.initialize()
            await application.start()
            await application.updater.start_polling(
                allowed_updates=Update.ALL_TYPES,
                drop_pending_updates=True
            )
            
            logger.info("Bot is now running!")
            restart_count = 0  # Reset restart counter on successful start
            
            # Keep the bot running until stopped
            while True:
                await asyncio.sleep(3600)  # Sleep for 1 hour
            
        except Exception as e:
            logger.error(f"Bot crashed: {e}")
            restart_count += 1
            
            # Stop application if it was started
            try:
                if 'application' in locals():
                    await application.updater.stop()
                    await application.stop()
                    await application.shutdown()
            except Exception as shutdown_error:
                logger.error(f"Error during shutdown: {shutdown_error}")
            
            if restart_count < MAX_RESTART_ATTEMPTS:
                logger.info(f"Restarting in {RESTART_DELAY} seconds...")
                await asyncio.sleep(RESTART_DELAY)
            else:
                logger.error(f"Max restart attempts ({MAX_RESTART_ATTEMPTS}) reached. Exiting.")
                break

if __name__ == "__main__":
    asyncio.run(main())