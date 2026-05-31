#!/usr/bin/env python3
"""
Lazada/Shopee Competitor Price Audit Bot
Handles free audit delivery via Telegram
"""

import os
import json
import logging
import re
from datetime import datetime
from typing import Optional, Dict, List
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Config
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

class AuditBot:
    def __init__(self):
        self.leads_file = os.path.join(DATA_DIR, "leads.json")
        self.audits_file = os.path.join(DATA_DIR, "audits.json")
        
    def _load_json(self, filepath: str) -> dict:
        if os.path.exists(filepath):
            with open(filepath, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_json(self, filepath: str, data: dict):
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
    
    def add_lead(self, user_id: str, username: str, source: str = "telegram"):
        """Track a new lead"""
        leads = self._load_json(self.leads_file)
        if user_id not in leads:
            leads[user_id] = {
                "username": username,
                "source": source,
                "status": "new",  # new -> engaged -> audit_requested -> audit_delivered -> converted
                "created_at": datetime.now().isoformat(),
                "last_contact": datetime.now().isoformat(),
                "competitor_links": [],
                "notes": ""
            }
            self._save_json(self.leads_file, leads)
            logger.info(f"New lead: {username} ({user_id})")
    
    def update_lead(self, user_id: str, **updates):
        """Update lead status and notes"""
        leads = self._load_json(self.leads_file)
        if user_id in leads:
            leads[user_id].update(updates)
            leads[user_id]["last_contact"] = datetime.now().isoformat()
            self._save_json(self.leads_file, leads)
    
    def get_lead(self, user_id: str) -> Optional[dict]:
        leads = self._load_json(self.leads_file)
        return leads.get(user_id)
    
    def store_audit(self, user_id: str, product_links: List[str], prices: Dict):
        """Store audit results"""
        audits = self._load_json(self.audits_file)
        audit_id = f"audit_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        audits[audit_id] = {
            "user_id": user_id,
            "product_links": product_links,
            "prices": prices,
            "created_at": datetime.now().isoformat(),
            "status": "pending"  # pending -> delivered
        }
        self._save_json(self.audits_file, audits)
        return audit_id

# Initialize bot instance
audit_bot = AuditBot()

# Bot handlers
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command"""
    user = update.effective_user
    audit_bot.add_lead(str(user.id), user.username or user.first_name)
    
    welcome_text = """👋 Hey there! I'm your competitor price tracker.

I can monitor competitor products on Lazada/Shopee and alert you instantly when prices change.

Here's how the free audit works:
1️⃣ Send me 3 competitor product links
2️⃣ I'll check current prices
3️⃣ You'll see exactly what the alerts look like

Ready? Paste your first competitor link below!"""
    
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command"""
    help_text = """🔍 Competitor Price Audit Bot

Commands:
/start - Begin free audit
/status - Check your audit status
/help - Show this message

To get your free audit:
Just send me 3 Lazada or Shopee product links (one per message)

I'll track them for 24h and show you real-time alerts!"""
    
    await update.message.reply_text(help_text)

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check audit status"""
    user_id = str(update.effective_user.id)
    lead = audit_bot.get_lead(user_id)
    
    if not lead:
        await update.message.reply_text("You haven't started an audit yet. Type /start to begin!")
        return
    
    status = lead.get("status", "new")
    links_count = len(lead.get("competitor_links", []))
    
    status_text = f"""📊 Your Audit Status

Status: {status.replace('_', ' ').title()}
Links collected: {links_count}/3

"""
    
    if status == "new":
        status_text += "Send me competitor product links to start your free audit!"
    elif status == "engaged":
        status_text += f"Need {3 - links_count} more link(s) to complete your audit."
    elif status == "audit_requested":
        status_text += "Processing your audit... You'll get alerts soon!"
    elif status == "audit_delivered":
        status_text += "✅ Audit delivered! Check your alerts above."
    
    await update.message.reply_text(status_text)

# URL patterns for Lazada/Shopee
LAZADA_PATTERN = r'https?://[^\s]*lazada\.[^\s]*'
SHOPEE_PATTERN = r'https?://[^\s]*shopee\.[^\s]*'

def extract_product_links(text: str) -> List[str]:
    """Extract product URLs from message"""
    links = []
    
    # Find Lazada links
    lazada_links = re.findall(LAZADA_PATTERN, text)
    links.extend(lazada_links)
    
    # Find Shopee links
    shopee_links = re.findall(SHOPEE_PATTERN, text)
    links.extend(shopee_links)
    
    return links

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle incoming messages (product links)"""
    user_id = str(update.effective_user.id)
    message_text = update.message.text
    
    # Extract links
    links = extract_product_links(message_text)
    
    if not links:
        await update.message.reply_text(
            "I don't see a Lazada or Shopee link there. "
            "Send me a product URL like:\n"
            "https://www.lazada.sg/products/..."
        )
        return
    
    # Get or create lead
    lead = audit_bot.get_lead(user_id)
    if not lead:
        audit_bot.add_lead(user_id, update.effective_user.username or update.effective_user.first_name)
        lead = audit_bot.get_lead(user_id)
    
    # Add links to lead
    current_links = lead.get("competitor_links", [])
    current_links.extend(links)
    audit_bot.update_lead(user_id, competitor_links=current_links, status="engaged")
    
    links_count = len(current_links)
    
    if links_count < 3:
        # Need more links
        await update.message.reply_text(
            f"✅ Got it! ({links_count}/3 links)\n\n"
            f"Send me {3 - links_count} more competitor product link(s) to complete your free audit."
        )
    else:
        # We have 3 links, process audit
        await process_audit(update, user_id, current_links[:3])

