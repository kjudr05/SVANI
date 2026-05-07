"""
SVANI — WebSocket Gateway (Real-time Streaming Audio)
=======================================================
Bhashini Streaming WebSocket bridge for bidirectional audio stream.
Enables <1.2s end-to-end voice-to-voice (V2V) stream latency.

SVANI — WebSocket Gateway (with text_input support for browser Speech API)
"""
from __future__ import annotations
import asyncio, base64, json
from typing import Dict, Set
import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from app.services.pipeline import create_orchestrator, get_orchestrator, remove_orchestrator

logger = structlog.get_logger()
router = APIRouter()
_agent_connections: Set[WebSocket] = set()


@router.websocket("/call/{caller_phone}")
async def citizen_call_ws(
    websocket: WebSocket,
    caller_phone: str,
    lat: float = Query(None),
    lon: float = Query(None),
):
    await websocket.accept()
    orch = create_orchestrator(caller_phone)
    call_id = orch.call_id
    logger.info("Call connected", call_id=call_id, caller=caller_phone)

    try:
        greeting = await orch.greet()
        await websocket.send_json({"type": "greeting", **greeting})
        await _broadcast_agents({"type": "new_call", "call_id": call_id, "caller_phone": caller_phone})

        while True:
            raw = await websocket.receive_text()
            msg = json.loads(raw)
            t = msg.get("type")

            if t == "audio":
                audio_b64 = msg.get("data", "")
                if not audio_b64:
                    continue
                audio_bytes = base64.b64decode(audio_b64)
                result = await orch.process_audio(
                    audio_bytes,
                    caller_lat=msg.get("lat", lat),
                    caller_lon=msg.get("lon", lon),
                )
                await _send_result(websocket, result, call_id)

            elif t == "text_input":
                result = await orch.process_text(
                    text=msg.get("text", ""),
                    language=msg.get("language", "kn"),
                )
                await _send_result(websocket, result, call_id)

            elif t == "end_call":
                end = await orch.end_call("completed")
                await websocket.send_json({"type": "call_ended", **end})
                await _broadcast_agents({"type": "call_ended", "call_id": call_id})
                break

            elif t == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info("Call disconnected", call_id=call_id)
        await orch.end_call("dropped")
        await _broadcast_agents({"type": "call_dropped", "call_id": call_id})
    except Exception as e:
        logger.error("WS error", call_id=call_id, error=str(e))
        try:
            await websocket.send_json({"type": "error", "message": "ತಾಂತ್ರಿಕ ಸಮಸ್ಯೆ. ದಯವಿಟ್ಟು ಮತ್ತೆ ಕರೆ ಮಾಡಿ."})
        except Exception:
            pass
    finally:
        remove_orchestrator(call_id)


async def _send_result(websocket: WebSocket, result: dict, call_id: str):
    """Send result to citizen and push dashboard update to agents."""
    msg_type = result.get("type", "ai_response")
    await websocket.send_json({
        "type": msg_type,
        "call_id": call_id,
        "text": result.get("text", ""),
        "language": result.get("language", "kn"),
        "stage": result.get("stage", ""),
        "ticket_id": result.get("ticket_id"),
        "restatement": result.get("restatement"),
        "confirmation_question": result.get("confirmation_question"),
        "should_escalate": result.get("should_escalate", False),
        "latency_ms": result.get("total_latency_ms"),
        "transcription": result.get("transcription"),
    })
    if result.get("should_escalate"):
        await websocket.send_json({
            "type": "escalation",
            "call_id": call_id,
            "reason": result.get("escalation_reason"),
        })
    # Multimodal "Show Me" evidence — Sarvam-VL video verification link
    if result.get("request_video") or (result.get("ai_response") or {}).get("request_video_verification"):
        verification_url = f"https://svani.karnataka.gov.in/verify/{call_id}"
        await websocket.send_json({
            "type": "video_verification_request",
            "call_id": call_id,
            "url": verification_url,
            "message": "ದಯವಿಟ್ಟು ಈ ಲಿಂಕ್ ಮೂಲಕ 10 ಸೆಕೆಂಡ್ ವೀಡಿಯೋ ಕಳಿಸಿ (Multimodal Show-Me evidence):",
        })
    if result.get("dashboard_update"):
        await _broadcast_agents({
            "type": "dashboard_update",
            **result["dashboard_update"],
        })


@router.websocket("/dashboard")
async def agent_dashboard_ws(websocket: WebSocket):
    await websocket.accept()
    _agent_connections.add(websocket)
    logger.info("Agent dashboard connected")
    try:
        await websocket.send_json({"type": "connected", "message": "SVANI Agent Dashboard"})
        while True:
            try:
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                data = json.loads(raw)
                if data.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "heartbeat"})
    except WebSocketDisconnect:
        logger.info("Agent dashboard disconnected")
    finally:
        _agent_connections.discard(websocket)


async def _broadcast_agents(data: dict):
    dead = set()
    for ws in _agent_connections:
        try:
            await ws.send_json(data)
        except Exception:
            dead.add(ws)
    for ws in dead:
        _agent_connections.discard(ws)
