import { Button, Input, Tooltip, message, Tag } from 'antd'
import { CheckOutlined, ReloadOutlined, EditOutlined } from '@ant-design/icons'
import { useState } from 'react'
import type { ProofreadResult } from '@/api/client'
import { api } from '@/api/client'

const { TextArea } = Input

interface Props {
  result: ProofreadResult | null
  onUpdate: (updated: ProofreadResult) => void
}

export default function ActionBar({ result, onUpdate }: Props) {
  const [noteVisible, setNoteVisible] = useState(false)
  const [noteText, setNoteText] = useState(result?.human_note ?? '')
  const [loading, setLoading] = useState(false)

  if (!result || result.ai_status !== 'done') return null

  const handleReviewed = async () => {
    setLoading(true)
    try {
      const updated = await api.proofread.updateResult(result.id, { human_action: 'reviewed' })
      onUpdate(updated)
      message.success('已标记为「已审阅并修改」')
    } catch { message.error('操作失败') }
    finally { setLoading(false) }
  }

  const handleRetry = async () => {
    setLoading(true)
    try {
      await api.proofread.retryResult(result.id)
      message.success('已重新发起AI校对（多轮模式）')
    } catch { message.error('重试失败') }
    finally { setLoading(false) }
  }

  const handleSaveNote = async () => {
    setLoading(true)
    try {
      const updated = await api.proofread.updateResult(result.id, { human_note: noteText })
      onUpdate(updated)
      setNoteVisible(false)
      message.success('批注已保存')
    } catch { message.error('保存失败') }
    finally { setLoading(false) }
  }

  const isReviewed = result.human_action === 'reviewed'

  return (
    <div style={{
      borderTop: '1px solid var(--color-border-light)',
      padding: '10px 16px',
      background: 'var(--color-bg-elevated)',
    }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
        {isReviewed && (
          <Tag color="success" style={{ borderRadius: 'var(--radius-pill)' }}>
            ✅ 已审阅
          </Tag>
        )}
        {result.retry_count > 0 && (
          <Tag style={{
            background: 'var(--color-bg-hover)',
            color: 'var(--color-text-muted)',
            border: '1px solid var(--color-border)',
            borderRadius: 'var(--radius-pill)',
            fontSize: 11,
          }}>
            重试 ×{result.retry_count}
          </Tag>
        )}
        <div style={{ flex: 1 }} />
        <Tooltip title="标记为已审阅并修改（在真实题库中已处理）">
          <Button
            size="small"
            type={isReviewed ? 'primary' : 'default'}
            icon={<CheckOutlined />}
            onClick={handleReviewed}
            loading={loading}
            style={{ borderRadius: 'var(--radius-pill)' }}
          >
            已审阅并修改
          </Button>
        </Tooltip>
        <Tooltip title="重新校对此题（AI自我审查上一轮结果）">
          <Button
            size="small"
            icon={<ReloadOutlined />}
            onClick={handleRetry}
            loading={loading}
            style={{ borderRadius: 'var(--radius-pill)' }}
          >
            重试
          </Button>
        </Tooltip>
        <Tooltip title="添加批注">
          <Button
            size="small"
            icon={<EditOutlined />}
            onClick={() => { setNoteText(result.human_note ?? ''); setNoteVisible(!noteVisible) }}
            style={{ borderRadius: 'var(--radius-pill)' }}
          >
            批注
          </Button>
        </Tooltip>
      </div>

      {noteVisible && (
        <div style={{ marginTop: 10 }}>
          <TextArea value={noteText} onChange={e => setNoteText(e.target.value)}
            placeholder="输入人工批注..." rows={3} style={{ fontSize: 13 }} />
          <div style={{ marginTop: 6, display: 'flex', gap: 8 }}>
            <Button size="small" type="primary" onClick={handleSaveNote} loading={loading}
              style={{ borderRadius: 'var(--radius-pill)' }}>保存批注</Button>
            <Button size="small" onClick={() => setNoteVisible(false)}
              style={{ borderRadius: 'var(--radius-pill)' }}>取消</Button>
          </div>
        </div>
      )}

      {!noteVisible && result.human_note && (
        <div style={{
          marginTop: 8, padding: '6px 10px',
          background: 'var(--color-warning-surface)',
          border: '1px solid rgba(245, 158, 11, 0.3)',
          borderRadius: 'var(--radius-sm)',
          fontSize: 12, color: 'var(--color-warning)',
        }}>
          <EditOutlined style={{ marginRight: 6 }} />
          {result.human_note}
        </div>
      )}
    </div>
  )
}
