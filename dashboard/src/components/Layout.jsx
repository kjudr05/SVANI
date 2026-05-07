import React, { useEffect } from 'react'
import { Outlet, NavLink } from 'react-router-dom'
import { useCallStore } from '../store/callStore'
import { LayoutDashboard, BarChart3, Mic, Play, AlertTriangle } from 'lucide-react'

export default function Layout() {
  const { connect, connected, activeCalls, alerts } = useCallStore()
  const activeCount = Object.values(activeCalls).filter(c => c.status === 'active').length

  useEffect(() => { connect() }, [])

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>
      {/* Sidebar */}
      <aside style={{
        width: 220, background: 'var(--color-surface)',
        borderRight: '1px solid var(--color-border)',
        display: 'flex', flexDirection: 'column', flexShrink: 0,
      }}>
        {/* Logo */}
        <div style={{ padding: '20px 16px 16px', borderBottom: '1px solid var(--color-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <div style={{
              width: 36, height: 36, borderRadius: 8,
              background: 'linear-gradient(135deg, #f97316, #dc2626)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}>
              <Mic size={18} color="white" />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: 15, letterSpacing: 1 }}>SVANI</div>
              <div style={{ fontSize: 9, color: 'var(--color-muted)', letterSpacing: 1.5 }}>1092 HELPLINE AI</div>
            </div>
          </div>
        </div>

        {/* Connection status */}
        <div style={{ padding: '10px 16px', borderBottom: '1px solid var(--color-border)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <div className={connected ? 'live-dot' : ''} style={{
              width: 6, height: 6, borderRadius: '50%',
              background: connected ? 'var(--color-success)' : 'var(--color-danger)',
            }} />
            <span style={{ fontSize: 11, color: 'var(--color-muted)' }}>
              {connected ? 'LIVE' : 'CONNECTING...'}
            </span>
          </div>
        </div>

        {/* Nav */}
        <nav style={{ padding: '12px 8px', flex: 1 }}>
          {[
            { to: '/demo',      icon: Play,            label: 'Demo Simulator', badge: 0 },
            { to: '/dashboard', icon: LayoutDashboard, label: 'Live Calls',     badge: activeCount },
            { to: '/analytics', icon: BarChart3,       label: 'Analytics',      badge: 0 },
          ].map(({ to, icon: Icon, label, badge }) => (
            <NavLink key={to} to={to} style={({ isActive }) => ({
              display: 'flex', alignItems: 'center', gap: 10,
              padding: '9px 10px', borderRadius: 8, marginBottom: 2,
              textDecoration: 'none',
              background: isActive ? 'var(--color-surface-2)' : 'transparent',
              color: isActive ? 'var(--color-accent)' : 'var(--color-muted)',
              fontSize: 13, fontWeight: isActive ? 600 : 400, transition: 'all 0.15s',
            })}>
              <Icon size={15} />
              <span style={{ flex: 1 }}>{label}</span>
              {badge > 0 && (
                <span style={{
                  background: 'var(--color-danger)', color: 'white',
                  borderRadius: 10, padding: '1px 6px', fontSize: 10, fontWeight: 700,
                }}>{badge}</span>
              )}
            </NavLink>
          ))}
        </nav>

        {/* Alerts */}
        {alerts.length > 0 && (
          <div style={{ padding: '8px 12px', borderTop: '1px solid var(--color-border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6 }}>
              <AlertTriangle size={12} color="var(--color-danger)" />
              <span style={{ fontSize: 10, color: 'var(--color-danger)', fontWeight: 700 }}>
                {alerts.length} ALERT{alerts.length > 1 ? 'S' : ''}
              </span>
            </div>
            {alerts.slice(0, 2).map(a => (
              <div key={a.id} style={{
                fontSize: 10, color: 'var(--color-warning)', padding: '4px 6px',
                borderRadius: 4, background: 'rgba(234,179,8,0.08)', marginBottom: 4,
              }}>{a.message}</div>
            ))}
          </div>
        )}

        {/* Footer */}
        <div style={{ padding: '12px 16px', borderTop: '1px solid var(--color-border)' }}>
          <div style={{ fontSize: 9, color: 'var(--color-muted)', lineHeight: 1.6 }}>
            <div style={{ color: 'var(--color-accent)', fontWeight: 700, fontSize: 10 }}>Karnataka 1092</div>
            Swarajya-Vani v1.1<br />AI for Bharat 2026
          </div>
        </div>
      </aside>

      {/* Main */}
      <main style={{ flex: 1, overflow: 'auto', background: 'var(--color-bg)' }}>
        <Outlet />
      </main>
    </div>
  )
}
