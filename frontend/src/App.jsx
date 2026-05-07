import React, { useState, useEffect, useRef, useCallback } from 'react'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000'

// ── Styles ────────────────────────────────────────────────────────────────
const css = `
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+Kannada:wght@400;600;700;800&family=DM+Sans:wght@300;400;500;600&display=swap');
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --bg: #0d1117;
    --surface: #161b22;
    --border: #21262d;
    --accent: #f97316;
    --accent2: #06b6d4;
    --success: #3fb950;
    --danger: #f85149;
    --warning: #d29922;
    --text: #e6edf3;
    --muted: #7d8590;
    --kn: 'Noto Sans Kannada', sans-serif;
    --body: 'DM Sans', sans-serif;
    --mono: 'SFMono-Regular', Consolas, monospace;
  }
  body { background: var(--bg); color: var(--text); font-family: var(--body); min-height: 100vh; }

  @keyframes pulse-ring {
    0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(249,115,22,0.5); }
    70% { transform: scale(1); box-shadow: 0 0 0 20px rgba(249,115,22,0); }
    100% { transform: scale(0.95); }
  }
  @keyframes listening-ring {
    0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(6,182,212,0.6); }
    70% { transform: scale(1); box-shadow: 0 0 0 24px rgba(6,182,212,0); }
    100% { transform: scale(0.95); }
  }
  @keyframes fadeUp { from { opacity:0; transform:translateY(10px); } to { opacity:1; transform:translateY(0); } }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes wave {
    0%,100% { transform: scaleY(0.4); }
    50% { transform: scaleY(1); }
  }
  .fadeUp { animation: fadeUp 0.4s ease forwards; }
`

// ── State types ────────────────────────────────────────────────────────────
const STATES = {
  IDLE: 'idle',
  CONNECTING: 'connecting',
  ACTIVE: 'active',
  LISTENING: 'listening',
  PROCESSING: 'processing',
  ESCALATED: 'escalated',
  ENDED: 'ended',
}

const GREETINGS = {
  header: 'ಕರ್ನಾಟಕ ಸರ್ಕಾರ',
  subheader: '1092 ಸಹಾಯವಾಣಿ',
  tagline: 'Swarajya-Vani — ಎಲ್ಲ ಭಾಷೆಗಳಲ್ಲಿ ಸೇವೆ',
  start: 'ಕರೆ ಪ್ರಾರಂಭಿಸಿ',
  startSub: 'Tap to start · ಕನ್ನಡ · हिंदी · English · Mixed',
}

// Waveform visualizer component
function Waveform({ active, color = '#f97316' }) {
  const bars = [0.3, 0.6, 1.0, 0.8, 0.5, 0.9, 0.4, 0.7, 0.6, 0.3]
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 3, height: 32 }}>
      {bars.map((h, i) => (
        <div key={i} style={{
          width: 4, borderRadius: 2, background: color,
          height: active ? `${h * 30}px` : '4px',
          animation: active ? `wave ${0.6 + i * 0.1}s ease-in-out ${i * 0.07}s infinite` : 'none',
          transition: 'height 0.3s ease',
          opacity: active ? 0.8 + h * 0.2 : 0.3,
        }} />
      ))}
    </div>
  )
}

// Chat bubble component
function ChatBubble({ msg }) {
  const isUser = msg.role === 'user'
  return (
    <div className="fadeUp" style={{
      display: 'flex', justifyContent: isUser ? 'flex-end' : 'flex-start',
      marginBottom: 12,
    }}>
      {!isUser && (
        <div style={{
          width: 28, height: 28, borderRadius: '50%', flexShrink: 0,
          background: 'linear-gradient(135deg, #f97316, #dc2626)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          marginRight: 8, fontSize: 12, marginTop: 2,
        }}>🎙</div>
      )}
      <div style={{
        maxWidth: '78%', padding: '10px 14px', borderRadius: isUser ? '16px 16px 4px 16px' : '16px 16px 16px 4px',
        background: isUser ? 'var(--accent)' : 'var(--surface)',
        border: isUser ? 'none' : '1px solid var(--border)',
        fontSize: 13, lineHeight: 1.6,
        fontFamily: /[\u0C80-\u0CFF]/.test(msg.text) ? 'var(--kn)' : 'var(--body)',
        color: isUser ? 'white' : 'var(--text)',
      }}>
        {msg.text}
        {msg.latency && (
          <div style={{ fontSize: 9, opacity: 0.6, marginTop: 4, textAlign: 'right' }}>
            {msg.latency}ms
          </div>
        )}
      </div>
    </div>
  )
}

