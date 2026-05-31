#!/usr/bin/env python3
"""
FastAPI Backend for Susan's Outreach Dashboard
Serves real data from group_monitor + lead_tracker modules
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import sys
import json
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from pydantic import BaseModel

# Add parent dir to path so we can import existing modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from group_monitor import GroupMonitor, ReplyDrafter
from lead_tracker import LeadTracker

app = FastAPI(title="Susan Outreach API", version="1.0.0")

# CORS — allow dashboard to fetch from anywhere
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize data modules
data_dir = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(data_dir, exist_ok=True)

monitor = GroupMonitor(data_dir=data_dir)
tracker = LeadTracker(data_dir=data_dir)
drafter = ReplyDrafter()

# ─── API Models ───────────────────────────────────────────────────────────────

class OpportunityOut(BaseModel):
    id: str
    source: str
    author: str
    message_text: str
    timestamp: str
    score: int
    type: List[str]
    matched_keywords: Dict
    status: str
    drafted_reply: Optional[str] = None

class LeadOut(BaseModel):
    id: str
    name: str
    source: str
    status: str
    contact_info: Dict
    notes: str
    created_at: str
    last_contact: str
    audit_count: int
    competitor_links: List[str]
    tags: List[str]

class PipelineSummary(BaseModel):
    total_leads: int
    by_status: Dict[str, int]
    by_source: Dict[str, int]
    conversion_rate: float

class StatsOut(BaseModel):
    new_opportunities: int
    leads_today: int
    conversion_rate: float
    followups_needed: int

class StatusUpdate(BaseModel):
    status: str
    notes: Optional[str] = ""

class DraftCreate(BaseModel):
    draft_text: str

# ─── Endpoints ────────────────────────────────────────────────────────────────

@app.get("/api/stats", response_model=StatsOut)
def get_stats():
    """Header stats for dashboard"""
    opps = monitor.get_opportunities(status="new", hours_back=24)
    pipeline = tracker.get_pipeline_summary()
    followups = tracker.get_leads_needing_followup(days=3)

    # Count leads created today
    leads = tracker._load_json(tracker.leads_file)
    today_str = datetime.now().strftime("%Y-%m-%d")
    leads_today = sum(
        1 for l in leads.values()
        if l.get("created_at", "").startswith(today_str)
    )

    return StatsOut(
        new_opportunities=len(opps),
        leads_today=leads_today,
        conversion_rate=pipeline.get("conversion_rate", 0.0),
        followups_needed=len(followups)
    )

@app.get("/api/opportunities", response_model=List[OpportunityOut])
def get_opportunities(status: str = "new", min_score: int = 3, hours_back: int = 48):
    """Hot opportunities for dashboard"""
    opps = monitor.get_opportunities(status=status, min_score=min_score, hours_back=hours_back)
    # Limit to top 10 for dashboard
    return opps[:10]

@app.get("/api/pipeline", response_model=PipelineSummary)
def get_pipeline():
    """Pipeline summary"""
    return tracker.get_pipeline_summary()

@app.get("/api/leads", response_model=List[LeadOut])
def get_leads(status: Optional[str] = None, limit: int = 20):
    """Recent leads"""
    leads_data = tracker._load_json(tracker.leads_file)
    leads = list(leads_data.values())

    if status:
        leads = [l for l in leads if l["status"] == status]

    # Sort by last_contact desc
    leads.sort(key=lambda x: x.get("last_contact", ""), reverse=True)
    return leads[:limit]

@app.get("/api/followups", response_model=List[LeadOut])
def get_followups(days: int = 3):
    """Leads needing follow-up"""
    return tracker.get_leads_needing_followup(days=days)

@app.post("/api/opportunities/{opp_id}/draft")
def save_draft(opp_id: str, draft: DraftCreate):
    """Save drafted reply for an opportunity"""
    monitor.add_draft_reply(opp_id, draft.draft_text)
    return {"success": True, "opportunity_id": opp_id}

@app.post("/api/opportunities/{opp_id}/skip")
def skip_opportunity(opp_id: str):
    """Mark opportunity as skipped/reviewed"""
    monitor.mark_reviewed(opp_id)
    return {"success": True}

@app.post("/api/leads/{lead_id}/status")
def update_lead_status(lead_id: str, update: StatusUpdate):
    """Update lead status"""
    success = tracker.update_status(lead_id, update.status, update.notes)
    if not success:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"success": True, "lead_id": lead_id, "status": update.status}

@app.post("/api/leads/{lead_id}/followup")
def send_followup(lead_id: str):
    """Log a follow-up interaction"""
    tracker.add_interaction(
        lead_id, "followup_sent",
        "Automated follow-up sent via dashboard",
        outgoing=True
    )
    return {"success": True, "lead_id": lead_id}

@app.post("/api/scan")
def trigger_scan(background_tasks: BackgroundTasks):
    """Trigger a group scan (placeholder — implement actual scan logic)"""
    # In production, this would kick off actual group/channel scanning
    return {
        "success": True,
        "message": "Scan triggered. Check /api/opportunities in a few minutes."
    }

@app.post("/api/digest")
def generate_digest():
    """Generate daily digest text"""
    digest = monitor.generate_daily_digest()
    return {"digest": digest}

@app.post("/api/leads/{lead_id}/audit")
def request_audit(lead_id: str, competitor_links: List[str]):
    """Request competitor audit for a lead"""
    lead = tracker.get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Update lead with competitor links
    leads = tracker._load_json(tracker.leads_file)
    leads[lead_id]["competitor_links"] = competitor_links
    leads[lead_id]["audit_count"] = leads[lead_id].get("audit_count", 0) + 1
    tracker._save_json(tracker.leads_file, leads)

    tracker.add_interaction(
        lead_id, "audit_requested",
        f"Audit requested for {len(competitor_links)} competitors",
        outgoing=True
    )

    return {"success": True, "lead_id": lead_id, "audit_links": competitor_links}

# ─── Static Files ─────────────────────────────────────────────────────────────

# Serve dashboard.html at root
dashboard_path = os.path.join(os.path.dirname(__file__), "dashboard.html")
if os.path.exists(dashboard_path):
    @app.get("/")
    def serve_dashboard():
        return FileResponse(dashboard_path)

# Mount static files if needed
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# ─── Health Check ─────────────────────────────────────────────────────────────

@app.get("/health")
def health_check():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}

# ─── Run ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
