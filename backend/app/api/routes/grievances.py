"""SVANI — REST API: Grievances"""
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query
from app.models.schemas import GrievanceCategory

router = APIRouter()

# In-memory store for demo; replace with MySQL in production
_grievances = []

@router.get("/")
async def list_grievances(
    category: Optional[GrievanceCategory] = None,
    district: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(50, le=200),
):
    """List grievances with optional filters."""
    results = _grievances
    if category:
        results = [g for g in results if g.get("category") == category]
    if district:
        results = [g for g in results if g.get("district") == district]
    if status:
        results = [g for g in results if g.get("status") == status]
    return {"grievances": results[:limit], "total": len(results)}


@router.get("/stats/summary")
async def grievance_summary():
    """High-level stats for the dashboard."""
    from collections import Counter
    cats = Counter(g.get("category", "other") for g in _grievances)
    return {
        "total": len(_grievances),
        "by_category": dict(cats),
        "open": sum(1 for g in _grievances if g.get("status") == "open"),
        "resolved": sum(1 for g in _grievances if g.get("status") == "resolved"),
    }


@router.get("/{grievance_id}")
async def get_grievance(grievance_id: str):
    g = next((g for g in _grievances if g.get("id") == grievance_id), None)
    if not g:
        raise HTTPException(status_code=404, detail="Grievance not found")
    return g
