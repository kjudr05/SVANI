# 🎙️ S.V.A.N.I — Sovereign Voice Assistant for National Interactions

> **AI for Bharat 2026 Hackathon**  
> PAN IIT Bangalore Alumni Association × Government of Karnataka  
> Theme 12: AI for 1092 Helpline

**Swarajya-Vani: Bridging the Dialect and Distance Gap**

---

## 🔑 Core Insight

> *"The biggest failure is not lack of response — but wrong response due to wrong understanding."*

SVANI is built around one principle: **verify understanding before action**. Every citizen interaction goes through an explicit confirmation loop before any response is dispatched.

---

## 🔄 The Verification Loop (Core Innovation)

```
Citizen speaks (any language/dialect)
         │
         ▼
  ┌─────────────────────────────────┐
  │   TRI-STREAM PARALLEL PIPELINE  │
  │  Stream 1: Whisper ASR → NLU    │
  │  Stream 2: Acoustic Intelligence │
  │  Stream 3: Digital Twin GIS/IoT  │
  └──────────────┬──────────────────┘
                 │
                 ▼
       AI extracts: Category + Location + Entities
                 │
                 ▼
  ┌──────────────────────────────────────┐
  │        VERIFICATION RESTATEMENT      │
  │  "ನಾನು ಅರ್ಥ ಮಾಡಿಕೊಂಡಿದ್ದೇನೆ:          │
  │   Koramangala-alli road damage ide.  │
  │   ಸರಿಯಾಗಿ ಅರ್ಥ ಮಾಡಿಕೊಂಡಿದ್ದೇನಾ?"     │
  └──────────────┬───────────────────────┘
                 │
        ┌────────┴────────┐
        ▼                 ▼
   YES (ಹೌದು)         NO (ಇಲ್ಲ)
        │                 │
  Confirmed →       Ask to re-explain →
  Ticket ID          Retry (max 2x) →
  + Action Plan      Human handover
```

---

## ✨ Feature Set

| Feature | Description | Eval Criterion |
|---|---|---|
| 🔄 **Verification Loop** | AI restates → citizen confirms/corrects | 20% weight |
| 🗣️ **Voice-to-Voice** | Full spoken interaction, no typing needed | 25% weight |
| 🌐 **Dialect-Aware NLU** | Dharwad, Mangaluru, North KA, Bangalore Urban | 15% weight |
| 💓 **Acoustic Empathy** | Distress score + environmental fingerprinting | 15% weight |
| 🖥️ **HITL Dashboard** | Agent sees AI reasoning, can edit/override | 15% weight |
| 🏗️ **Open Source Stack** | Whisper + Ollama + FastAPI — 100% free | 10% weight |
| 📚 **Learning Store** | Every correction stored as training signal | Bonus |
| 🌊 **Digital Twin** | Karnataka GIS + IoT cross-reference | Bonus |
| 🏛️ **Bhasha Daan** | Dialect corpus contribution pipeline | Bonus |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    SVANI BACKEND (FastAPI)               │
│                                                         │
│  ┌────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │ Whisper    │  │  Acoustic    │  │  Digital Twin  │  │
│  │ ASR (local)│  │  Intelligence│  │  GIS + IoT     │  │
│  │ + Dialect  │  │  CNN Prosody │  │  Karnataka     │  │
│  │ Normalizer │  │  + Env Scan  │  │  Live Data     │  │
│  └─────┬──────┘  └──────┬───────┘  └───────┬────────┘  │
│        └────────────────┼──────────────────┘            │
│                         ▼                               │
│              ┌─────────────────────┐                    │
│              │   Ollama LLM        │                    │
│              │   (llama3.2 local)  │                    │
│              └─────────┬───────────┘                    │
│                        ▼                                │
│              ┌─────────────────────┐                    │
│              │  Verification Engine│  ← THE CORE        │
│              │  Restate → Confirm  │                    │
│              └─────────┬───────────┘                    │
│                        │                                │
│              ┌─────────┴───────────┐                    │
│              │   Learning Store    │  ← SQLite audit    │
│              └─────────────────────┘                    │
└─────────────────────────────────────────────────────────┘
         │                              │
         ▼                              ▼
