"""SVANI — REST API: Calls"""
from fastapi import APIRouter, HTTPException
from app.services.pipeline import _active_orchestrators
from app.core.redis_client import redis_client

router = APIRouter()

@router.get("/active")
async def get_active_calls():
    """List all currently active call sessions."""
    sessions = []
    for call_id, orch in _active_orchestrators.items():
        sessions.append({
            "call_id": call_id,
            "caller_phone": orch.caller_phone,
            "status": orch.session.status,
            "distress_score": orch.session.distress_score,
            "language": orch.session.language,
            "dialect": orch.session.dialect,
            "ai_confidence": orch.session.ai_confidence,
        })
    return {"active_calls": sessions, "count": len(sessions)}


@router.get("/{call_id}")
async def get_call(call_id: str):
    """Get details of a specific call session."""
    orch = _active_orchestrators.get(call_id)
    if orch:
        return orch.session.dict()

    # Check Redis for recent completed calls
    data = await redis_client.get(f"svani:session:{call_id}")
    if data:
        return {"session": data, "source": "redis"}

    raise HTTPException(status_code=404, detail="Call not found")