export default function App() {
  const [callState, setCallState] = useState(STATES.IDLE)
  const [callId, setCallId] = useState(null)
  const [messages, setMessages] = useState([])
  const [currentTranscript, setCurrentTranscript] = useState('')
  const [escalated, setEscalated] = useState(false)
  const [verificationUrl, setVerificationUrl] = useState(null)
  const [statusText, setStatusText] = useState('')
  const [lang, setLang] = useState('kn')

  const wsRef = useRef(null)
  const mediaRecorderRef = useRef(null)
  const streamRef = useRef(null)
  const recognitionRef = useRef(null)
  const chatBottomRef = useRef(null)

  // Scroll chat to bottom
  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const addMessage = useCallback((role, text, latency) => {
    setMessages(prev => [...prev, { role, text, latency, id: Date.now() }])
  }, [])

  // ── Browser Speech Recognition (fallback ASR) ──────────────────────────
  const startBrowserASR = useCallback(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
    if (!SpeechRecognition) {
      setStatusText('Browser speech not supported. Use Chrome/Edge.')
      return
    }
    const recognition = new SpeechRecognition()
    recognition.continuous = true
    recognition.interimResults = true
    recognition.lang = lang === 'kn' ? 'kn-IN' : lang === 'hi' ? 'hi-IN' : 'en-IN'
    recognitionRef.current = recognition

    recognition.onresult = (evt) => {
      const transcript = Array.from(evt.results)
        .map(r => r[0].transcript).join('')
      setCurrentTranscript(transcript)

      // Send final results to WebSocket
      if (evt.results[evt.results.length - 1].isFinal) {
        const finalText = evt.results[evt.results.length - 1][0].transcript
        addMessage('user', finalText)
        setCurrentTranscript('')

        // Encode as text message (server handles mock response)
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(JSON.stringify({
            type: 'text_input',
            text: finalText,
            language: lang,
          }))
          setCallState(STATES.PROCESSING)
        }
      }
    }
    recognition.onerror = (e) => setStatusText(`ASR error: ${e.error}`)
    recognition.start()
    setCallState(STATES.LISTENING)
    setStatusText('ಕೇಳುತ್ತಿದ್ದೇನೆ... | Listening...')
  }, [lang, addMessage])

  // ── Connect WebSocket ──────────────────────────────────────────────────
  const startCall = useCallback(async () => {
    setCallState(STATES.CONNECTING)
    setStatusText('ಸಂಪರ್ಕ ಮಾಡುತ್ತಿದ್ದೇನೆ...')
    setMessages([])

    const phone = `demo_${Date.now()}`
    const ws = new WebSocket(`${WS_URL}/ws/call/${phone}`)
    wsRef.current = ws

    ws.onopen = () => {
      setCallState(STATES.ACTIVE)
      setCallId(phone)
      setStatusText('ಸಂಪರ್ಕ ಆಯಿತು')
    }

    ws.onmessage = (evt) => {
      const data = JSON.parse(evt.data)

      if (data.type === 'greeting') {
        addMessage('ai', data.text)
        setCallState(STATES.LISTENING)
        speakText(data.text, data.language)
        // Start browser ASR
        setTimeout(startBrowserASR, 500)
      }

      else if (data.type === 'ai_response') {
        addMessage('ai', data.text, data.latency_ms)
        setCallState(STATES.LISTENING)
        speakText(data.text, data.language)
      }

      else if (data.type === 'transcript') {
        setCurrentTranscript(data.text)
      }

      else if (data.type === 'escalation') {
        setEscalated(true)
        setCallState(STATES.ESCALATED)
        addMessage('ai', data.message)
        speakText(data.message, 'kn')
      }

      else if (data.type === 'video_verification_request') {
        setVerificationUrl(data.url)
        addMessage('ai', `${data.message} ${data.url}`)
      }

      else if (data.type === 'call_ended') {
        addMessage('ai', data.farewell_text || 'ಧನ್ಯವಾದಗಳು!')
        setCallState(STATES.ENDED)
        cleanup()
      }

      else if (data.type === 'error') {
        addMessage('ai', data.message)
        setCallState(STATES.LISTENING)
      }
    }

    ws.onerror = () => {
      // Backend not running — demo mode
      setCallState(STATES.ACTIVE)
      addMessage('ai', 'ನಮಸ್ಕಾರ! ನೀವು ಕರ್ನಾಟಕ ಸರ್ಕಾರದ 1092 ಸಹಾಯವಾಣಿಗೆ ಕರೆ ಮಾಡಿದ್ದೀರಿ. ನಾನು SVANI, ನಿಮ್ಮ AI ಸಹಾಯಕ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಮಸ್ಯೆ ತಿಳಿಸಿ.')
      speakText('ನಮಸ್ಕಾರ! ನೀವು ಕರ್ನಾಟಕ ಸರ್ಕಾರದ 1092 ಸಹಾಯವಾಣಿಗೆ ಕರೆ ಮಾಡಿದ್ದೀರಿ.', 'kn')
      setTimeout(() => {
        startBrowserASR()
        setCallState(STATES.LISTENING)
      }, 2000)
    }

    ws.onclose = () => {
      if (callState !== STATES.ENDED) {
        setStatusText('ಸಂಪರ್ಕ ತಡೆದಿದೆ')
      }
    }
  }, [startBrowserASR, addMessage])

  // ── Browser TTS ────────────────────────────────────────────────────────
  const speakText = (text, language = 'kn') => {
    if (!window.speechSynthesis) return
    window.speechSynthesis.cancel()
    const utt = new SpeechSynthesisUtterance(text)
    const langMap = { kn: 'kn-IN', hi: 'hi-IN', en: 'en-US', mixed: 'kn-IN' }
    utt.lang = langMap[language] || 'kn-IN'
    utt.rate = 0.9
    utt.pitch = 1.0
    window.speechSynthesis.speak(utt)
  }

  const cleanup = () => {
    recognitionRef.current?.stop()
    wsRef.current?.close()
    window.speechSynthesis?.cancel()
  }

  const endCall = () => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: 'end_call' }))
    } else {
      addMessage('ai', 'ನಿಮ್ಮ ದೂರು ದಾಖಲಿಸಲಾಗಿದೆ. ಧನ್ಯವಾದಗಳು!')
      setCallState(STATES.ENDED)
      cleanup()
    }
  }

  const resetCall = () => {
    cleanup()
    setCallState(STATES.IDLE)
    setMessages([])
    setCurrentTranscript('')
    setEscalated(false)
    setVerificationUrl(null)
  }

  const isInCall = [STATES.ACTIVE, STATES.LISTENING, STATES.PROCESSING, STATES.ESCALATED].includes(callState)

  // ── Render ─────────────────────────────────────────────────────────────
  return (
    <>
      <style>{css}</style>
      <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: 20 }}>

        {/* Header */}
        <div style={{ textAlign: 'center', marginBottom: 32 }}>
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: 6,
            padding: '4px 14px', borderRadius: 20,
            background: 'rgba(249,115,22,0.1)', border: '1px solid rgba(249,115,22,0.3)',
            marginBottom: 16,
          }}>
            <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--success)', animation: 'wave 1.2s ease-in-out infinite' }} />
            <span style={{ fontSize: 10, color: 'var(--accent)', fontWeight: 700, letterSpacing: 2 }}>
              SVANI AI LIVE
            </span>
          </div>
          <div style={{ fontFamily: 'var(--kn)', fontSize: 13, color: 'var(--muted)', marginBottom: 4 }}>
            {GREETINGS.header}
          </div>
          <h1 style={{ fontFamily: 'var(--kn)', fontSize: 28, fontWeight: 800, color: 'var(--text)', letterSpacing: -0.5 }}>
            {GREETINGS.subheader}
          </h1>
          <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 6, letterSpacing: 0.5 }}>
            {GREETINGS.tagline}
          </div>
        </div>

        {/* Main card */}
        <div style={{
          width: '100%', maxWidth: 420,
          background: 'var(--surface)', borderRadius: 20,
          border: `1px solid ${escalated ? 'var(--warning)' : 'var(--border)'}`,
          overflow: 'hidden',
          boxShadow: '0 20px 60px rgba(0,0,0,0.5)',
        }}>

          {/* Chat area */}
          {messages.length > 0 && (
            <div style={{ padding: '16px 16px 8px', maxHeight: 340, overflowY: 'auto' }}>
              {messages.map(msg => <ChatBubble key={msg.id} msg={msg} />)}
              {currentTranscript && (
                <div style={{ textAlign: 'right', marginBottom: 8 }}>
                  <div style={{
                    display: 'inline-block', padding: '8px 12px',
                    background: 'rgba(249,115,22,0.15)', borderRadius: '12px 12px 4px 12px',
                    border: '1px dashed rgba(249,115,22,0.4)',
                    fontSize: 12, color: 'var(--accent)', fontStyle: 'italic',
                    fontFamily: /[\u0C80-\u0CFF]/.test(currentTranscript) ? 'var(--kn)' : 'var(--body)',
                  }}>
                    {currentTranscript}...
                  </div>
                </div>
              )}
              <div ref={chatBottomRef} />
            </div>
          )}

          {/* Main control area */}
          <div style={{ padding: '24px 20px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 16 }}>

            {/* Escalation banner */}
            {escalated && (
              <div style={{
                width: '100%', padding: '10px 14px', borderRadius: 10,
                background: 'rgba(217,145,34,0.12)', border: '1px solid rgba(217,145,34,0.4)',
                display: 'flex', alignItems: 'center', gap: 8,
              }}>
                <span style={{ fontSize: 16 }}>🔔</span>
                <span style={{ fontSize: 11, color: 'var(--warning)', fontFamily: 'var(--kn)', lineHeight: 1.4 }}>
                  ತಜ್ಞ ಅಧಿಕಾರಿಗೆ ವರ್ಗಾಯಿಸಲಾಗುತ್ತಿದೆ...
                </span>
              </div>
            )}

            {/* Video verification */}
            {verificationUrl && (
              <div style={{ width: '100%', padding: '10px 14px', borderRadius: 10, background: 'rgba(6,182,212,0.08)', border: '1px solid rgba(6,182,212,0.3)' }}>
                <div style={{ fontSize: 11, color: 'var(--accent2)', marginBottom: 6, fontFamily: 'var(--kn)' }}>
                  📹 ವೀಡಿಯೋ ಪರಿಶೀಲನೆ ಅಗತ್ಯ
                </div>
                <a href={verificationUrl} target="_blank" rel="noopener" style={{ fontSize: 10, color: 'var(--accent2)', wordBreak: 'break-all' }}>
                  {verificationUrl}
                </a>
              </div>
            )}

            {/* Big call button */}
            {callState === STATES.IDLE && (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 12 }}>
                <button onClick={startCall} style={{
                  width: 100, height: 100, borderRadius: '50%', border: 'none', cursor: 'pointer',
                  background: 'linear-gradient(135deg, #f97316, #dc2626)',
                  animation: 'pulse-ring 2s ease-in-out infinite',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: 36, transition: 'transform 0.2s',
                }}
                  onMouseDown={e => e.currentTarget.style.transform = 'scale(0.95)'}
                  onMouseUp={e => e.currentTarget.style.transform = 'scale(1)'}
                >
                  📞
                </button>
                <div style={{ textAlign: 'center' }}>
                  <div style={{ fontFamily: 'var(--kn)', fontSize: 16, fontWeight: 700 }}>
                    {GREETINGS.start}
                  </div>
                  <div style={{ fontSize: 10, color: 'var(--muted)', marginTop: 4 }}>
                    {GREETINGS.startSub}
                  </div>
                </div>
              </div>
            )}

            {callState === STATES.CONNECTING && (
              <div style={{ textAlign: 'center', padding: '20px 0' }}>
                <div style={{ width: 40, height: 40, border: '3px solid var(--border)', borderTop: '3px solid var(--accent)', borderRadius: '50%', animation: 'spin 0.8s linear infinite', margin: '0 auto 12px' }} />
                <div style={{ fontFamily: 'var(--kn)', color: 'var(--muted)', fontSize: 13 }}>ಸಂಪರ್ಕ ಮಾಡುತ್ತಿದ್ದೇನೆ...</div>
              </div>
            )}

            {isInCall && (
              <div style={{ width: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 14 }}>
                {/* Waveform + status */}
                <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
                  <Waveform
                    active={callState === STATES.LISTENING}
                    color={callState === STATES.PROCESSING ? 'var(--warning)' : 'var(--accent2)'}
                  />
                  <div style={{
                    fontFamily: 'var(--kn)', fontSize: 12, color: 'var(--muted)',
                  }}>
                    {callState === STATES.LISTENING ? 'ಕೇಳುತ್ತಿದ್ದೇನೆ...' : 'ಪ್ರಕ್ರಿಯೆಗೊಳಿಸಲಾಗುತ್ತಿದೆ...'}
                  </div>
                </div>

                {/* Language selector */}
                <div style={{ display: 'flex', gap: 6 }}>
                  {['kn', 'hi', 'en', 'mixed'].map(l => (
                    <button key={l} onClick={() => setLang(l)} style={{
                      padding: '4px 10px', borderRadius: 12, fontSize: 10, cursor: 'pointer',
                      border: `1px solid ${lang === l ? 'var(--accent)' : 'var(--border)'}`,
                      background: lang === l ? 'rgba(249,115,22,0.15)' : 'transparent',
                      color: lang === l ? 'var(--accent)' : 'var(--muted)',
                      fontWeight: lang === l ? 700 : 400,
                    }}>
                      {l === 'kn' ? 'ಕನ್ನಡ' : l === 'hi' ? 'हिंदी' : l === 'en' ? 'Eng' : 'Mixed'}
                    </button>
                  ))}
                </div>

                {/* End call */}
                <button onClick={endCall} style={{
                  padding: '10px 28px', borderRadius: 30, border: 'none', cursor: 'pointer',
                  background: 'rgba(248,81,73,0.15)', border: '1px solid rgba(248,81,73,0.4)',
                  color: 'var(--danger)', fontSize: 12, fontWeight: 600, display: 'flex', alignItems: 'center', gap: 6,
                }}>
                  📴 ಕರೆ ಕೊನೆಗೊಳಿಸಿ
                </button>
              </div>
            )}

            {callState === STATES.ENDED && (
              <div style={{ textAlign: 'center', padding: '16px 0' }}>
                <div style={{ fontSize: 32, marginBottom: 10 }}>✅</div>
                <div style={{ fontFamily: 'var(--kn)', fontSize: 14, fontWeight: 700, marginBottom: 4 }}>
                  ದೂರು ದಾಖಲಾಗಿದೆ
                </div>
                <div style={{ fontSize: 11, color: 'var(--muted)', marginBottom: 16 }}>
                  Your grievance has been registered.
                </div>
                <button onClick={resetCall} style={{
                  padding: '8px 20px', borderRadius: 20, cursor: 'pointer',
                  background: 'var(--accent)', border: 'none', color: 'white', fontSize: 12, fontWeight: 600,
                }}>
                  New Call
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div style={{ marginTop: 20, textAlign: 'center', fontSize: 10, color: 'var(--muted)', lineHeight: 1.8 }}>
          Powered by <strong style={{ color: 'var(--accent)' }}>SVANI</strong> —
          Whisper ASR · Ollama LLM · Acoustic AI · Digital Twin<br />
          AI for Bharat 2026 · PAN IIT × Karnataka Government
        </div>
      </div>
    </>
  )
}
