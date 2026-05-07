import React, { useState } from 'react'
import { useCallStore } from '../store/callStore'
import SentimentMeter from '../components/SentimentMeter'
import GrievanceForm from '../components/GrievanceForm'
import {
  Phone, PhoneOff, MapPin, Mic, Wifi, WifiOff,
  AlertTriangle, Shield, Radio, Eye, ChevronRight, Plus
} from 'lucide-react'

function CallCard({ call, isSelected, onClick }) {
  const isPanic = call.sentiment === 'panic'
  const isDistress = call.sentiment === 'distress'
  const needsTakeover = call.should_takeover

  return (
    <div onClick={onClick} style={{
      padding: '12px 14px', borderRadius: 9, cursor: 'pointer',
      border: `1px solid ${needsTakeover ? 'var(--color-danger)' : isSelected ? 'var(--color-accent-2)' : 'var(--color-border)'}`,
      background: isSelected ? 'var(--color-surface-2)' : 'var(--color-surface)',
      marginBottom: 8, transition: 'all 0.2s',
      ...(needsTakeover ? { animation: 'panic-pulse 1s ease-in-out infinite' } : {}),
    }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 6 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
          {/* Status dot */}
          <div className="live-dot" style={{
            width: 7, height: 7, borderRadius: '50%', flexShrink: 0,
            background: needsTakeover ? 'var(--color-danger)'
              : isPanic ? 'var(--color-panic)'
              : 'var(--color-success)',
          }} />
          <div>
            <div style={{ fontSize: 12, fontWeight: 600, fontFamily: 'var(--font-mono)' }}>
              {call.caller_phone}
            </div>
            <div style={{ fontSize: 9, color: 'var(--color-muted)', marginTop: 1 }}>
              {call.grievance_category?.replace('_', ' ') || 'Classifying...'}
            </div>
          </div>
        </div>
        <div style={{ textAlign: 'right' }}>
          <div style={{
            fontSize: 10, fontWeight: 800, fontFamily: 'var(--font-mono)',
            color: isPanic ? 'var(--color-danger)' : isDistress ? 'var(--color-warning)' : 'var(--color-success)',
          }}>
            {Math.round((call.distress_score || 0) * 100)}%
          </div>
          <div style={{ fontSize: 8, color: 'var(--color-muted)' }}>DISTRESS</div>
        </div>
      </div>

      {/* Last transcript */}
      {call.transcript_lines?.length > 0 && (
        <div style={{
          fontSize: 11, color: 'var(--color-muted)', padding: '5px 8px',
          borderRadius: 5, background: 'rgba(255,255,255,0.03)',
          fontFamily: 'var(--font-kannada)', lineHeight: 1.4,
          maxHeight: 36, overflow: 'hidden',
        }}>
          "{call.transcript_lines[call.transcript_lines.length - 1]?.text?.slice(0, 60)}..."
        </div>
      )}

      {/* Takeover badge */}
      {needsTakeover && (
        <div style={{
          marginTop: 7, display: 'flex', alignItems: 'center', gap: 5,
          padding: '4px 8px', borderRadius: 5,
          background: 'rgba(220,38,38,0.15)', border: '1px solid rgba(220,38,38,0.3)',
        }}>
          <AlertTriangle size={10} color="var(--color-danger)" />
          <span style={{ fontSize: 9, color: 'var(--color-danger)', fontWeight: 700, letterSpacing: 1 }}>
            TAKEOVER NEEDED
          </span>
        </div>
      )}
    </div>
  )
}

function TranscriptLine({ line }) {
  const sentimentColors = {
    panic: '#dc2626', distress: '#f97316', anger: '#eab308',
    neutral: '#64748b', calm: '#06b6d4', relief: '#22c55e',
  }
  return (
    <div style={{ display: 'flex', gap: 10, marginBottom: 8, alignItems: 'flex-start' }}>
      <div style={{
        width: 6, height: 6, borderRadius: '50%', marginTop: 5, flexShrink: 0,
        background: sentimentColors[line.sentiment] || '#64748b',
      }} />
      <div style={{ flex: 1 }}>
        <div style={{
          fontSize: 12, color: 'var(--color-text)', lineHeight: 1.5,
          fontFamily: 'var(--font-kannada)',
        }}>
          {line.text}
        </div>
        <div style={{ fontSize: 9, color: 'var(--color-muted)', marginTop: 2 }}>
          {line.time}
        </div>
      </div>
    </div>
  )
}

function GISPanel({ gis }) {
  if (!gis) return null
  const hasAlerts = gis.flood_alert_zones?.length > 0 || gis.power_outage_zones?.length > 0

  return (
    <div style={{
      padding: '12px 14px', borderRadius: 9,
      border: `1px solid ${hasAlerts ? '#f97316' : 'var(--color-border)'}`,
      background: hasAlerts ? 'rgba(249,115,22,0.05)' : 'var(--color-surface)',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 10 }}>
        <MapPin size={12} color="var(--color-accent-2)" />
        <span style={{ fontSize: 9, color: 'var(--color-accent-2)', letterSpacing: 1.5, fontWeight: 700, textTransform: 'uppercase' }}>
          Digital Twin Overlay
        </span>
        {hasAlerts && (
          <span style={{ marginLeft: 'auto', fontSize: 8, color: 'var(--color-accent)', fontWeight: 700 }}>
            {(gis.active_incidents?.length || 0)} ACTIVE
          </span>
        )}
      </div>
      <div style={{ fontSize: 11, color: 'var(--color-text)', lineHeight: 1.7, whiteSpace: 'pre-line' }}>
        {gis.ground_truth_summary || 'No active incidents near caller location.'}
      </div>
    </div>
  )
}

export default function AgentDashboard() {
  const { activeCalls, selectedCallId, selectCall, connected, mockCall } = useCallStore()
  const [agentNote, setAgentNote] = useState('')

  const calls = Object.values(activeCalls)
  const activeLive = calls.filter(c => c.status === 'active')
  const selected = activeCalls[selectedCallId]

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>

      {/* ── LEFT: Calls list ─────────────────────────────────── */}
      <div style={{
        width: 280, borderRight: '1px solid var(--color-border)',
        display: 'flex', flexDirection: 'column', flexShrink: 0,
        background: 'var(--color-surface)',
      }}>
        {/* Header */}
        <div style={{
          padding: '14px 14px 10px',
          borderBottom: '1px solid var(--color-border)',
        }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <div style={{ fontWeight: 700, fontSize: 13 }}>Live Calls</div>
              <div style={{ fontSize: 10, color: 'var(--color-muted)', marginTop: 1 }}>
                {activeLive.length} active · {calls.length - activeLive.length} resolved
              </div>
            </div>
            {/* Demo: add mock call */}
            <button onClick={mockCall} title="Simulate incoming call" style={{
              background: 'var(--color-surface-2)', border: '1px solid var(--color-border)',
              borderRadius: 7, padding: '5px 8px', cursor: 'pointer', color: 'var(--color-text)',
              display: 'flex', alignItems: 'center', gap: 4, fontSize: 11,
            }}>
              <Plus size={11} /> Demo
            </button>
          </div>
        </div>

        {/* Call cards */}
        <div style={{ flex: 1, overflow: 'auto', padding: '10px 10px' }}>
          {calls.length === 0 ? (
            <div style={{ textAlign: 'center', padding: '40px 16px' }}>
              <Phone size={28} color="var(--color-border)" style={{ margin: '0 auto 10px' }} />
              <div style={{ fontSize: 12, color: 'var(--color-muted)', lineHeight: 1.6 }}>
                No active calls.<br />
                Click <strong>Demo</strong> to simulate an incoming call.
              </div>
            </div>
          ) : (
            calls.map(call => (
              <CallCard
                key={call.call_id}
                call={call}
                isSelected={call.call_id === selectedCallId}
                onClick={() => selectCall(call.call_id)}
              />
            ))
          )}
        </div>
      </div>

      {/* ── CENTER: Selected call detail ─────────────────────── */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        {!selected ? (
          <div style={{
            flex: 1, display: 'flex', flexDirection: 'column',
            alignItems: 'center', justifyContent: 'center', gap: 16,
          }}>
            <Radio size={48} color="var(--color-border)" />
            <div style={{ textAlign: 'center' }}>
              <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 6 }}>Select a Call</div>
              <div style={{ color: 'var(--color-muted)', fontSize: 13 }}>
                Choose a call from the left panel to see<br />
                real-time AI analysis and entities.
              </div>
            </div>
          </div>
        ) : (
          <>
            {/* Call header bar */}
            <div style={{
              padding: '12px 20px',
              borderBottom: '1px solid var(--color-border)',
              display: 'flex', alignItems: 'center', gap: 14,
              background: 'var(--color-surface)',
            }}>
              <div className="live-dot" style={{
                width: 8, height: 8, borderRadius: '50%',
                background: selected.status === 'active' ? 'var(--color-success)' : 'var(--color-muted)',
              }} />
              <div>
                <div style={{ fontWeight: 700, fontSize: 15, fontFamily: 'var(--font-mono)' }}>
                  {selected.caller_phone}
                </div>
                <div style={{ fontSize: 10, color: 'var(--color-muted)' }}>
                  Lang: {selected.language?.toUpperCase()} ·
                  Dialect: {selected.dialect?.replace('_', ' ')} ·
                  Confidence: {Math.round((selected.ai_confidence || 0) * 100)}% ·{' '}
              Verification:{' '}
              <span style={{ fontWeight: 700, color:
                selected.verification_state === 'confirmed' ? 'var(--color-success)' :
                selected.verification_state === 'partial'   ? 'var(--color-warning)' :
                selected.verification_state === 'failed'    ? 'var(--color-danger)'  : 'var(--color-muted)',
                textTransform: 'uppercase', fontSize: 10,
              }}>
                {selected.verification_state || 'pending'}
              </span>
              {' '}({selected.verification_attempts || 0} attempt/s)
                </div>
              </div>

              {/* Takeover button */}
              {selected.should_takeover && (
                <div style={{
                  marginLeft: 'auto',
                  display: 'flex', alignItems: 'center', gap: 8,
                  padding: '8px 16px', borderRadius: 8,
                  background: 'var(--color-danger)', color: 'white',
                  fontWeight: 700, fontSize: 12, cursor: 'pointer',
                  animation: 'panic-pulse 1s ease-in-out infinite',
                }}>
                  <Shield size={13} />
                  TAKE OVER CALL
                </div>
              )}
            </div>

            {/* Transcript */}
            <div style={{ flex: 1, overflow: 'auto', padding: '16px 20px' }}>
              <div style={{
                fontSize: 9, color: 'var(--color-muted)', letterSpacing: 1.5,
                textTransform: 'uppercase', marginBottom: 10,
              }}>
                Live Transcript
              </div>
              {(selected.transcript_lines || []).map((line, i) => (
                <TranscriptLine key={i} line={line} />
              ))}
              {(!selected.transcript_lines || selected.transcript_lines.length === 0) && (
                <div style={{ fontSize: 12, color: 'var(--color-muted)', fontStyle: 'italic' }}>
                  Waiting for caller to speak...
                </div>
              )}
            </div>

            {/* Agent note */}
            <div style={{
              padding: '12px 20px',
              borderTop: '1px solid var(--color-border)',
              background: 'var(--color-surface)',
            }}>
              <input
                value={agentNote}
                onChange={e => setAgentNote(e.target.value)}
                placeholder="Add agent note..."
                style={{
                  width: '100%', padding: '8px 12px', borderRadius: 8,
                  background: 'var(--color-surface-2)', border: '1px solid var(--color-border)',
                  color: 'var(--color-text)', fontSize: 12, outline: 'none',
                  fontFamily: 'var(--font-body)',
                }}
              />
            </div>
          </>
        )}
      </div>

      {/* ── RIGHT: Analysis panel ─────────────────────────────── */}
      <div style={{
        width: 300, borderLeft: '1px solid var(--color-border)',
        overflow: 'auto', padding: '16px 14px',
        background: 'var(--color-surface)',
        display: 'flex', flexDirection: 'column', gap: 14,
      }}>
        {selected ? (
          <>
            <SentimentMeter
              sentiment={selected.sentiment || 'neutral'}
              distressScore={selected.distress_score || 0}
            />
            <GISPanel gis={selected.gis_context} />
            <GrievanceForm
              entities={selected.extracted_entities}
              category={selected.grievance_category}
              aiConfidence={selected.ai_confidence}
              actionPlan={selected.action_plan}
              explainability={selected.explainability}
              callId={selected.call_id}
            />
          </>
        ) : (
          <div style={{ color: 'var(--color-muted)', fontSize: 12, textAlign: 'center', paddingTop: 40 }}>
            Select a call to see real-time AI analysis
          </div>
        )}
      </div>
    </div>
  )
}
