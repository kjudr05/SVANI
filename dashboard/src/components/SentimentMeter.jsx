import React from 'react'

const SENTIMENT_CONFIG = {
  panic:   { label: 'PANIC',   color: '#dc2626', bg: 'rgba(220,38,38,0.15)',  bar: 1.0 },
  distress:{ label: 'DISTRESS',color: '#f97316', bg: 'rgba(249,115,22,0.12)', bar: 0.75 },
  anger:   { label: 'ANGER',   color: '#eab308', bg: 'rgba(234,179,8,0.12)',  bar: 0.65 },
  neutral: { label: 'NEUTRAL', color: '#64748b', bg: 'rgba(100,116,139,0.10)',bar: 0.40 },
  calm:    { label: 'CALM',    color: '#06b6d4', bg: 'rgba(6,182,212,0.12)',  bar: 0.20 },
  relief:  { label: 'RELIEF',  color: '#22c55e', bg: 'rgba(34,197,94,0.12)',  bar: 0.10 },
}

export default function SentimentMeter({ sentiment = 'neutral', distressScore = 0 }) {
  const cfg = SENTIMENT_CONFIG[sentiment] || SENTIMENT_CONFIG.neutral
  const isPanic = sentiment === 'panic'

  return (
    <div style={{
      padding: 16,
      borderRadius: 10,
      border: `1px solid ${cfg.color}44`,
      background: cfg.bg,
      ...(isPanic ? { animation: 'panic-pulse 1s ease-in-out infinite' } : {}),
    }}>
      {/* Label */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          {/* Waveform visualizer */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 2, height: 18 }}>
            {[0.4, 0.7, 1.0, 0.8, 0.5].map((h, i) => (
              <div key={i} className="wave-bar" style={{
                width: 3, borderRadius: 2,
                background: cfg.color,
                height: `${h * 18 * (distressScore || 0.3)}px`,
                opacity: 0.8 + i * 0.04,
                animationDuration: `${0.6 + i * 0.1}s`,
              }} />
            ))}
          </div>
          <span style={{ fontWeight: 800, fontSize: 13, color: cfg.color, letterSpacing: 2 }}>
            {cfg.label}
          </span>
        </div>
        <span style={{ fontFamily: 'var(--font-mono)', fontSize: 18, fontWeight: 700, color: cfg.color }}>
          {(distressScore * 100).toFixed(0)}<span style={{ fontSize: 11 }}>%</span>
        </span>
      </div>

      {/* Bar chart — all sentiments */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 5 }}>
        {Object.entries(SENTIMENT_CONFIG).map(([key, c]) => {
          const isActive = key === sentiment
          const width = isActive ? `${distressScore * 100}%` : `${c.bar * 15}%`
          return (
            <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ width: 52, fontSize: 9, color: isActive ? c.color : 'var(--color-muted)', fontWeight: isActive ? 700 : 400 }}>
                {c.label}
              </span>
              <div style={{ flex: 1, height: 4, borderRadius: 2, background: 'var(--color-border)' }}>
                <div className="bar-fill" style={{
                  height: '100%', borderRadius: 2,
                  background: isActive ? c.color : c.color + '44',
                  width: isActive ? `${distressScore * 100}%` : `${c.bar * 20}%`,
                  transition: 'width 0.5s ease',
                }} />
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
