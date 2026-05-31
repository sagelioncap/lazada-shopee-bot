#!/usr/bin/env python3
"""
Lead Tracker for Lazada/Shopee Outreach
Tracks leads from first contact through conversion
"""

import os
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional

class LeadTracker:
    def __init__(self, data_dir: str = None):
        self.data_dir = data_dir or os.path.join(os.path.dirname(__file__), "data")
        os.makedirs(self.data_dir, exist_ok=True)
        
        self.leads_file = os.path.join(self.data_dir, "leads.json")
        self.interactions_file = os.path.join(self.data_dir, "interactions.json")
    
    def _load_json(self, filepath: str) -> dict:
        if os.path.exists(filepath):
            with open(filepath, 'r') as f:
                return json.load(f)
        return {}
    
    def _save_json(self, filepath: str, data: dict):
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
    
    def add_lead(self, lead_id: str, name: str, source: str, 
                 contact_info: Dict = None, notes: str = "") -> Dict:
        """Add a new lead to the system"""
        leads = self._load_json(self.leads_file)
        
        if lead_id in leads:
            print(f"Lead {lead_id} already exists. Updating...")
        
        leads[lead_id] = {
            "id": lead_id,
            "name": name,
            "source": source,  # e.g., "telegram_bot", "facebook_group", "referral"
            "status": "new",  # new -> contacted -> engaged -> audit_sent -> converted -> churned
            "contact_info": contact_info or {},
            "notes": notes,
            "created_at": datetime.now().isoformat(),
            "last_contact": datetime.now().isoformat(),
            "audit_count": 0,
            "competitor_links": [],
            "tags": []
        }
        
        self._save_json(self.leads_file, leads)
        
        # Log interaction
        self._log_interaction(lead_id, "lead_created", f"Lead added from {source}")
        
        return leads[lead_id]
    
    def update_status(self, lead_id: str, new_status: str, notes: str = ""):
        """Update lead status"""
        leads = self._load_json(self.leads_file)
        
        if lead_id not in leads:
            print(f"Lead {lead_id} not found!")
            return False
        
        old_status = leads[lead_id]["status"]
        leads[lead_id]["status"] = new_status
        leads[lead_id]["last_contact"] = datetime.now().isoformat()
        
        if notes:
            leads[lead_id]["notes"] += f"\n[{datetime.now().isoformat()}] {notes}"
        
        self._save_json(self.leads_file, leads)
        
        # Log interaction
        self._log_interaction(lead_id, "status_change", 
                             f"Status: {old_status} -> {new_status}. {notes}")
        
        return True
    
    def add_interaction(self, lead_id: str, interaction_type: str, 
                       details: str, outgoing: bool = True):
        """Log an interaction with a lead"""
        self._log_interaction(lead_id, interaction_type, details, outgoing)
        
        # Update last contact
        leads = self._load_json(self.leads_file)
        if lead_id in leads:
            leads[lead_id]["last_contact"] = datetime.now().isoformat()
            self._save_json(self.leads_file, leads)
    
    def _log_interaction(self, lead_id: str, interaction_type: str, 
                        details: str, outgoing: bool = True):
        """Internal: log interaction"""
        interactions = self._load_json(self.interactions_file)
        
        interaction_id = f"int_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{lead_id[:8]}"
        interactions[interaction_id] = {
            "id": interaction_id,
            "lead_id": lead_id,
            "type": interaction_type,  # lead_created, message_sent, message_received, status_change, etc.
            "details": details,
            "outgoing": outgoing,
            "timestamp": datetime.now().isoformat()
        }
        
        self._save_json(self.interactions_file, interactions)
    
    def get_lead(self, lead_id: str) -> Optional[Dict]:
        """Get lead by ID"""
        leads = self._load_json(self.leads_file)
        return leads.get(lead_id)
    
    def get_leads_by_status(self, status: str) -> List[Dict]:
        """Get all leads with a specific status"""
        leads = self._load_json(self.leads_file)
        return [lead for lead in leads.values() if lead["status"] == status]
    
    def get_leads_needing_followup(self, days: int = 3) -> List[Dict]:
        """Get leads that haven't been contacted in X days"""
        leads = self._load_json(self.leads_file)
        cutoff = datetime.now() - timedelta(days=days)
        
        results = []
        for lead in leads.values():
            last_contact = datetime.fromisoformat(lead["last_contact"])
            if last_contact < cutoff and lead["status"] not in ["converted", "churned"]:
                results.append(lead)
        
        return results
    
    def get_interactions(self, lead_id: str) -> List[Dict]:
        """Get all interactions for a lead"""
        interactions = self._load_json(self.interactions_file)
        return [i for i in interactions.values() if i["lead_id"] == lead_id]
    
    def get_pipeline_summary(self) -> Dict:
        """Get pipeline summary"""
        leads = self._load_json(self.leads_file)
        
        summary = {
            "total_leads": len(leads),
            "by_status": {},
            "by_source": {},
            "conversion_rate": 0.0
        }
        
        for lead in leads.values():
            status = lead["status"]
            source = lead["source"]
            
            summary["by_status"][status] = summary["by_status"].get(status, 0) + 1
            summary["by_source"][source] = summary["by_source"].get(source, 0) + 1
        
        # Calculate conversion rate
        converted = summary["by_status"].get("converted", 0)
        if summary["total_leads"] > 0:
            summary["conversion_rate"] = round(converted / summary["total_leads"] * 100, 1)
        
        return summary
    
    def add_tag(self, lead_id: str, tag: str):
        """Add tag to lead"""
        leads = self._load_json(self.leads_file)
        if lead_id in leads:
            if tag not in leads[lead_id]["tags"]:
                leads[lead_id]["tags"].append(tag)
                self._save_json(self.leads_file, leads)
    
    def export_leads(self, format: str = "json") -> str:
        """Export leads to various formats"""
        leads = self._load_json(self.leads_file)
        
        if format == "json":
            return json.dumps(leads, indent=2)
        elif format == "csv":
            # Simple CSV export
            lines = ["id,name,source,status,created_at,last_contact,tags"]
            for lead in leads.values():
                tags = "|".join(lead.get("tags", []))
                lines.append(f"{lead['id']},{lead['name']},{lead['source']},{lead['status']},{lead['created_at']},{lead['last_contact']},{tags}")
            return "\n".join(lines)
        else:
            return json.dumps(leads, indent=2)