┌─────────────────┐            ┌──────────────────┐
│ Citizen Portal  │            │  Agent Dashboard  │
│ React + Browser │            │  React + Recharts │
│ Speech API      │            │  Real-time WS     │
│ Port 3000       │            │  Port 3001        │
└─────────────────┘            └──────────────────┘
```

---

## 🏛️ Production Stack (India DPI Native)

SVANI is designed to run on India's national AI infrastructure:

| Layer | Dev/Demo | Production |
|---|---|---|
| **ASR/TTS** | OpenAI Whisper + gTTS | **Bhashini NHLT** (Bulbul V3) |
| **LLM** | Ollama Llama3.2 | **Sarvam-M 2026** / Gemini Flash |
| **Execution** | Docker / local | **VoicERA 2026 Stack** |
| **Cloud** | Any cloud | **Yotta Sovereign Cloud** (data stays in India) |
| **Voice** | Browser WebRTC | **WebRTC** SIP/PSTN bridge (<1.2s) |

> **Sovereignty Guarantee**: In production, no citizen data ever leaves the Bhashini/Yotta ecosystem, fully compliant with India's 2026 Data Governance Policy and **National DPI** (Digital Public Infrastructure).

## 🚀 Quick Start

### Option A: Docker (Recommended)
```bash
git clone https://github.com/YOUR_USERNAME/svani.git
cd svani
cp .env.example .env
docker-compose up --build
```

### Option B: Local (No Docker)
```bash
git clone https://github.com/YOUR_USERNAME/svani.git
cd svani
bash infra/scripts/run_local.sh
```

### Access
| Service | URL |
|---|---|
| 🌐 Citizen Portal | http://localhost:3000 |
| 📊 Agent Dashboard | http://localhost:3001 |
| 📡 API Docs | http://localhost:8000/docs |
| ❤️ Health Check | http://localhost:8000/health/ |

---

## 🤖 AI Stack (100% Open Source — No API Keys!)

| Component | Technology | Why |
|---|---|---|
| **ASR** | OpenAI Whisper (local) + **Bhashini NHLT** (production) | Native Kannada/Hindi/English support |
| **LLM** | Ollama/Llama3.2 (local) + **Sarvam-M** / Gemini Flash (production) | Indian language reasoning |
| **TTS** | gTTS / espeak-ng + **Bhashini Bulbul V3** (production) | Empathetic Indian voice |
| **Infra** | Docker / **VoicERA 2026 Stack** / **Yotta Sovereign Cloud** | India DPI-native deployment |
| **Voice** | **WebRTC** (<1.2s latency) | Real-time bidirectional audio |
| **LLM** | Ollama + Llama 3.2 (local) | Free, privacy-preserving, runs offline |
| **TTS** | gTTS / espeak-ng | Multi-language synthesis |
| **Acoustic AI** | librosa + scipy | Real-time prosody + environment detection |
| **Backend** | FastAPI + WebSockets | Sub-1.5s response latency |
| **Frontend** | React 18 + Browser Speech API | Works without plugins |

---

## 🌐 Supported Languages & Dialects

| Language | Code | Dialects Handled |
|---|---|---|
| ಕನ್ನಡ (Kannada) | `kn` | Bangalore Urban, North Karnataka (Dharwad), Coastal (Mangaluru/Tulu-inflected), Mysuru |
| हिंदी (Hindi) | `hi` | Standard Hindi |
| English | `en` | Indian English |
| Mixed (Kannanglish) | `mixed` | Code-switched urban speech |

### Dialect Confirmation Phrases Recognized
- **Bangalore Urban**: ಹೌದು, ಸರಿ, yes madi, okay madi
- **North Karnataka**: ಹೌದ್ರಿ, ಹೌದ್ರೀ, ಸರಿs, ಅದs
- **Coastal**: ಆವು, ಹಾಂ ಮಾರ್ರೆ, ಸರಿ ಮಾರ್ರೆ
- **Hindi**: हाँ, सही है, बिल्कुल, ठीक है
- **English**: yes, correct, that's right, confirmed

---

## 📋 Grievance Categories (Karnataka UBID)

`FLOOD` · `FIRE` · `ROAD_DAMAGE` · `POWER_OUTAGE` · `WATER_SUPPLY`  
`LAW_ORDER` · `MEDICAL_EMERGENCY` · `TREE_FALL` · `BUILDING_COLLAPSE`  
`MISSING_PERSON` · `OTHER`

---

## 📁 Project Structure

```
svani/
├── backend/                  # FastAPI — Core AI Engine
│   └── app/
│       ├── adapters/
│       │   ├── whisper_asr.py      # Local Whisper ASR + Dialect Detection
│       │   └── ollama_llm.py       # Local Ollama LLM adapter
│       ├── services/
│       │   ├── pipeline.py         # Master orchestrator
│       │   ├── verification_engine.py  # ★ THE CORE — Verify before act
│       │   ├── acoustic_engine.py  # Prosody + Environment detection
│       │   ├── digital_twin.py     # Karnataka GIS + IoT overlay
│       │   ├── bhasha_daan.py      # Dialect corpus contribution
│       │   └── learning_store.py   # Feedback → training signals
│       ├── api/routes/
│       │   └── websocket_gateway.py # Realtime WebSocket handler
│       └── models/schemas.py       # Pydantic schemas
├── dashboard/                # React — HITL Agent Command Center
│   └── src/
│       ├── pages/AgentDashboard.jsx
│       ├── pages/AnalyticsPage.jsx
│       ├── components/SentimentMeter.jsx
│       ├── components/GrievanceForm.jsx
│       └── store/callStore.js
├── frontend/                 # React — Citizen Voice Portal
│   └── src/App.jsx
├── docker-compose.yml        # Full stack deployment
├── infra/scripts/
│   ├── push_to_github.sh     # One-command GitHub push
│   └── run_local.sh          # Local dev without Docker
└── .env.example              # Configuration template
```

---

## 🎓 How the Verification Loop Works (Technical)

```python
# 1. Citizen speaks: "ಮಳೆ ತುಂಬಾ ಜಾಸ್ತಿ, ನೀರು ಮನೆ ಒಳಗೆ ಬರ್ತಿದೆ"
# 2. Whisper transcribes → Dialect detected: COASTAL
# 3. Ollama extracts: category=FLOOD, location=unknown, urgency=HIGH
# 4. Verification Engine builds restatement:
restate = "ನಾನು ಅರ್ಥ ಮಾಡ್ಕಂಡದ್ದು: ನಿಮ್ಮ ಮನೆಯಲ್ಲಿ ಪ್ರವಾಹ ಉಂಟು."
confirm = "ಇದು ಸರಿ ಇಲ್ಲೆನಾ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಹೇಳಿ."
# 5. Citizen says "ಆವು" (Coastal Kannada for "yes")
# 6. YES_SIGNALS matches → CONFIRMED
# 7. Ticket KA-1092-ABC123 issued
# 8. Agent dashboard shows: FLOOD · CONFIRMED · Coastal dialect · Distress: 0.74
# 9. Learning signal stored for model improvement
```

---

## 🛡️ Human-in-the-Loop Guardrails

The system **always** escalates to human agent when:

1. Verification fails twice (citizen keeps saying "no")
2. Distress score ≥ 0.85 (extreme panic/crying detected)
3. Critical categories: FIRE, MEDICAL_EMERGENCY, BUILDING_COLLAPSE
4. Environmental signals: sirens, crying, impact sounds in background audio
5. AI confidence < 0.72 after LLM processing

Escalation is **graceful** — the agent receives the full context packet:
- Transcription + Translation
- Acoustic features + Distress timeline  
- Partial entity extraction
- All verification attempts and citizen responses

---

## 📊 Evaluation Alignment

| Criterion | Weight | SVANI Feature |
|---|---|---|
| Voice-to-voice assistance | 25% | WebSocket audio streaming, Browser Speech API, Whisper ASR, Ollama TTS |
| Understanding verification | 20% | VerificationEngine — restate → confirm → learn |
| Dialect & cultural understanding | 15% | 4 Kannada dialects + confirmation phrase detection |
| Sentiment & emotional awareness | 15% | Acoustic CNN — distress score, sentiment label, env fingerprinting |
| Agent ease of use | 15% | HITL dashboard — sentiment meter, auto-filled forms, one-click takeover |
| Technical design | 10% | FastAPI async, parallel streams, SQLite learning store, Docker |

---

## 📜 License

MIT — Built for the public good, for every citizen of Karnataka.

---

*"ಜನರ ಧ್ವನಿ, ರಾಜ್ಯದ ಬುದ್ಧಿಮತ್ತೆಯಿಂದ ಅರ್ಥ ಮಾಡಿಕೊಂಡಿದೆ."*  
*"The Voice of the People, Understood by the Intelligence of the State."*
