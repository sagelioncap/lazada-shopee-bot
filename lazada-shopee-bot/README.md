# Lazada/Shopee Competitor Price Audit System

## Overview
System for community-driven lead generation + free competitor audit for Lazada/Shopee sellers.

## Components

### 1. Telegram Bot (`audit_bot.py`)
- Handles free audit delivery
- Users send 3 competitor links
- Bot returns sample price alerts
- Offers upgrade to full monitoring

**Commands:**
- `/start` - Begin audit
- `/status` - Check audit status
- `/help` - Show help

**Flow:**
```
User /start → Welcome → Send 3 links → Process audit → Sample alert → Upgrade offer
```

### 2. Group Monitor (`group_monitor.py`)
- Scans Facebook/Telegram groups for opportunity signals
- Surfaces posts worth engaging with
- Generates draft replies for Susan

**Signals:**
- Pricing keywords (competitor price, flash sale, etc.)
- Fulfillment keywords (shipping, inventory, etc.)
- Pain signals (manual, frustrating, time-consuming)

### 3. Lead Tracker (`lead_tracker.py`)
- Tracks leads from first contact to conversion
- Logs all interactions
- Generates pipeline reports
- Identifies follow-up needs

**Status Pipeline:**
```
new → contacted → engaged → audit_sent → converted → churned
```

### 4. Reply Drafter
- Generates personalized replies based on opportunity type
- Adjusts tone (casual/professional)
- Creates follow-up sequences

## Setup

1. **Install dependencies:**
```bash
pip install python-telegram-bot
```

2. **Configure bot token:**
```bash
cp config.json.example config.json
# Edit config.json with your Telegram bot token
```

3. **Create bot via BotFather:**
- Message @BotFather on Telegram
- `/newbot` → follow prompts
- Copy token to config.json

4. **Run bot:**
```bash
python audit_bot.py
```

## Usage

### For Susan (Human Outreach)

**Daily workflow:**
1. Check group monitor for new opportunities
2. Review draft replies
3. Personalize and send
4. Move warm leads to Telegram bot

**Commands for Susan:**
```bash
# Generate daily digest
python group_monitor.py --digest

# Get leads needing followup
python lead_tracker.py --followups

# Export leads
python lead_tracker.py --export csv
```

### For Leads (Merchants)

1. Find bot via link or search
2. `/start` → sends 3 competitor links
3. Receives sample alerts
4. Can upgrade to full monitoring

## File Structure
```
lazada-shopee-bot/
├── audit_bot.py          # Telegram bot
├── group_monitor.py      # Group scanner + reply drafter
├── lead_tracker.py       # CRM system
├── config.json           # Configuration
├── data/                 # Data storage
│   ├── leads.json
│   ├── audits.json
│   ├── interactions.json
│   └── opportunities.json
└── README.md
```

## Pricing Plans

| Plan | Price | Products |
|------|-------|----------|
| Starter | S$29/mo | 50 |
| Growth | S$79/mo | 200 |
| Pro | S$199/mo | Unlimited |

## Next Steps

1. [ ] Set up Telegram bot token
2. [ ] Implement actual price scraping (use APIs or careful web scraping)
3. [ ] Test bot flow end-to-end
4. [ ] Train Susan on workflow
5. [ ] Join seller groups and start engaging
6. [ ] Monitor conversion rates and iterate

## Notes

- **Compliance:** Only message users who have started the bot first
- **Rate limits:** Be careful with scraping - use APIs where possible
- **Manual work:** Facebook outreach must be manual (automation = ban)
- **Value first:** Always lead with help, never pitch in groups

## Support

Questions? Check the logs in `data/` or ask the dev team.
