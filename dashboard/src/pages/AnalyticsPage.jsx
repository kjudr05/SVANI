import React, { useState, useEffect } from 'react'
import {
  BarChart, Bar, PieChart, Pie, Cell, LineChart, Line,
  XAxis, YAxis, Tooltip, ResponsiveContainer, Legend
} from 'recharts'

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const COLORS = ['#f97316','#06b6d4','#22c55e','#eab308','#8b5cf6','#ef4444','#3b82f6']

const MOCK_ANALYTICS = {
  total_calls: 1347,
  calls_today: 112,
  avg_response_time_ms: 1180,
  ai_resolution_rate: 0.81,
  escalation_rate: 0.19,
  bhasha_daan_contributions: 84,
  top_categories: [
    { name: 'ROAD DAMAGE', count: 312 },
    { name: 'POWER OUTAGE', count: 198 },
    { name: 'FLOOD', count: 167 },
    { name: 'WATER SUPPLY', count: 143 },
    { name: 'FIRE', count: 87 },
    { name: 'MEDICAL', count: 76 },
    { name: 'OTHER', count: 364 },
  ],
  top_districts: [
    { name: 'Bengaluru Urban', count: 387 },
    { name: 'Mysuru', count: 142 },
    { name: 'Dharwad', count: 118 },
    { name: 'Mangaluru', count: 96 },
    { name: 'Belagavi', count: 78 },
  ],
  language_distribution: { kn: 712, mixed: 388, hi: 157, en: 90 },
  dialect_distribution: {
    'Bengaluru Urban': 388, 'North Karnataka': 234,
    'Coastal': 187, 'Mysuru': 149, 'Dharwad': 118,
  },
  hourly_calls: Array.from({ length: 24 }, (_, h) => ({
    hour: `${h}:00`,
    calls: h >= 6 && h <= 22 ? Math.floor(20 + Math.random() * 80) : Math.floor(Math.random() * 15),
  })),
}

function StatCard({ label, value, sub, color }) {
  return (
    <div style={{
      padding: '16px 20px', borderRadius: 10,
      background: 'var(--color-surface)', border: '1px solid var(--color-border)',
      minWidth: 0,
    }}>
      <div style={{ fontSize: 10, color: 'var(--color-muted)', textTransform: 'uppercase', letterSpacing: 1.2, marginBottom: 6 }}>
        {label}
      </div>
      <div style={{ fontSize: 26, fontWeight: 800, fontFamily: 'var(--font-mono)', color: color || 'var(--color-text)', lineHeight: 1 }}>
        {value}
      </div>
      {sub && <div style={{ fontSize: 10, color: 'var(--color-muted)', marginTop: 5 }}>{sub}</div>}
    </div>
  )
}

const TOOLTIP_STYLE = {
  background: 'var(--color-surface-2)',
  border: '1px solid var(--color-border)',
  borderRadius: 8,
  color: 'var(--color-text)',
  fontSize: 11,
}