async def process_audit(update: Update, user_id: str, links: List[str]):
    """Process the audit and send sample alerts"""
    await update.message.reply_text(
        "🔍 Processing your competitor audit...\n"
        "This takes about 30 seconds."
    )
    
    # TODO: Implement actual price scraping here
    # For prototype, simulate with placeholder data
    prices = {}
    for i, link in enumerate(links, 1):
        prices[f"product_{i}"] = {
            "url": link,
            "current_price": f"S$XX.XX",  # Placeholder
            "last_changed": "Just now",
            "store_name": f"Competitor Store {i}"
        }
    
    # Store audit
    audit_id = audit_bot.store_audit(user_id, links, prices)
    audit_bot.update_lead(user_id, status="audit_requested")
    
    # Send sample alert
    await send_sample_alert(update, prices)
    
    # Update status
    audit_bot.update_lead(user_id, status="audit_delivered")
    
    # Offer upgrade
    await send_upgrade_offer(update)

async def send_sample_alert(update: Update, prices: Dict):
    """Send a sample Telegram alert"""
    alert_text = """🚨 COMPETITOR PRICE ALERT

📊 Competitor price changes detected!

"""
    
    for product_id, data in prices.items():
        alert_text += f"""
🏪 {data['store_name']}
💰 Price: {data['current_price']}
🕐 Changed: {data['last_changed']}
🔗 {data['url']}

"""
    
    alert_text += """
📈 This is what you'll receive instantly when competitors change prices!

You'll get:
✅ Instant alerts (within minutes)
✅ Daily summary reports
✅ Price history tracking
✅ Campaign monitoring
"""
    
    await update.message.reply_text(alert_text)

async def send_upgrade_offer(update: Update):
    """Send upgrade offer after audit"""
    keyboard = [
        [InlineKeyboardButton("💎 Start Full Monitoring (S$29/mo)", callback_data="upgrade")],
        [InlineKeyboardButton("📊 See Pricing Plans", callback_data="pricing")],
        [InlineKeyboardButton("❓ Ask a Question", callback_data="question")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "🎉 Your free audit is complete!\n\n"
        "Want to keep monitoring these competitors?\n\n"
        "I can track them 24/7 and alert you instantly when prices change.",
        reply_markup=reply_markup
    )

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle button clicks"""
    query = update.callback_query
    await query.answer()
    
    if query.data == "upgrade":
        await query.edit_message_text(
            "🚀 Full Monitoring Plan\n\n"
            "S$29/month per 50 products\n\n"
            "Includes:\n"
            "• Instant Telegram alerts\n"
            "• Daily summary reports\n" 
            "• Price history charts\n"
            "• Campaign tracking\n"
            "• Priority support\n\n"
            "I'll connect you with the team to set this up!"
        )
    elif query.data == "pricing":
        await query.edit_message_text(
            "💰 Pricing Plans\n\n"
            "• Starter: S$29/mo (50 products)\n"
            "• Growth: S$79/mo (200 products)\n"
            "• Pro: S$199/mo (Unlimited)\n\n"
            "All plans include instant alerts + daily summaries.\n\n"
            "Questions? Just ask!"
        )
    elif query.data == "question":
        await query.edit_message_text(
            "❓ What would you like to know?\n\n"
            "Common questions:\n"
            "• How often do you check prices?\n"
            "• Can I track Shopee AND Lazada?\n"
            "• What if a competitor deletes a product?\n"
            "• How do I cancel?\n\n"
            "Just send me your question!"
        )

def main():
    """Run the bot"""
    # Get token from env or file
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        # Try to read from config file
        config_path = os.path.join(os.path.dirname(__file__), "config.json")
        if os.path.exists(config_path):
            with open(config_path) as f:
                config = json.load(f)
                token = config.get("telegram_bot_token")
    
    if not token:
        logger.error("No Telegram bot token found! Set TELEGRAM_BOT_TOKEN env var or add to config.json")
        return
    
    # Build application
    application = Application.builder().token(token).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Run
    logger.info("Starting Competitor Price Audit Bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
