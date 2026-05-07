import React from 'react'
import { MapPin, Phone, Tag, AlertTriangle, Users, Zap } from 'lucide-react'

const CATEGORY_COLORS = {
  FLOOD: '#06b6d4', FIRE: '#dc2626', ROAD_DAMAGE: '#f97316',
  POWER_OUTAGE: '#eab308', WATER_SUPPLY: '#3b82f6',
  LAW_ORDER: '#8b5cf6', MEDICAL_EMERGENCY: '#ef4444',
  TREE_FALL: '#22c55e', BUILDING_COLLAPSE: '#dc2626',
  MISSING_PERSON: '#f97316', OTHER: '#64748b',
}
const CATEGORY_ICONS = {
  FLOOD: '🌊', FIRE: '🔥', ROAD_DAMAGE: '🛣️', POWER_OUTAGE: '⚡',
  WATER_SUPPLY: '💧', LAW_ORDER: '🚔', MEDICAL_EMERGENCY: '🚑',
  TREE_FALL: '🌳', BUILDING_COLLAPSE: '🏚️', MISSING_PERSON: '👤', OTHER: '📋',
}

function Field({ icon: Icon, label, value, highlight }) {
  if (!value) return null
  return (
    <div style={{
      display: 'flex', gap: 10, padding: '8px 10px', borderRadius: 7,
      background: highlight ? 'rgba(249,115,22,0.08)' : 'var(--color-surface)',
      border: `1px solid ${highlight ? 'var(--color-accent)44' : 'var(--color-border)'}`,
      marginBottom: 6,
    }}>
      <Icon size={13} color={highlight ? 'var(--color-accent)' : 'var(--color-muted)'} style={{ marginTop: 2, flexShrink: 0 }} />
      <div>
        <div style={{ fontSize: 9, color: 'var(--color-muted)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 2 }}>
          {label}
        </div>
        <div style={{ fontSize: 12, color: 'var(--color-text)', fontWeight: 500, lineHeight: 1.4 }}>
          {value}
        </div>
      </div>
    </div>
  )
}

// Props: entities, category, aiConfidence, action_plan, explainability, callId
export default function GrievanceForm({ entities, category, aiConfidence, actionPlan, explainability, callId }) {
  const color = CATEGORY_COLORS[category] || '#64748b'
  const icon = CATEGORY_ICONS[category] || '📋'
  const confidence = Math.round((aiConfidence || 0) * 100)
  const lowConf = confidence < 72

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {/* Category badge */}
      {category && (
        <div style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '10px 14px', borderRadius: 9,
          background: `${color}18`, border: `1px solid ${color}44`,
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 20 }}>{icon}</span>
            <div>
              <div style={{ fontSize: 11, color: 'var(--color-muted)', marginBottom: 1 }}>Category</div>
              <div style={{ fontWeight: 800, fontSize: 14, color, letterSpacing: 0.5 }}>
                {category?.replace('_', ' ')}
              </div>
            </div>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div style={{ fontSize: 9, color: 'var(--color-muted)', marginBottom: 2 }}>AI CONFIDENCE</div>
            <div style={{
              fontSize: 16, fontWeight: 800, fontFamily: 'var(--font-mono)',
              color: lowConf ? 'var(--color-danger)' : confidence > 85 ? 'var(--color-success)' : 'var(--color-warning)',
            }}>
              {confidence}%
            </div>
          </div>
        </div>
      )}

      {/* Low confidence warning */}
      {lowConf && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px',
          borderRadius: 7, background: 'rgba(220,38,38,0.1)', border: '1px solid rgba(220,38,38,0.3)',
          animation: 'panic-pulse 1s ease-in-out infinite',
        }}>
          <AlertTriangle size={13} color="var(--color-danger)" />
          <span style={{ fontSize: 11, color: 'var(--color-danger)', fontWeight: 600 }}>
            Low AI confidence — human review recommended
          </span>
        </div>
      )}

      {/* Auto-filled entities */}
      <div>
        <div style={{ fontSize: 9, color: 'var(--color-muted)', letterSpacing: 1.5, marginBottom: 8, textTransform: 'uppercase' }}>
          Extracted Information
        </div>
        <Field icon={MapPin} label="Location" value={entities?.location} highlight />
        <Field icon={MapPin} label="Landmark" value={entities?.landmark} />
        <Field icon={MapPin} label="District" value={entities?.district} />
        <Field icon={Phone} label="Phone" value={entities?.phone_number} />
        <Field icon={Users} label="People Affected" value={entities?.people_count ? `${entities.people_count} persons` : null} />
        <Field icon={Tag} label="Issue" value={entities?.issue_description} />
        {entities?.urgency_keywords?.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4, marginTop: 4 }}>
            {entities.urgency_keywords.map(kw => (
              <span key={kw} style={{
                padding: '2px 8px', borderRadius: 12, fontSize: 10,
                background: 'rgba(249,115,22,0.12)', color: 'var(--color-accent)',
                border: '1px solid rgba(249,115,22,0.2)',
              }}>{kw}</span>
            ))}
          </div>
        )}
      </div>

      {/* Action Plan */}
      {actionPlan && (
        <div style={{
          padding: '10px 12px', borderRadius: 8,
          background: 'var(--color-surface)', border: '1px solid var(--color-border)',
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 5, marginBottom: 6 }}>
            <Zap size={11} color="var(--color-accent-2)" />
            <span style={{ fontSize: 9, color: 'var(--color-accent-2)', letterSpacing: 1.5, textTransform: 'uppercase', fontWeight: 700 }}>
              AI Action Plan
            </span>
          </div>
          <div style={{ fontSize: 11, color: 'var(--color-text)', lineHeight: 1.6 }}>
            {actionPlan}
          </div>
        </div>
      )}

      {/* Explainability */}
      {explainability && (
        <div style={{ padding: '8px 12px', borderRadius: 7, background: 'rgba(6,182,212,0.06)', border: '1px solid rgba(6,182,212,0.15)' }}>
          <div style={{ fontSize: 9, color: 'var(--color-accent-2)', marginBottom: 4, letterSpacing: 1, textTransform: 'uppercase' }}>
            Why this decision
          </div>
          <div style={{ fontSize: 10, color: 'var(--color-muted)', lineHeight: 1.5, fontStyle: 'italic' }}>
            {explainability}
          </div>
        </div>
      )}
    </div>
  )
}