export default function AnalyticsPage() {
  const [data, setData] = useState(MOCK_ANALYTICS)
  const [heatmapData, setHeatmapData] = useState([])
  const [clusters, setClusters] = useState([])

  useEffect(() => {
    fetch(`${API}/api/v1/analytics/overview`)
      .then(r => r.json())
      .then(d => setData({ ...MOCK_ANALYTICS, ...d }))
      .catch(() => {}) // Use mock on error
    fetch(`${API}/api/v1/analytics/heatmap`)
      .then(r => r.json())
      .then(d => { setHeatmapData(d.heatmap || []); setClusters(d.active_clusters || []) })
      .catch(() => {})
  }, [])

  const langData = Object.entries(data.language_distribution || {}).map(([k, v]) => ({
    name: k.toUpperCase(), value: v,
  }))
  const dialectData = Object.entries(data.dialect_distribution || {}).map(([k, v]) => ({
    name: k, value: v,
  }))

  return (
    <div style={{ padding: '20px 24px', maxWidth: 1200 }}>
      <div style={{ marginBottom: 24 }}>
        <h1 style={{ fontSize: 22, fontWeight: 800, letterSpacing: 0.5 }}>Analytics</h1>
        <p style={{ color: 'var(--color-muted)', fontSize: 12, marginTop: 4 }}>
          Karnataka 1092 Helpline — SVANI AI Engine Performance
        </p>
      </div>

      {/* Stat cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 24 }}>
        <StatCard label="Total Calls" value={data.total_calls?.toLocaleString()} sub="All time" />
        <StatCard label="Today" value={data.calls_today} sub="Calls today" color="var(--color-accent-2)" />
        <StatCard label="Avg Response" value={`${data.avg_response_time_ms?.toFixed(0)}ms`} sub="End-to-end latency" color="var(--color-success)" />
        <StatCard label="AI Resolution" value={`${((data.ai_resolution_rate || 0) * 100).toFixed(0)}%`} sub="Resolved by AI" color="var(--color-accent)" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16, marginBottom: 16 }}>
        {/* Hourly calls chart */}
        <div style={{ padding: '16px 20px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}>
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 16 }}>Calls by Hour</div>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={data.hourly_calls || []}>
              <XAxis dataKey="hour" tick={{ fontSize: 9, fill: '#64748b' }} interval={2} />
              <YAxis tick={{ fontSize: 9, fill: '#64748b' }} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Bar dataKey="calls" fill="#f97316" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Language pie */}
        <div style={{ padding: '16px 20px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}>
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 16 }}>Language Distribution</div>
          <ResponsiveContainer width="100%" height={180}>
            <PieChart>
              <Pie data={langData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={65} label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`} labelLine={false} fontSize={9}>
                {langData.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Pie>
              <Tooltip contentStyle={TOOLTIP_STYLE} />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        {/* Category chart */}
        <div style={{ padding: '16px 20px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}>
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 16 }}>Top Grievance Categories</div>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={data.top_categories} layout="vertical">
              <XAxis type="number" tick={{ fontSize: 9, fill: '#64748b' }} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 9, fill: '#64748b' }} width={90} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Bar dataKey="count" radius={[0, 3, 3, 0]}>
                {(data.top_categories || []).map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Districts */}
        <div style={{ padding: '16px 20px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid var(--color-border)' }}>
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 16 }}>Top Districts</div>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={data.top_districts} layout="vertical">
              <XAxis type="number" tick={{ fontSize: 9, fill: '#64748b' }} />
              <YAxis type="category" dataKey="name" tick={{ fontSize: 9, fill: '#64748b' }} width={110} />
              <Tooltip contentStyle={TOOLTIP_STYLE} />
              <Bar dataKey="count" fill="#06b6d4" radius={[0, 3, 3, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Bhasha Daan */}
      <div style={{ padding: '16px 20px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid rgba(34,197,94,0.3)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--color-success)' }}>🏛️ Bhasha Daan Contributions</div>
            <div style={{ fontSize: 11, color: 'var(--color-muted)', marginTop: 4 }}>
              Unique dialect utterances flagged for national Bhashini corpus
            </div>
          </div>
          <div style={{ fontSize: 36, fontWeight: 800, fontFamily: 'var(--font-mono)', color: 'var(--color-success)' }}>
            {data.bhasha_daan_contributions}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 12, flexWrap: 'wrap' }}>
          {dialectData.map((d, i) => (
            <span key={d.name} style={{
              padding: '3px 10px', borderRadius: 12, fontSize: 10,
              background: `${COLORS[i % COLORS.length]}22`,
              color: COLORS[i % COLORS.length],
              border: `1px solid ${COLORS[i % COLORS.length]}44`,
            }}>
              {d.name}: {d.value}
            </span>
          ))}
        </div>
      </div>
      <GodViewHeatmap data={heatmapData} clusters={clusters} />
    </div>
  )
}

// God-View Heatmap Component — Phase 1 Feature
function GodViewHeatmap({ data, clusters }) {
  const DISTRICTS = ["Bengaluru Urban","Dharwad","Mangaluru","Mysuru","Belagavi","Kalaburagi","Shivamogga"]
  const CATEGORIES = ["power_outage","flood","road_damage","water_supply","fire","medical_emergency"]
  const SEV_COLORS = { critical: '#dc2626', high: '#f97316', medium: '#eab308', low: '#22c55e' }

  // Build lookup
  const lookup = {}
  ;(data || []).forEach(d => { lookup[`${d.district}__${d.category}`] = d })

  const maxCount = Math.max(...(data || []).map(d => d.count), 1)

  return (
    <div style={{ padding: '16px 20px', borderRadius: 10, background: 'var(--color-surface)', border: '1px solid var(--color-border)', marginTop: 16 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: 14 }}>
        <div>
          <div style={{ fontWeight: 800, fontSize: 14, color: 'var(--color-accent)' }}>🗺️ God-View Heatmap</div>
          <div style={{ fontSize: 10, color: 'var(--color-muted)', marginTop: 2 }}>
            Grievance clusters by district × category · Last 24h · Proactive governance
          </div>
        </div>
        {clusters && clusters.length > 0 && (
          <div style={{ padding: '4px 10px', borderRadius: 8, background: 'rgba(220,38,38,0.15)', border: '1px solid rgba(220,38,38,0.4)', fontSize: 10, color: '#dc2626', fontWeight: 700 }}>
            ⚠️ {clusters.length} ACTIVE CLUSTER{clusters.length > 1 ? 'S' : ''}
          </div>
        )}
      </div>

      {/* Active cluster alerts */}
      {clusters && clusters.map((c, i) => (
        <div key={i} style={{ marginBottom: 8, padding: '8px 12px', borderRadius: 8, background: 'rgba(220,38,38,0.08)', border: '1px solid rgba(220,38,38,0.3)', fontSize: 11 }}>
          <span style={{ color: '#dc2626', fontWeight: 700 }}>🚨 {c.id}</span>
          <span style={{ color: 'var(--color-muted)', marginLeft: 8 }}>
            {c.count} {c.category.replace('_',' ')} complaints in {c.district} within {c.window_minutes}min
          </span>
          <span style={{ marginLeft: 8, color: 'var(--color-warning)', fontStyle: 'italic' }}>
            → Alert: {c.department}
          </span>
        </div>
      ))}

      {/* Heatmap grid */}
      <div style={{ overflowX: 'auto' }}>
        <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 10 }}>
          <thead>
            <tr>
              <th style={{ padding: '4px 8px', textAlign: 'left', color: 'var(--color-muted)', fontWeight: 600, width: 130 }}>District</th>
              {CATEGORIES.map(cat => (
                <th key={cat} style={{ padding: '4px 6px', textAlign: 'center', color: 'var(--color-muted)', fontWeight: 600, fontSize: 9 }}>
                  {cat.replace('_','\n')}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {DISTRICTS.map(dist => (
              <tr key={dist}>
                <td style={{ padding: '3px 8px', color: 'var(--color-text)', fontWeight: 500 }}>{dist}</td>
                {CATEGORIES.map(cat => {
                  const d = lookup[`${dist}__${cat}`]
                  const count = d ? d.count : 0
                  const intensity = count / maxCount
                  const bgAlpha = count > 0 ? Math.min(0.9, 0.15 + intensity * 0.75) : 0
                  const color = d ? SEV_COLORS[d.severity] || '#f97316' : 'var(--color-border)'
                  return (
                    <td key={cat} style={{ padding: '3px 6px', textAlign: 'center' }}>
                      <div style={{
                        width: 36, height: 28, borderRadius: 5, margin: '0 auto',
                        background: count > 0 ? `${color}${Math.round(bgAlpha * 255).toString(16).padStart(2,'0')}` : 'rgba(255,255,255,0.03)',
                        border: `1px solid ${count > 0 ? color + '66' : 'var(--color-border)'}`,
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                        color: count > 0 ? color : 'var(--color-muted)',
                        fontWeight: count > 0 ? 700 : 400, fontSize: 10,
                        cursor: count > 0 ? 'pointer' : 'default',
                        transition: 'transform 0.15s',
                      }}
                        title={count > 0 ? `${dist}: ${count} ${cat.replace('_',' ')} complaints` : ''}
                      >
                        {count > 0 ? count : '·'}
                      </div>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div style={{ display: 'flex', gap: 12, marginTop: 10, flexWrap: 'wrap' }}>
        {Object.entries({ critical: 'Critical', high: 'High', medium: 'Medium', low: 'Low' }).map(([sev, label]) => (
          <div key={sev} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <div style={{ width: 10, height: 10, borderRadius: 2, background: SEV_COLORS[sev], opacity: 0.8 }} />
            <span style={{ fontSize: 9, color: 'var(--color-muted)' }}>{label}</span>
          </div>
        ))}
        <span style={{ fontSize: 9, color: 'var(--color-muted)', marginLeft: 'auto' }}>Darker = higher count · Proactive alerts sent when threshold crossed</span>
      </div>
    </div>
  )
}
