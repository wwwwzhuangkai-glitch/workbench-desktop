import { Layout, Tooltip } from 'antd'
import {
  UploadOutlined,
  CheckSquareOutlined,
  BarChartOutlined,
  SettingOutlined,
  SunOutlined,
  MoonOutlined,
} from '@ant-design/icons'
import { Outlet, useNavigate, useLocation } from 'react-router-dom'
import { useTheme } from '@/theme/ThemeContext'

const { Content } = Layout

const NAV_ITEMS = [
  { key: 'import', icon: <UploadOutlined />, label: '导入', path: '/import' },
  { key: 'proofread', icon: <CheckSquareOutlined />, label: '校对', path: '/proofread' },
  { key: 'summary', icon: <BarChartOutlined />, label: '报告', path: '/summary' },
  { key: 'settings', icon: <SettingOutlined />, label: '设置', path: '/settings' },
]

export default function AppShell() {
  const navigate = useNavigate()
  const location = useLocation()
  const { mode, toggle } = useTheme()

  const activeKey = NAV_ITEMS.find(item =>
    location.pathname.startsWith(item.path)
  )?.key ?? 'import'

  return (
    <Layout style={{ height: '100vh', background: 'var(--color-bg)' }}>
      {/* ── Title Bar ── */}
      <div
        className="titlebar-drag"
        style={{
          height: 'var(--header-height)',
          display: 'flex',
          alignItems: 'center',
          padding: '0 80px 0 80px',
          borderBottom: '1px solid var(--color-border-light)',
          background: 'var(--color-bg)',
          gap: 8,
          flexShrink: 0,
          transition: 'background var(--transition), border-color var(--transition)',
        }}
      >
        {/* Logo — Google Blue gradient */}
        <div
          className="titlebar-no-drag"
          style={{
            width: 30, height: 30,
            background: 'linear-gradient(135deg, #4285F4 0%, #0B57D0 100%)',
            borderRadius: 8,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 15, fontWeight: 700, color: '#fff',
            flexShrink: 0,
          }}
        >
          题
        </div>

        <span style={{
          fontSize: 14, fontWeight: 600,
          color: 'var(--color-text-primary)',
          marginRight: 20,
          letterSpacing: '-0.3px',
        }}>
          试题工作台
        </span>

        {/* Nav tabs */}
        <div className="titlebar-no-drag" style={{ display: 'flex', gap: 2 }}>
          {NAV_ITEMS.map(item => (
            <Tooltip key={item.key} title={item.label} placement="bottom">
              <button
                onClick={() => navigate(item.path)}
                style={{
                  display: 'flex', alignItems: 'center', gap: 5,
                  padding: '5px 14px',
                  border: 'none', borderRadius: 'var(--radius-pill)',
                  cursor: 'pointer',
                  fontSize: 12, fontWeight: 500,
                  transition: 'var(--transition)',
                  background: activeKey === item.key ? 'var(--color-accent-surface)' : 'transparent',
                  color: activeKey === item.key ? 'var(--color-accent)' : 'var(--color-text-muted)',
                  fontFamily: 'var(--font-sans)',
                }}
              >
                {item.icon}
                {item.label}
              </button>
            </Tooltip>
          ))}
        </div>

        <div style={{ flex: 1 }} />

        {/* Theme toggle */}
        <button
          className="titlebar-no-drag"
          onClick={toggle}
          style={{
            background: 'transparent',
            border: 'none',
            borderRadius: '50%',
            cursor: 'pointer',
            padding: 8,
            color: 'var(--color-text-secondary)',
            fontSize: 16,
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            transition: 'var(--transition)',
            width: 36, height: 36,
          }}
        >
          {mode === 'dark' ? <SunOutlined /> : <MoonOutlined />}
        </button>

        {/* Status indicator — pill style */}
        <div className="titlebar-no-drag" style={{
          display: 'flex', alignItems: 'center', gap: 6,
          padding: '4px 12px',
          borderRadius: 'var(--radius-pill)',
          background: 'var(--color-bg-elevated)',
          border: '1px solid var(--color-border-light)',
          fontSize: 11,
          color: 'var(--color-text-secondary)',
        }}>
          <div style={{
            width: 7, height: 7, borderRadius: '50%',
            background: 'var(--color-success)',
            boxShadow: '0 0 6px rgba(52, 168, 83, 0.4)',
          }} />
          本地运行中
        </div>
      </div>

      {/* ── Content ── */}
      <Content style={{
        height: 'calc(100vh - var(--header-height))',
        overflow: 'hidden',
        background: 'var(--color-bg)',
        transition: 'background var(--transition)',
      }}>
        <Outlet />
      </Content>
    </Layout>
  )
}
