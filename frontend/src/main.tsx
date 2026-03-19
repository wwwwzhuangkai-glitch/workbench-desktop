import React from 'react'
import ReactDOM from 'react-dom/client'
import { ConfigProvider, theme } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import App from './App'
import { ThemeProvider, useTheme } from './theme/ThemeContext'
import './index.css'

function ThemedApp() {
  const { mode } = useTheme()

  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: mode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm,
        token: {
          colorPrimary: mode === 'dark' ? '#A8C7FA' : '#0B57D0',
          borderRadius: 12,
          fontFamily: "'Inter', -apple-system, 'Helvetica Neue', 'PingFang SC', sans-serif",
          ...(mode === 'dark' ? {
            colorBgContainer: '#1E1F20',
            colorBgElevated: '#2D2E30',
            colorBorder: '#3C4043',
            colorText: '#E3E3E3',
            colorTextSecondary: '#9AA0A6',
          } : {
            colorBgContainer: '#FFFFFF',
            colorBgElevated: '#FFFFFF',
            colorBorder: '#DADCE0',
          }),
        },
      }}
    >
      <App />
    </ConfigProvider>
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ThemeProvider>
      <ThemedApp />
    </ThemeProvider>
  </React.StrictMode>
)
