# SVANI — Production Deployment Guide

## Production Infrastructure — India DPI Stack

SVANI's production deployment runs entirely on India's national AI infrastructure:

```
Bhashini NHLT (ASR/TTS) ──→ VoicERA 2026 Stack ──→ Yotta Sovereign Cloud
         ↑                           ↑                        ↑
  National language AI         Low-latency execution    Data sovereignty
  (data stays in India)        (<1.2s WebRTC)           (no foreign cloud)
```

**Bhashini NHLT**: Replaces Whisper for production ASR — natively supports all Indian languages including Kannada dialects, Tamil, Telugu, Hindi without English pivot translation.

**VoicERA 2026 Stack**: The open-source execution layer for Indian voice AI — handles WebRTC session management, audio encoding, and sub-1.2s pipeline execution.

**Yotta Sovereign Cloud**: All citizen data stays within India's sovereign cloud infrastructure, compliant with DPDP Act 2023. No data ever leaves the Bhashini ecosystem.

---

## Real-World Telephony Integration (SIP/PSTN)

SVANI is designed to plug into the Karnataka 1092 existing telephony infrastructure
via a standard SIP trunk. No citizen-facing hardware changes needed.

```
Citizen calls 1092
      │
      ▼
┌─────────────────────────────┐
│  Telco / PSTN / VoIP        │
│  (existing Karnataka infra) │
└──────────────┬──────────────┘
               │ SIP INVITE
               ▼
┌─────────────────────────────┐
│  Asterisk / FreeSWITCH      │  ← Open source SIP server
│  (bridges PSTN ↔ WebRTC)    │
└──────────────┬──────────────┘
               │ WebRTC / WebSocket audio
               ▼
┌─────────────────────────────┐
│  SVANI Backend (FastAPI)    │  ← This repo
│  Tri-stream AI pipeline     │
└──────────────┬──────────────┘
               │ WebSocket events
               ▼
┌─────────────────────────────┐
│  Agent Dashboard (React)    │
│  + Audit Trail + Summaries  │
└─────────────────────────────┘
```

### SIP Integration Steps
```bash
# 1. Install Asterisk (open source PBX)
apt install asterisk

# 2. Configure SIP trunk in /etc/asterisk/pjsip.conf
# 3. Route 1092 DID to SVANI WebSocket endpoint
# 4. SVANI handles audio via WebRTC bridge
```

---

## Scalability Architecture

### Current (Hackathon / Pilot)
- Single Docker Compose on 1 VM
- Handles ~50 concurrent calls
- SQLite → Redis for session state

### Phase 2 (District Rollout, 500 calls)
```
                    Load Balancer (Nginx)
                   /        |         \
          Worker 1      Worker 2    Worker 3
          FastAPI        FastAPI      FastAPI
             \              |            /
              ── Redis Cluster (sessions) ──
              ── MySQL (audit + summaries) ──
              ── Ollama (2x GPU nodes) ──────
```

### Phase 3 (State-wide, 10,000 calls)
```
Kubernetes cluster on NIC/MeitY cloud (India-sovereign)
  - SVANI pods: auto-scale 10–200 replicas
  - Whisper ASR: GPU node pool (A100)
  - Ollama LLM: vLLM inference server
  - ScyllaDB: high-throughput event logs
  - Bhashini NHLT: plug-in replacement for Whisper
```

---

## Cost Model (Per Call)

| Component | Cost (CPU-only) | Cost (GPU) |
|-----------|----------------|------------|
| Whisper ASR (base model) | ~₹0.02 / call | ~₹0.005 / call |
| Ollama LLM (llama3.2) | ~₹0.05 / call | ~₹0.01 / call |
| Redis session | ~₹0.001 / call | same |
| Storage (audit + summary) | ~₹0.001 / call | same |
| **Total** | **~₹0.07 / call** | **~₹0.02 / call** |

Current 1092 call cost estimate: ₹8–15 / call (human agent)
**SVANI reduces AI-handled calls to ₹0.07 each — ~99% cost reduction for automated calls**

---

## Data Privacy & Sovereignty

- All AI runs **locally** (Whisper + Ollama) — no data leaves the server
- Option to run on **NIC/MeitY cloud** (India-sovereign infrastructure)
- Phone numbers are **one-way hashed** (SHA-256) before storage
- Audio never stored — only transcripts (with citizen consent for Bhasha Daan)
- Compliant with **IT Act 2000** and **DPDP Act 2023**

---

## Extending to Other State Helplines

SVANI is built as a configurable engine:

```yaml
# config/helpline.yml
helpline:
  number: "1092"
  state: "Karnataka"
  languages: [kn, hi, en]
  dialects: [dharwad, mangaluru, bangalore_urban, mysuru]
  categories:
    - flood, fire, road_damage, power_outage, water_supply
    - law_order, medical_emergency, tree_fall, building_collapse
  escalation_threshold: 0.65
  verification_max_attempts: 2
```

To deploy for another state (e.g., Tamil Nadu 1100):
1. Update `languages: [ta, hi, en]`
2. Add Tamil dialect markers to `whisper_asr.py`
3. Update grievance categories for state UBID
4. Redeploy — same codebase, different config

---

## Monitoring & SLA

```bash
# Prometheus metrics exposed at /metrics
# Key SLAs:
- End-to-end response latency: < 1.5s (p95)
- ASR accuracy (Kannada): > 85%
- Verification confirmation rate: > 78%
- Human escalation rate: < 25%
- System uptime: 99.9% (3 replicas)
```
