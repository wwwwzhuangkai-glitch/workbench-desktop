import { useState, useEffect, useMemo } from 'react'
import { Select, Table, Tag, Empty, message, Dropdown, Button, Space } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import { api } from '@/api/client'
import type { ProofreadTask, ProofreadResult, Package } from '@/api/client'

const CONCLUSION_MAP: Record<string, [string, string]> = {
  无问题: ['无问题', 'success'],
  轻微问题: ['轻微问题', 'warning'],
  严重问题: ['严重问题', 'error'],
}

export default function SummaryPage() {
  const [tasks, setTasks] = useState<ProofreadTask[]>([])
  const [packages, setPackages] = useState<Package[]>([])
  const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null)
  const [results, setResults] = useState<ProofreadResult[]>([])
  const [loading, setLoading] = useState(false)

  // Load all packages and all tasks on mount
  useEffect(() => {
    api.packages.list().then(setPackages).catch(() => {})
    api.proofread.listTasks().then(setTasks).catch(() => message.error('加载任务列表失败'))
  }, [])

  // Group tasks by package → round
  const taskOptions = useMemo(() => {
    const byPkg = new Map<number, { label: string; tasks: ProofreadTask[] }>()
    for (const t of tasks) {
      if (!byPkg.has(t.package_id)) {
        const pkg = packages.find(p => p.id === t.package_id)
        byPkg.set(t.package_id, {
          label: pkg ? `${pkg.source_id} ${pkg.subject || ''}` : `题包#${t.package_id}`,
          tasks: [],
        })
      }
      byPkg.get(t.package_id)!.tasks.push(t)
    }
    const opts: { label: string; options: { value: number; label: string }[] }[] = []
    byPkg.forEach((group) => {
      opts.push({
        label: group.label,
        options: group.tasks.map(t => ({
          value: t.id,
          label: `${t.round} · ${t.status === 'completed' ? '✅ 已完成' : t.status === 'running' ? '⏳ 进行中' : t.status} · ${t.total_units}题`,
        })),
      })
    })
    return opts
  }, [tasks, packages])

  useEffect(() => {
    if (!selectedTaskId) return
    setLoading(true)
    api.proofread.listResults(selectedTaskId).then(setResults).finally(() => setLoading(false))
  }, [selectedTaskId])

  const stats = {
    total: results.length,
    noIssue: results.filter(r => r.ai_conclusion === '无问题').length,
    minor: results.filter(r => r.ai_conclusion === '轻微问题').length,
    severe: results.filter(r => r.ai_conclusion === '严重问题').length,
    reviewed: results.filter(r => r.human_action === 'reviewed').length,
  }

  const selectedTask = tasks.find(t => t.id === selectedTaskId)

  return (
    <div style={{ height: '100%', overflow: 'auto', padding: 24 }}>
      <div style={{ maxWidth: 960, margin: '0 auto' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 20 }}>
          <h2 style={{ fontSize: 18, fontWeight: 700, margin: 0, color: 'var(--color-text-primary)' }}>校对报告</h2>

          {/* Export dropdown */}
          {selectedTask && selectedTask.status === 'completed' && (
            <Dropdown
              menu={{
                items: [
                  {
                    key: 'summary',
                    label: '📋 快速摘要 (.md)',
                    onClick: () => api.export.downloadSummary(selectedTask.id),
                  },
                  { type: 'divider' },
                  {
                    key: 'report-all',
                    label: '📄 完整报告 (.docx)',
                    onClick: () => api.export.downloadReport(selectedTask.id, 'all'),
                  },
                  {
                    key: 'report-issues',
                    label: '📄 仅问题报告 (.docx)',
                    onClick: () => api.export.downloadReport(selectedTask.id, 'severe,minor'),
                  },
                  { type: 'divider' },
                  {
                    key: 'preview',
                    label: '🖨️ 完整 PDF 预览',
                    onClick: () => api.export.openPreview(selectedTask.id),
                  },
                  {
                    key: 'preview-issues',
                    label: '🖨️ 仅问题 PDF 预览',
                    onClick: () => api.export.openPreview(selectedTask.id, 'severe,minor'),
                  },
                ],
              }}
            >
              <Button icon={<DownloadOutlined />} style={{ borderRadius: 'var(--radius-pill)' }}>
                导出报告
              </Button>
            </Dropdown>
          )}
        </div>

        <Select
          placeholder="选择题包 → 校次"
          value={selectedTaskId ?? undefined}
          onChange={setSelectedTaskId}
          style={{ width: '100%', marginBottom: 20 }}
          options={taskOptions}
          showSearch
          filterOption={(input, option) =>
            String(option?.label ?? '').toLowerCase().includes(input.toLowerCase())
          }
        />

        {selectedTaskId && (
          <>
            {/* Stats */}
            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
              gap: 12,
              marginBottom: 20,
            }}>
              {[
                { title: '总题数', value: stats.total, color: 'var(--color-text-primary)' },
                { title: '无问题', value: stats.noIssue, color: 'var(--color-success)' },
                { title: '轻微', value: stats.minor, color: 'var(--color-warning)' },
                { title: '严重', value: stats.severe, color: 'var(--color-error)' },
                { title: '已审阅', value: stats.reviewed, color: 'var(--color-accent-light)' },
              ].map(s => (
                <div key={s.title} style={{
                  background: 'var(--color-bg-card)',
                  border: '1px solid var(--color-border)',
                  borderRadius: 'var(--radius-md)',
                  padding: '14px 16px',
                }}>
                  <div style={{ fontSize: 11, color: 'var(--color-text-muted)', marginBottom: 4 }}>{s.title}</div>
                  <div style={{ fontSize: 24, fontWeight: 700, color: s.color }}>{s.value}</div>
                </div>
              ))}
            </div>

            {/* Results table */}
            <div style={{
              background: 'var(--color-bg-card)',
              borderRadius: 'var(--radius-lg)',
              border: '1px solid var(--color-border)',
              overflow: 'hidden',
            }}>
              <Table
                dataSource={results}
                rowKey="id"
                loading={loading}
                pagination={{ pageSize: 20 }}
                size="small"
                columns={[
                  { title: '题目ID', dataIndex: 'unit_id', width: 80 },
                  {
                    title: 'AI结论',
                    dataIndex: 'ai_conclusion',
                    width: 110,
                    filters: [
                      { text: '无问题', value: '无问题' },
                      { text: '轻微问题', value: '轻微问题' },
                      { text: '严重问题', value: '严重问题' },
                    ],
                    onFilter: (value, record) => record.ai_conclusion === value,
                    render: (v: string) => {
                      const [label, color] = CONCLUSION_MAP[v] ?? [v ?? '—', 'default']
                      return <Tag color={color}>{label}</Tag>
                    },
                  },
                  {
                    title: '人工操作',
                    dataIndex: 'human_action',
                    width: 100,
                    render: (v: string) => {
                      if (v === 'reviewed') return <Tag color="success">已审阅</Tag>
                      return <Tag color="default">待处理</Tag>
                    },
                  },
                  {
                    title: '批注',
                    dataIndex: 'human_note',
                    render: (v: string) => v || <span style={{ color: 'var(--color-text-muted)' }}>—</span>,
                  },
                ]}
              />
            </div>
          </>
        )}

        {!selectedTaskId && <Empty description="选择校对任务查看报告" style={{ marginTop: 60 }} />}
      </div>
    </div>
  )
}