def main():
    """Test the lead tracker"""
    tracker = LeadTracker()
    
    # Add test leads
    tracker.add_lead(
        lead_id="tg_123456",
        name="John Tan",
        source="telegram_bot",
        contact_info={"telegram_username": "@johntan"},
        notes="Met in Shopee Sellers SG group"
    )
    
    tracker.add_lead(
        lead_id="fb_789012",
        name="Sarah Lim",
        source="facebook_group",
        contact_info={"facebook": "sarah.lim.123"},
        notes="Commented on pricing post"
    )
    
    # Update status
    tracker.update_status("tg_123456", "engaged", "Replied to audit offer")
    tracker.update_status("fb_789012", "audit_sent", "Sent 3 competitor links")
    
    # Add interactions
    tracker.add_interaction("tg_123456", "message_received", "Interested in price tracking", outgoing=False)
    tracker.add_interaction("fb_789012", "message_sent", "Sent sample audit report", outgoing=True)
    
    # Get summary
    summary = tracker.get_pipeline_summary()
    print("Pipeline Summary:")
    print(json.dumps(summary, indent=2))
    
    # Get leads needing followup
    followups = tracker.get_leads_needing_followup(days=1)
    print(f"\nLeads needing followup: {len(followups)}")
    
    # Export
    print("\n--- CSV Export ---")
    print(tracker.export_leads(format="csv"))

if __name__ == "__main__":
    main()
