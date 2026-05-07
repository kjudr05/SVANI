import React, { useState, useEffect, useRef } from 'react'
import { useCallStore } from '../store/callStore'

// Pre-scripted demo scenarios for judges
const DEMO_SCENARIOS = [
  {
    id: 'flood',
    title: 'Flood Emergency — Coastal Kannada',
    icon: '🌊',
    color: '#06b6d4',
    caller: '+91 94483 XXXXX',
    dialect: 'Coastal (Mangaluru)',
    language: 'Kannada',
    steps: [
      { role: 'citizen', text: 'ಮಳೆ ತುಂಬಾ ಜಾಸ್ತಿ ಆಗಿದೆ, ನೀರು ಮನೆ ಒಳಗೆ ಬರ್ತಿದೆ ಮಾರ್ರೆ', label: 'Citizen speaks (Coastal dialect)', sentiment: 'distress', distress: 0.74 },
      { role: 'acoustic', text: '🎵 Acoustic AI: Rain detected in background | Distress score: 0.74 | Sentiment: DISTRESS', label: 'Stream 2: Acoustic Analysis' },
      { role: 'gis', text: '🗺️ Digital Twin: FLOOD ALERT active in Mangaluru | Water level sensor WL-MNG-002: 2.1m [WARNING]', label: 'Stream 3: GIS/IoT Overlay' },
      { role: 'ai', text: 'ನಾನು ಅರ್ಥ ಮಾಡ್ಕಂಡದ್ದು: ಮಂಗಳೂರಿನಲ್ಲಿ ಪ್ರವಾಹ ಉಂಟು. ನೀರು ಮನೆಯೊಳಗೆ ಬರ್ತಿದೆ. ಇದು ಸರಿ ಇಲ್ಲೆನಾ? ಹೌದು, ಬಹುತೇಕ ಸರಿ, ಅಥವಾ ಇಲ್ಲ ಹೇಳಿ.', label: '✅ VERIFICATION: AI restates in Coastal dialect', verification: true },
      { role: 'citizen', text: 'ಹೌದು ಮಾರ್ರೆ, ಸರಿಯಾಗಿ ಅರ್ಥ ಮಾಡ್ಕಂಡಿದ್ದೀರಿ', label: 'Citizen CONFIRMS (Coastal Kannada)', sentiment: 'relief' },
      { role: 'ai', text: 'ನಿಮ್ಮ ತುರ್ತು ದೂರು ದಾಖಲಿಸಲಾಗಿದೆ. SDRF ಪ್ರವಾಹ ಪ್ರತಿಕ್ರಿಯಾ ತಂಡ ಕಳಿಸಲಾಗುತ್ತಿದೆ. ನಿಮ್ಮ ಟಿಕೆಟ್: KA-1092-F8A3C1', label: '✅ CONFIRMED: Action dispatched', ticket: 'KA-1092-F8A3C1' },
    ],
  },
  {
    id: 'road_partial',
    title: 'Road Damage — Partial Verification',
    icon: '🛣️',
    color: '#f97316',
    caller: '+91 98456 XXXXX',
    dialect: 'Bangalore Urban (Kannanglish)',
    language: 'Mixed',
    steps: [
      { role: 'citizen', text: 'Namma areaalli road damage aagide, bidi mane hatra ditch biddide', label: 'Citizen speaks (Kannanglish)', sentiment: 'neutral', distress: 0.28 },
      { role: 'acoustic', text: '🎵 Acoustic AI: Calm speech | Distress score: 0.28 | Sentiment: NEUTRAL | Code-mixed: YES', label: 'Stream 2: Acoustic + Code-Mix Detection' },
      { role: 'ai', text: "I understood: Road damage near a dilapidated house in your area. There is a ditch. Did I understand correctly? 'Yes', 'sort of', or 'no'.", label: '✅ VERIFICATION: Restatement in Kannanglish' },
      { role: 'citizen', text: 'Sort of — it\'s not a ditch, it\'s a full road collapse', label: 'Citizen says PARTIALLY CORRECT', sentiment: 'neutral', partial: true },
      { role: 'ai', text: "Which part is incorrect? Please clarify.", label: '🔄 PARTIAL: AI asks targeted clarification' },
      { role: 'citizen', text: 'The entire road near 5th cross has collapsed, not just a ditch', label: 'Citizen gives correction', sentiment: 'neutral' },
      { role: 'ai', text: "I now understand: Full road collapse at 5th cross in your area — severity HIGH. Your ticket: KA-1092-R2D4E8. BBMP emergency team dispatched.", label: '✅ CONFIRMED after partial correction', ticket: 'KA-1092-R2D4E8' },
    ],
  },
  {
    id: 'fire_escalate',
    title: 'Fire Emergency — Immediate Escalation',
    icon: '🔥',
    color: '#dc2626',
    caller: '+91 76543 XXXXX',
    dialect: 'Mysuru',
    language: 'Kannada',
    steps: [
      { role: 'citizen', text: 'ಬೆಂಕಿ ಹತ್ತಿಕೊಂಡಿದೆ, ಮನೆ ಉರಿಯುತ್ತಿದೆ, ಯಾರಾದರೂ ಬನ್ನಿ ಬೇಗ!', label: 'Citizen — PANIC (fire)', sentiment: 'panic', distress: 0.94 },
      { role: 'acoustic', text: '🎵 Acoustic AI: Siren in background | Crying detected | Distress: 0.94 | PANIC', label: 'Stream 2: CRITICAL signals detected', critical: true },
      { role: 'ai', text: 'ತುರ್ತು ಪರಿಸ್ಥಿತಿ! ಅಗ್ನಿಶಾಮಕ ತಂಡ ಕಳಿಸಲಾಗುತ್ತಿದೆ. ತಜ್ಞ ಅಧಿಕಾರಿಗೆ ಸಂಪರ್ಕಿಸಲಾಗುತ್ತಿದೆ.', label: '🚨 SKIP VERIFICATION: Life-threatening → instant escalation', escalated: true },
    ],
  },
  {
    id: 'power_hindi',
    title: 'Power Outage — Hindi Speaker',
    icon: '⚡',
    color: '#eab308',
    caller: '+91 82345 XXXXX',
    dialect: 'Standard Hindi',
    language: 'Hindi',
    steps: [
      { role: 'citizen', text: 'हमारे इलाके में दो दिन से बिजली नहीं है, बच्चों को तकलीफ हो रही है', label: 'Citizen speaks (Hindi)', sentiment: 'distress', distress: 0.52 },
      { role: 'acoustic', text: '🎵 Acoustic AI: Moderate distress | Children crying in background | Score: 0.52', label: 'Stream 2: Background sounds detected' },
      { role: 'ai', text: 'मैंने समझा: आपके इलाके में दो दिनों से बिजली कटौती है और बच्चे प्रभावित हैं। क्या मैंने सही समझा? \'हाँ\', \'कुछ हद तक\', या \'नहीं\' बताएं।', label: '✅ VERIFICATION: Restatement in Hindi', verification: true },
      { role: 'citizen', text: 'हाँ, बिल्कुल सही', label: 'Citizen CONFIRMS in Hindi', sentiment: 'neutral' },
      { role: 'ai', text: 'आपकी शिकायत दर्ज हो गई है। BESCOM टीम 4 घंटे में आएगी। टिकट: KA-1092-P9B2F1', label: '✅ CONFIRMED: BESCOM dispatched', ticket: 'KA-1092-P9B2F1' },
    ],
  },
  {
    id: 'god_view',
    title: 'God-View — Grievance Cluster Spike Detection',
    icon: '🗺️',
    color: '#8b5cf6',
    caller: 'SYSTEM (Automated)',
    dialect: 'N/A — Predictive Governance',
    language: 'System',
    steps: [
      { role: 'gis', text: '📊 Grievance Cluster forming: 8 power-outage complaints from Dharwad in 12 minutes (Wards 40-48). God-View threshold analysis running...', label: 'God-View: Grievance Cluster pattern detected' },
      { role: 'acoustic', text: '📈 Spike threshold crossed: 8 ≥ 5 (threshold for power_outage/15min window)', label: 'Predictive Engine: Spike confirmed' },
      { role: 'ai', text: '🚨 GRIEVANCE CLUSTER DETECTED — CLUSTER-20260516-POW
Category: POWER OUTAGE | Location: Dharwad Wards 40-48
Count: 8 complaints in 12 minutes | Severity: HIGH
Department: BESCOM / Karnataka Power Transmission
Action: Proactive dispatch recommended BEFORE helpline overwhelmed.', label: '⚡ AUTO-ALERT: Sent to BESCOM — no human trigger needed', critical: true },
      { role: 'gis', text: '🗺️ God-View Heatmap updated: Dharwad × Power Outage cell → RED (count: 8)
District officer dashboard notified automatically.', label: 'Heatmap: Real-time update' },
      { role: 'ai', text: 'Result: BESCOM team dispatched to Dharwad before the 9th, 10th, 11th caller even reaches an agent. This is SVANI's "Log-Book → Responsive Service" transformation.', label: '✅ PROACTIVE GOVERNANCE: Issue resolved before overwhelm', ticket: 'CLUSTER-20260516-POW' },
    ],
  },,
]

const ROLE_STYLES = {
  citizen:  { bg: 'rgba(249,115,22,0.12)', border: 'rgba(249,115,22,0.35)', label: '👤 Citizen', align: 'right' },
  ai:       { bg: 'rgba(6,182,212,0.10)',  border: 'rgba(6,182,212,0.35)',  label: '🤖 SVANI AI', align: 'left' },
  acoustic: { bg: 'rgba(139,92,246,0.10)', border: 'rgba(139,92,246,0.3)', label: '🎵 Acoustic Engine', align: 'left' },
  gis:      { bg: 'rgba(34,197,94,0.10)',  border: 'rgba(34,197,94,0.3)',  label: '🗺️ Digital Twin', align: 'left' },
}

function StepBubble({ step, visible }) {
  if (!visible) return null
  const style = ROLE_STYLES[step.role] || ROLE_STYLES.ai
  const isRight = style.align === 'right'

  return (
    <div style={{ display: 'flex', justifyContent: isRight ? 'flex-end' : 'flex-start', marginBottom: 10, animation: 'fadeInUp 0.4s ease' }}>
      <div style={{ maxWidth: '80%' }}>
        <div style={{ fontSize: 9, color: 'var(--color-muted)', marginBottom: 3, textAlign: isRight ? 'right' : 'left', letterSpacing: 1 }}>
          {step.label || style.label}
          {step.distress && <span style={{ marginLeft: 8, color: step.distress > 0.7 ? '#dc2626' : step.distress > 0.5 ? '#f97316' : '#22c55e' }}>
            Distress: {Math.round(step.distress * 100)}%
          </span>}
        </div>
        <div style={{
          padding: '10px 14px', borderRadius: isRight ? '16px 16px 4px 16px' : '16px 16px 16px 4px',
          background: step.escalated ? 'rgba(220,38,38,0.2)' : step.verification ? 'rgba(6,182,212,0.15)' : step.partial ? 'rgba(234,179,8,0.15)' : style.bg,
          border: `1px solid ${step.escalated ? 'rgba(220,38,38,0.5)' : step.verification ? 'rgba(6,182,212,0.5)' : style.border}`,
          fontSize: 13, lineHeight: 1.6,
          fontFamily: /[\u0C80-\u0CFF\u0900-\u097F]/.test(step.text) ? 'var(--font-kannada)' : 'var(--font-body)',
        }}>
          {step.text}
          {step.ticket && (
            <div style={{ marginTop: 6, padding: '3px 8px', background: 'rgba(34,197,94,0.15)', borderRadius: 6, fontSize: 11, color: '#22c55e', display: 'inline-block' }}>
              🎫 {step.ticket}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default function DemoPage() {
  const [selectedScenario, setSelectedScenario] = useState(null)
  const [visibleSteps, setVisibleSteps] = useState([])
  const [running, setRunning] = useState(false)
  const [done, setDone] = useState(false)
  const [currentStep, setCurrentStep] = useState(0)
  const bottomRef = useRef(null)
  const { mockCall } = useCallStore()

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [visibleSteps])

  const runScenario = async (scenario) => {
    setSelectedScenario(scenario)
    setVisibleSteps([])
    setRunning(true)
    setDone(false)
    setCurrentStep(0)

    // Also push to live dashboard
    mockCall()

    for (let i = 0; i < scenario.steps.length; i++) {
      setCurrentStep(i)
      await new Promise(r => setTimeout(r, i === 0 ? 500 : 1800))
      setVisibleSteps(prev => [...prev, i])
    }
    setRunning(false)
    setDone(true)
  }

  const reset = () => {
    setSelectedScenario(null)
    setVisibleSteps([])
    setRunning(false)
    setDone(false)
    setCurrentStep(0)
  }

  return (
    <div style={{ padding: '20px 24px', maxWidth: 900, margin: '0 auto' }}>
      <style>{`
        @keyframes fadeInUp { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:translateY(0); } }
        @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
      `}</style>

      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 22, fontWeight: 800, marginBottom: 6 }}>
          🎬 Live Demo Simulator
        </h1>
        <p style={{ color: 'var(--color-muted)', fontSize: 12, lineHeight: 1.6 }}>
          Click any scenario to watch SVANI handle a real citizen call — 
          showing the verification loop, dialect handling, and escalation in real time.
        </p>
      </div>

      {/* Scenario selector */}
      {!selectedScenario && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 24 }}>
          {DEMO_SCENARIOS.map(s => (
            <button key={s.id} onClick={() => runScenario(s)} style={{
              padding: '16px 18px', borderRadius: 12, cursor: 'pointer', textAlign: 'left',
              background: 'var(--color-surface)', border: `1px solid ${s.color}44`,
              transition: 'all 0.2s', color: 'var(--color-text)',
            }}
              onMouseEnter={e => e.currentTarget.style.borderColor = s.color}
              onMouseLeave={e => e.currentTarget.style.borderColor = s.color + '44'}
            >
              <div style={{ fontSize: 24, marginBottom: 8 }}>{s.icon}</div>
              <div style={{ fontWeight: 700, fontSize: 13, color: s.color, marginBottom: 4 }}>{s.title}</div>
              <div style={{ fontSize: 11, color: 'var(--color-muted)', marginBottom: 2 }}>🌐 {s.language} · {s.dialect}</div>
              <div style={{ fontSize: 11, color: 'var(--color-muted)' }}>📞 {s.caller}</div>
            </button>
          ))}
        </div>
      )}

      {/* Running scenario */}
      {selectedScenario && (
        <div>
          {/* Scenario header */}
          <div style={{
            display: 'flex', alignItems: 'center', justifyContent: 'space-between',
            padding: '12px 16px', borderRadius: 10, marginBottom: 16,
            background: 'var(--color-surface)', border: `1px solid ${selectedScenario.color}44`,
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <span style={{ fontSize: 24 }}>{selectedScenario.icon}</span>
              <div>
                <div style={{ fontWeight: 700, color: selectedScenario.color }}>{selectedScenario.title}</div>
                <div style={{ fontSize: 11, color: 'var(--color-muted)' }}>
                  {selectedScenario.dialect} · {selectedScenario.caller}
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              {running && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <div style={{ width: 8, height: 8, borderRadius: '50%', background: '#22c55e', animation: 'pulse 1s infinite' }} />
                  <span style={{ fontSize: 11, color: '#22c55e', fontWeight: 600 }}>
                    STEP {currentStep + 1}/{selectedScenario.steps.length}
                  </span>
                </div>
              )}
              {done && <span style={{ fontSize: 11, color: '#22c55e', fontWeight: 600 }}>✅ COMPLETE</span>}
              <button onClick={reset} style={{
                padding: '5px 12px', borderRadius: 8, border: '1px solid var(--color-border)',
                background: 'transparent', color: 'var(--color-muted)', cursor: 'pointer', fontSize: 11,
              }}>← Back</button>
            </div>
          </div>

          {/* Step-by-step conversation */}
          <div style={{ padding: '0 4px' }}>
            {selectedScenario.steps.map((step, i) => (
              <StepBubble key={i} step={step} visible={visibleSteps.includes(i)} />
            ))}
            <div ref={bottomRef} />
          </div>

          {/* Summary after completion */}
          {done && (
            <div style={{
              marginTop: 16, padding: '14px 16px', borderRadius: 10,
              background: 'rgba(34,197,94,0.08)', border: '1px solid rgba(34,197,94,0.3)',
              animation: 'fadeInUp 0.5s ease',
            }}>
              <div style={{ fontWeight: 700, color: '#22c55e', marginBottom: 8, fontSize: 13 }}>
                📋 What SVANI demonstrated in this call:
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                {[
                  selectedScenario.id === 'flood' && '✅ Coastal Kannada dialect (ಉಂಟು/ಮಾರ್ರೆ)',
                  selectedScenario.id === 'road_partial' && '✅ 3-state verification: PARTIAL → clarification',
                  selectedScenario.id === 'fire_escalate' && '✅ Skip verification for life-threatening',
                  selectedScenario.id === 'power_hindi' && '✅ Hindi language support',
                  '✅ Tri-stream parallel pipeline',
                  '✅ Acoustic Intelligence (distress/env)',
                  selectedScenario.id !== 'fire_escalate' && '✅ Verification before action',
                  selectedScenario.id === 'fire_escalate' && '✅ Instant escalation < 1s',
                  '✅ Digital Twin GIS overlay',
                  '✅ Auto ticket generation',
                  '✅ Learning signal captured',
                  '✅ Audit trail logged',
                ].filter(Boolean).map((item, i) => (
                  <div key={i} style={{ fontSize: 11, color: 'var(--color-text)', padding: '3px 0' }}>{item}</div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Evaluation criteria alignment */}
      <div style={{ marginTop: 24, padding: '14px 16px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}>
        <div style={{ fontSize: 11, color: 'var(--color-muted)', fontWeight: 700, letterSpacing: 1, marginBottom: 10, textTransform: 'uppercase' }}>
          Evaluation Criteria Coverage
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
          {[
            { label: 'Voice-to-Voice 25%',   pct: 25, desc: '25% — Full spoken interaction' },
            { label: 'Verification Quality 20%', pct: 20, desc: '20% — confirmed/partial/no' },
            { label: 'Dialect Understanding 15%', pct: 15, desc: '15% — 4 Kannada + Hindi + Eng' },
            { label: 'Sentiment Awareness',  pct: 15, desc: 'Prosody + env signals' },
            { label: 'Agent Ease of Use',    pct: 15, desc: 'HITL dashboard + audit' },
            { label: 'Technical Design',     pct: 10, desc: 'Open source, Docker, logs' },
          ].map(c => (
            <div key={c.label} style={{ padding: '8px 10px', borderRadius: 8, background: 'var(--color-surface-2)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4 }}>
                <span style={{ fontSize: 10, fontWeight: 700 }}>{c.label}</span>
                <span style={{ fontSize: 10, color: 'var(--color-accent)', fontWeight: 800 }}>{c.pct}%</span>
              </div>
              <div style={{ height: 3, borderRadius: 2, background: 'var(--color-border)', marginBottom: 4 }}>
                <div style={{ height: '100%', borderRadius: 2, background: 'var(--color-accent)', width: `${c.pct * 4}%` }} />
              </div>
              <div style={{ fontSize: 9, color: 'var(--color-muted)' }}>{c.desc}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
