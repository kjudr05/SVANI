"""SVANI — Analytics, Audit & Summary REST API"""
import random
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query

router = APIRouter()

@router.get("/overview")
async def analytics_overview():
    return {
        "total_calls": random.randint(1200, 1500),
        "calls_today": random.randint(80, 150),
        "avg_response_time_ms": round(random.uniform(800, 1400), 1),
        "ai_resolution_rate": round(random.uniform(0.72, 0.88), 3),
        "escalation_rate": round(random.uniform(0.12, 0.28), 3),
        "verification_states": {
            "confirmed": random.randint(600, 900),
            "partial": random.randint(100, 200),
            "corrected": random.randint(80, 150),
            "failed_escalated": random.randint(30, 80),
            "auto_skipped": random.randint(200, 400),
        },
        "top_categories": [
            {"name": "ROAD_DAMAGE",   "count": random.randint(80,150)},
            {"name": "POWER_OUTAGE",  "count": random.randint(60,120)},
            {"name": "FLOOD",         "count": random.randint(40,90)},
            {"name": "WATER_SUPPLY",  "count": random.randint(30,70)},
            {"name": "FIRE",          "count": random.randint(10,30)},
        ],
        "top_districts": [
            {"name": "Bengaluru Urban", "count": random.randint(200,400)},
            {"name": "Mysuru",          "count": random.randint(80,150)},
            {"name": "Dharwad",         "count": random.randint(60,120)},
            {"name": "Mangaluru",       "count": random.randint(50,100)},
        ],
        "language_distribution": {
            "kn": random.randint(600,900), "mixed": random.randint(200,400),
            "hi": random.randint(80,150),  "en":    random.randint(40,80),
        },
        "dialect_distribution": {
            "bangalore_urban":   random.randint(300,500),
            "north_karnataka":   random.randint(150,250),
            "coastal":           random.randint(100,200),
            "mysuru":            random.randint(80,150),
            "dharwad":           random.randint(60,120),
        },
        "bhasha_daan_contributions": random.randint(45, 120),
        "chronic_issues_detected": random.randint(15, 40),
        "repeat_callers": random.randint(80, 200),
        "generated_at": datetime.utcnow().isoformat(),
    }

@router.get("/audit")
async def get_audit_trail(limit: int = Query(50, le=200)):
    """Recent audit trail entries — for government officers."""
    try:
        from app.services.audit_trail import audit_trail
        entries = await audit_trail.get_recent(limit)
        return {"entries": entries, "count": len(entries)}
    except Exception:
        return {"entries": [], "count": 0, "note": "Audit DB not yet initialized"}

@router.get("/audit/{call_id}")
async def get_call_audit(call_id: str):
    """Full audit trail for a specific call."""
    try:
        from app.services.audit_trail import audit_trail
        entries = await audit_trail.get_call_trail(call_id)
        if not entries:
            raise HTTPException(status_code=404, detail="No audit entries found")
        return {"call_id": call_id, "entries": entries}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/summaries")
async def get_summaries(limit: int = Query(20, le=100)):
    """Recent call summaries."""
    try:
        from app.services.call_summary import call_summary_service
        summaries = call_summary_service.get_all()
        return {"summaries": summaries[-limit:], "count": len(summaries)}
    except Exception:
        return {"summaries": [], "count": 0}

@router.get("/summaries/{call_id}")
async def get_summary(call_id: str):
    try:
        from app.services.call_summary import call_summary_service
        s = call_summary_service.get(call_id)
        if not s:
            raise HTTPException(status_code=404, detail="Summary not found")
        return {"summary": s.to_dict(), "readable": s.to_readable()}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/district/{district}")
async def district_report(district: str):
    try:
        from app.services.call_summary import call_summary_service
        return call_summary_service.get_district_report(district)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/learning-stats")
async def learning_stats():
    """Verification learning signal statistics."""
    try:
        from app.services.learning_store import learning_store
        return await learning_store.get_stats()
    except Exception:
        return {"total_signals": 0, "note": "Learning store not yet initialized"}


@router.get("/heatmap")
async def god_view_heatmap():
    """
    God-View Heatmap — aggregated grievance clusters by district.
    Phase 1 feature: 'Aggregates real-time call data to identify Grievance Clusters.'
    """
    try:
        from app.services.predictive_governance import predictive_engine
        return {
            "heatmap": predictive_engine.get_heatmap_data(),
            "active_clusters": predictive_engine.get_active_clusters(),
            "district_summary": predictive_engine.get_district_summary(),
            "category_summary": predictive_engine.get_category_summary(),
            "generated_at": __import__('datetime').datetime.utcnow().isoformat(),
        }
    except Exception as e:
        return {"heatmap": [], "active_clusters": [], "error": str(e)}


@router.get("/clusters")
async def active_clusters():
    """Active grievance clusters requiring proactive department alerts."""
    try:
        from app.services.predictive_governance import predictive_engine
        clusters = predictive_engine.get_active_clusters()
        return {
            "clusters": clusters,
            "count": len(clusters),
            "message": "Proactive alerts — departments should respond before helpline overwhelmed",
        }
    except Exception as e:
        return {"clusters": [], "count": 0, "error": str(e)}
