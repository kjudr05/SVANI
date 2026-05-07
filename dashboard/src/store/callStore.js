import { create } from 'zustand'

const WS_URL = import.meta.env.VITE_WS_URL || 'ws://localhost:8000/ws/dashboard'

export const useCallStore = create((set, get) => ({
  ws: null,
  connected: false,
  activeCalls: {},      // { call_id: callData }
  selectedCallId: null,
  alerts: [],

  connect() {
    if (get().ws) return
    const ws = new WebSocket(WS_URL)

    ws.onopen = () => {
      set({ connected: true })
      console.log('SVANI Dashboard WebSocket connected')
    }

    ws.onmessage = (evt) => {
      const data = JSON.parse(evt.data)
      const { activeCalls } = get()

      if (data.type === 'new_call') {
        set({
          activeCalls: {
            ...activeCalls,
            [data.call_id]: {
              call_id: data.call_id,
              caller_phone: data.caller_phone,
              status: 'active',
              sentiment: 'neutral',
              distress_score: 0,
              ai_confidence: 1,
              transcript_lines: [],
              gis_context: null,
              extracted_entities: null,
              grievance_category: null,
              action_plan: null,
              explainability: null,
              should_takeover: false,
              verification_state: "not_started",
              verification_attempts: 0,
              started_at: new Date().toISOString(),
            }
          }
        })
        // Auto-select first call
        if (!get().selectedCallId) set({ selectedCallId: data.call_id })
      }

      else if (data.type === 'dashboard_update') {
        const existing = activeCalls[data.call_id] || {}
        const newTranscript = data.current_transcript
          ? [...(existing.transcript_lines || []), {
              text: data.current_transcript,
              time: new Date().toLocaleTimeString(),
              sentiment: data.sentiment,
            }]
          : existing.transcript_lines || []

        set({
          activeCalls: {
            ...get().activeCalls,
            [data.call_id]: {
              ...existing,
              ...data,
              verification_state: data.verification_state || existing.verification_state || "not_started",
              verification_attempts: data.verification_attempts || existing.verification_attempts || 0,
              transcript_lines: newTranscript.slice(-20), // Keep last 20
            }
          }
        })

        // Add alert if takeover needed
        if (data.should_takeover) {
          get().addAlert({
            type: 'takeover',
            call_id: data.call_id,
            message: `⚠️ Human takeover needed: ${data.takeover_reason || 'High distress'}`,
            severity: 'critical',
          })
        }
      }

      else if (data.type === 'call_ended' || data.type === 'call_dropped') {
        const updated = { ...get().activeCalls }
        if (updated[data.call_id]) {
          updated[data.call_id].status = data.type === 'call_ended' ? 'resolved' : 'dropped'
        }
        set({ activeCalls: updated })
        // Deselect if this was selected
        if (get().selectedCallId === data.call_id) {
          const remaining = Object.keys(updated).filter(id => 
            id !== data.call_id && updated[id].status === 'active'
          )
          set({ selectedCallId: remaining[0] || null })
        }
      }
    }

    ws.onclose = () => {
      set({ connected: false, ws: null })
      // Reconnect after 3s
      setTimeout(() => get().connect(), 3000)
    }

    ws.onerror = () => ws.close()

    set({ ws })
  },

  selectCall(call_id) {
    set({ selectedCallId: call_id })
  },

  addAlert(alert) {
    const alerts = get().alerts
    set({ alerts: [{ ...alert, id: Date.now(), time: new Date() }, ...alerts].slice(0, 10) })
  },

  dismissAlert(id) {
    set({ alerts: get().alerts.filter(a => a.id !== id) })
  },

  // Mock a call for demo (when no WebSocket backend)
  mockCall() {
    const callId = 'mock-' + Date.now()
    const phrases = [
      { text: 'ಮಳೆ ತುಂಬಾ ಜಾಸ್ತಿ ಆಗಿದೆ, ನೀರು ಮನೆ ಒಳಗೆ ಬರ್ತಿದೆ', sentiment: 'panic' },
      { text: 'ನಮ್ಮ ಏರಿಯಾದಲ್ಲಿ ಕರೆಂಟ್ ಇಲ್ಲ ಎರಡು ದಿನ ಆಯ್ತು', sentiment: 'distress' },
      { text: 'Road is completely broken near our house', sentiment: 'anger' },
      { text: 'Please help, bidi mane collapse aagide', sentiment: 'panic' },
    ]
    const mock = phrases[Math.floor(Math.random() * phrases.length)]

    set({
      activeCalls: {
        ...get().activeCalls,
        [callId]: {
          call_id: callId,
          caller_phone: '+91 98' + Math.floor(Math.random() * 10000000).toString().padStart(8, '0'),
          status: 'active',
          sentiment: mock.sentiment,
          distress_score: mock.sentiment === 'panic' ? 0.87 : mock.sentiment === 'distress' ? 0.62 : 0.45,
          ai_confidence: 0.84,
          transcript_lines: [
            { text: mock.text, time: new Date().toLocaleTimeString(), sentiment: mock.sentiment },
          ],
          gis_context: {
            ground_truth_summary: '⚠️ 1 active incident within 3km. 🌊 FLOOD ALERT active in Bengaluru Urban.',
            active_incidents: [{ type: 'flood', description: 'Low-lying area flooding', severity: 'high' }],
          },
          extracted_entities: {
            location: 'Koramangala, Bengaluru',
            issue_description: mock.text,
            urgency_keywords: ['ಜಾಸ್ತಿ', 'help'],
          },
          grievance_category: 'FLOOD',
          action_plan: 'Dispatch water pump unit to Koramangala. Alert BBMP flood response team.',
          explainability: 'Escalated: distress score 0.87 + rain detected in background + flood alert active in zone.',
          should_takeover: mock.sentiment === 'panic',
          started_at: new Date().toISOString(),
        }
      },
      selectedCallId: callId,
    })
  },
}))
