import { Skeleton, Empty, Spin } from 'antd'
import ReactMarkdown from 'react-markdown'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'
import type { ProofreadResult } from '@/api/client'

const CONCLUSION_CONFIG: Record<string, { color: string; bg: string; label: string }> = {
  无问题: { color: 'var(--color-success)', bg: 'var(--color-success-surface)', label: '✅ 无问题' },
  轻微问题: { color: 'var(--color-warning)', bg: 'var(--color-warning-surface)', label: '⚠️ 轻微问题' },
  严重问题: { color: 'var(--color-error)', bg: 'var(--color-error-surface)', label: '❌ 严重问题' },
}

interface Props {
  result: ProofreadResult | null
  loading?: boolean
  rawMode?: boolean
}

export default function AIPanel({ result, loading, rawMode }: Props) {
  if (loading) {
    return <div style={{ padding: 16 }}><Skeleton active paragraph={{ rows: 6 }} /></div>
  }

  if (!result) {
    return (
      <div style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
        height: '100%', color: 'var(--color-text-muted)',
      }}>
        <Empty description="选择题目查看AI校对意见" />
      </div>
    )
  }

  if (result.ai_status === 'processing') {
    return (
      <div style={{
        display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
        height: '100%', gap: 12,
      }}>
        <Spin size="large" />
        <span style={{ color: 'var(--color-text-muted)', fontSize: 13 }}>AI 校对中，请稍候...</span>
      </div>
    )
  }

  if (result.ai_status === 'pending') {
    return (
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%',
      }}>
        <Empty description="等待发起校对任务" />
      </div>
    )
  }

  if (result.ai_status === 'error') {
    return (
      <div style={{ padding: 16 }}>
        <div style={{
          background: 'var(--color-error-surface)',
          borderRadius: 'var(--radius-md)',
          padding: '10px 14px',
          color: 'var(--color-error)',
          fontSize: 13,
          borderLeft: '3px solid var(--color-error)',
        }}>
          校对失败：{result.ai_markdown_output}
        </div>
      </div>
    )
  }

  const conf = result.ai_conclusion ? CONCLUSION_CONFIG[result.ai_conclusion] : null

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* Conclusion badge */}
      {conf && (
        <div style={{
          background: conf.bg,
          borderBottom: `2px solid ${conf.color}`,
          padding: '10px 16px',
          display: 'flex',
          alignItems: 'center',
          gap: 8,
          fontWeight: 600,
          fontSize: 13,
          color: conf.color,
        }}>
          {conf.label}
        </div>
      )}

      {/* Content: raw or rendered */}
      {rawMode ? (
        <div className="raw-source-view" style={{ flex: 1, overflow: 'auto' }}>
          {result.ai_markdown_output ?? ''}
        </div>
      ) : (
        <div className="ai-markdown" style={{ flex: 1, overflow: 'auto', padding: '12px 16px' }}>
          <ReactMarkdown
            remarkPlugins={[remarkMath]}
            rehypePlugins={[rehypeKatex]}
          >
            {result.ai_markdown_output ?? ''}
          </ReactMarkdown>
        </div>
      )}
    </div>
  )
}
