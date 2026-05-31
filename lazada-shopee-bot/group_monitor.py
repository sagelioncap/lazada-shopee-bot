#!/usr/bin/env python3
"""
Group Monitor for Lazada/Shopee Seller Communities
Scans groups/channels for pricing/fulfillment questions
Surfaces opportunities for Susan to engage
"""

import os
import json
import re
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import asyncio

class GroupMonitor:
    def __init__(self, data_dir: str = None):
        self.data_dir = data_dir or os.path.join(os.path.dirname(__file__), "data")
        os.makedirs(self.data_dir, exist_ok=True)
        
        self.opportunities_file = os.path.join(self.data_dir, "opportunities.json")
        self.config_file = os.path.join(self.data_dir, "monitor_config.json")
        
        # Keywords that indicate opportunity
        self.pricing_keywords = [
            "competitor price", "pricing", "price drop", "flash sale",
            "discount", "undercut", "cheaper", "price change",
            "promotion", "campaign price", "competitive pricing",
            "lower price", "price match", "pricing strategy"
        ]
        
        self.fulfillment_keywords = [
            "fulfillment", "shipping", "delivery", "ninja van",
            "order processing", "inventory", "stock check",
            "auto fulfill", "logistics", "pick pack", "warehouse"
        ]
        
        self.pain_keywords = [
            "manual", "time consuming", "waste time", "tedious",
            "difficult", "struggling", "problem", "issue",
            "help needed", "how do you", "anyone know",
            "frustrated", "overwhelmed"
        ]
    
    def _load_json(self, filepath: str) -> dict:
        if os.path.exists(filepath):
            with open(filepath, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_json(self, filepath: str, data: dict):
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
    
    def scan_message(self, message_text: str, source: str, author: str, 
                     message_id: str = None, timestamp: str = None) -> Optional[Dict]:
        """Scan a single message for opportunity signals"""
        text_lower = message_text.lower()
        
        # Check for pricing signals
        pricing_matches = [kw for kw in self.pricing_keywords if kw.lower() in text_lower]
        
        # Check for fulfillment signals  
        fulfillment_matches = [kw for kw in self.fulfillment_keywords if kw.lower() in text_lower]
        
        # Check for pain signals
        pain_matches = [kw for kw in self.pain_keywords if kw.lower() in text_lower]
        
        # Score the opportunity
        score = 0
        opportunity_type = []
        
        if pricing_matches:
            score += len(pricing_matches) * 2
            opportunity_type.append("pricing")
        
        if fulfillment_matches:
            score += len(fulfillment_matches) * 2
            opportunity_type.append("fulfillment")
        
        if pain_matches:
            score += len(pain_matches) * 3  # Pain signals weighted higher
        
        # Minimum threshold
        if score < 3:
            return None
        
        opportunity = {
            "id": f"opp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{message_id or 'manual'}",
            "source": source,
            "author": author,
            "message_text": message_text,
            "message_id": message_id,
            "timestamp": timestamp or datetime.now().isoformat(),
            "score": score,
            "type": opportunity_type,
            "matched_keywords": {
                "pricing": pricing_matches,
                "fulfillment": fulfillment_matches,
                "pain": pain_matches
            },
            "status": "new",  # new -> reviewed -> replied -> converted
            "drafted_reply": None,
            "notes": ""
        }
        
        return opportunity
    
    def store_opportunity(self, opportunity: Dict):
        """Store opportunity for review"""
        opportunities = self._load_json(self.opportunities_file)
        opportunities[opportunity["id"]] = opportunity
        self._save_json(self.opportunities_file, opportunities)
        return opportunity["id"]
    
    def get_opportunities(self, status: str = "new", min_score: int = 3, 
                         hours_back: int = 24) -> List[Dict]:
        """Get opportunities matching criteria"""
        opportunities = self._load_json(self.opportunities_file)
        cutoff = datetime.now() - timedelta(hours=hours_back)
        
        results = []
        for opp_id, opp in opportunities.items():
            if status and opp.get("status") != status:
                continue
            if opp.get("score", 0) < min_score:
                continue
            
            opp_time = datetime.fromisoformat(opp["timestamp"])
            if opp_time < cutoff:
                continue
            
            results.append(opp)
        
        # Sort by score descending
        results.sort(key=lambda x: x["score"], reverse=True)
        return results
    
    def mark_reviewed(self, opportunity_id: str):
        """Mark opportunity as reviewed"""
        opportunities = self._load_json(self.opportunities_file)
        if opportunity_id in opportunities:
            opportunities[opportunity_id]["status"] = "reviewed"
            self._save_json(self.opportunities_file, opportunities)
    
    def add_draft_reply(self, opportunity_id: str, draft: str):
        """Store drafted reply"""
        opportunities = self._load_json(self.opportunities_file)
        if opportunity_id in opportunities:
            opportunities[opportunity_id]["drafted_reply"] = draft
            opportunities[opportunity_id]["status"] = "replied"
            self._save_json(self.opportunities_file, opportunities)
    
    def generate_daily_digest(self) -> str:
        """Generate daily digest of opportunities"""
        opps = self.get_opportunities(status="new", hours_back=24)
        
        if not opps:
            return "No new opportunities in the last 24 hours."
        
        digest = f"📊 Daily Opportunity Digest ({datetime.now().strftime('%Y-%m-%d')})\n\n"
        digest += f"Found {len(opps)} opportunities worth reviewing:\n\n"
        
        for i, opp in enumerate(opps[:10], 1):  # Top 10
            digest += f"{i}. Score: {opp['score']} | Type: {', '.join(opp['type'])}\n"
            digest += f"   Source: {opp['source']}\n"
            digest += f"   Author: {opp['author']}\n"
            digest += f"   Message: {opp['message_text'][:100]}...\n\n"
        
        return digest

class ReplyDrafter:
    """Generate personalized replies for warm leads"""
    
    def __init__(self):
        self.templates = {
            "pricing_helpful": """Hey {name}! 👋

Saw your post about {topic}. Totally feel you on that — pricing moves fast during campaigns and it's exhausting to keep up.

Quick tip that's helped sellers I work with: pick your top 5 competitors (the ones who actually steal your sales), not all of them. Way less noise, same results.

If you want, I can run a quick free check on 3 competitor products you're watching — just DM me the links and I'll show you exactly what instant price alerts look like in Telegram. No obligation, just figured it might save you some time.""",
            
            "fulfillment_helpful": """Hey {name}! 👋

Your post about {topic} caught my eye. Manual order processing is a real time sink — especially when you're scaling.

A few sellers I know automated their fulfillment workflow (stock check → create shipment → update status) and cut processing time by about 80%.

Happy to show you how it works if you're curious. I can set up a quick demo with your actual setup — no commitment needed.""",
            
            "audit_offer": """Hey {name}! 👋

Saw your comment on the pricing thread. Since you're already thinking about competitor tracking — want to see it in action?

Drop me 3 competitor product links and I'll set up live alerts for them free for 24h. You'll see exactly what the Telegram notifications look like when prices change.

Takes 2 minutes to set up, no strings attached. DM me if interested!""",
            
            "breakup": """Hey {name},

I'll close the loop after this — totally understand if competitor tracking isn't a priority right now.

If pricing alerts or order automation ever become useful, feel free to DM me. No hard feelings either way.

Cheers!"""
        }
    
    def draft_reply(self, opportunity: Dict, tone: str = "casual") -> str:
        """Generate personalized reply based on opportunity"""
        opp_type = opportunity.get("type", ["pricing"])
        author = opportunity.get("author", "there")
        
        # Clean author name
        name = author.split()[0] if author else "there"
        
        # Pick template based on opportunity type
        if "pricing" in opp_type:
            template = self.templates["pricing_helpful"]
            topic = "competitor pricing"
        elif "fulfillment" in opp_type:
            template = self.templates["fulfillment_helpful"]
            topic = "order fulfillment"
        else:
            template = self.templates["audit_offer"]
            topic = "competitor tracking"
        
        # Generate reply
        reply = template.format(name=name, topic=topic)
        
        # Adjust tone if needed
        if tone == "professional":
            reply = reply.replace("Hey", "Hi").replace("👋", "").replace("cheers", "Best regards")
        
        return reply
    
    def draft_followup(self, lead_data: Dict, followup_number: int = 1) -> str:
        """Draft follow-up message"""
        if followup_number == 1:
            return """Hey {name}! 👋

Just following up on the competitor tracking I mentioned.

Out of curiosity — how does your team currently monitor competitor pricing? Most sellers I speak with are still checking listings manually.

I can usually set up monitoring in less than a day. Want to see an example alert?""".format(name=lead_data.get("name", "there"))
        
        elif followup_number == 2:
            return """Hey {name},

One seller I spoke with was manually checking competitor prices several times per day. We automated tracking for their top competitors and delivered alerts directly to Telegram whenever prices changed.

Now they spot discounts and promotions immediately instead of finding out later.

Want to see a sample alert?""".format(name=lead_data.get("name", "there"))
        
        else:
            return self.templates["breakup"].format(name=lead_data.get("name", "there"))

def main():
    """Test the monitor"""
    monitor = GroupMonitor()
    drafter = ReplyDrafter()
    
    # Test message
    test_msg = """Anyone here lose sales when a competitor quietly drops price mid-week? 
    I keep finding out too late and it's so frustrating. How do you all keep up with competitor flash sales?"""
    
    opp = monitor.scan_message(
        message_text=test_msg,
        source="Facebook Group: Shopee Sellers SG",
        author="John Tan",
        message_id="test123"
    )
    
    if opp:
        print(f"Opportunity found! Score: {opp['score']}")
        print(f"Type: {', '.join(opp['type'])}")
        print(f"Keywords matched: {opp['matched_keywords']}")
        
        # Store it
        opp_id = monitor.store_opportunity(opp)
        print(f"\nStored as: {opp_id}")
        
        # Generate reply
        reply = drafter.draft_reply(opp)
        print(f"\n--- Draft Reply ---")
        print(reply)

if __name__ == "__main__":
    main()
