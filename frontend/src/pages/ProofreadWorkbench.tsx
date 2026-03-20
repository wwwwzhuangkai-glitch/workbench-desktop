import { useState, useEffect, useCallback, useRef } from 'react'
import { Select, Button, Progress, Tag, message, Spin, Tooltip, Dropdown } from 'antd'
import {
  PlayCircleOutlined,
  LoadingOutlined,
  CodeOutlined,
  EyeOutlined,
  ReloadOutlined,
  DownloadOutlined,
  LeftOutlined,
  RightOutlined,
} from '@ant-design/icons'
import { useParams } from 'react-router-dom'
import { api } from '@/api/client'
import type {
  Package, QuestionUnitList, QuestionUnit, ProofreadTask, ProofreadResult,
} from '@/api/client'
import QuestionList, { type FilterType } from '@/components/question/QuestionList'
import QuestionPreview from '@/components/question/QuestionPreview'
import AIPanel from '@/components/proofread/AIPanel'
import ActionBar from '@/components/proofread/ActionBar'

export default function ProofreadWorkbench() {
  const { packageId: urlPkgId } = useParams()

  // Data state
  const [packages, setPackages] = useState<Package[]>([])
  const [selectedPkgId, setSelectedPkgId] = useState<number | null>(urlPkgId ? Number(urlPkgId) : null)
  const [units, setUnits] = useState<QuestionUnitList[]>([])
  const [selectedDetail, setSelectedDetail] = useState<QuestionUnit | null>(null)
  const [selectedUnitId, setSelectedUnitId] = useState<number | null>(null)

  // Proofread state
  const [tasks, setTasks] = useState<ProofreadTask[]>([])
  const [activeTask, setActiveTask] = useState<ProofreadTask | null>(null)
  const [results, setResults] = useState<ProofreadResult[]>([])
  const [currentResult, setCurrentResult] = useState<ProofreadResult | null>(null)

  // Raw mode state (two independent toggles)
  const [questionRawMode, setQuestionRawMode] = useState(false)
  const [aiRawMode, setAiRawMode] = useState(false)

  // Filter state
  const [filter, setFilter] = useState<FilterType>('all')

  // UI state
  const [loadingUnits, setLoadingUnits] = useState(false)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [creatingTask, setCreatingTask] = useState(false)
  const [selectedRound, setSelectedRound] = useState('一校')
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Fetch packages
  useEffect(() => {
    api.packages.list().then(setPackages).catch(() => message.error('加载题包失败'))
  }, [])

  // Fetch questions when package changes
  useEffect(() => {
    if (!selectedPkgId) { setUnits([]); return }
    setLoadingUnits(true)
    api.questions.list(selectedPkgId).then(setUnits).finally(() => setLoadingUnits(false))
    api.proofread.listTasks(selectedPkgId).then(t => {
      setTasks(t)
      const running = t.find(x => x.status === 'running') ?? t[t.length - 1]
      if (running) {
        setActiveTask(running)
        api.proofread.listResults(running.id).then(setResults)
      }
    })
  }, [selectedPkgId])

  // Fetch question detail
  const handleSelectUnit = useCallback(async (id: number) => {
    setSelectedUnitId(id)
    setLoadingDetail(true)
    try {
      const detail = await api.questions.get(id)
      setSelectedDetail(detail)
      const r = results.find(r => r.unit_id === id)
      setCurrentResult(r ?? null)
    } finally { setLoadingDetail(false) }
  }, [results])

  // Poll task progress
  useEffect(() => {
    if (!activeTask || activeTask.status !== 'running') return
    pollingRef.current = setInterval(async () => {
      const task = await api.proofread.getTask(activeTask.id)
      setActiveTask(task)
      const res = await api.proofread.listResults(task.id)
      setResults(res)
      if (task.status !== 'running') clearInterval(pollingRef.current!)
    }, 3000)
    return () => { if (pollingRef.current) clearInterval(pollingRef.current) }
  }, [activeTask?.id, activeTask?.status])

  // Update result when results change
  useEffect(() => {
    if (selectedUnitId) {
      setCurrentResult(results.find(r => r.unit_id === selectedUnitId) ?? null)
    }
  }, [results, selectedUnitId])

  const handleCreateAndRun = async () => {
    if (!selectedPkgId) return
    setCreatingTask(true)
    try {
      const task = await api.proofread.createTask({ package_id: selectedPkgId, round: selectedRound })
      setActiveTask(task)
      await api.proofread.runTask(task.id)
      const updated = await api.proofread.getTask(task.id)
      setActiveTask(updated)
      const res = await api.proofread.listResults(task.id)
      setResults(res)
      message.success(`已启动${selectedRound}`)
    } catch {
      message.error('创建校对任务失败')
    } finally { setCreatingTask(false) }
  }

  const progress = activeTask ? Math.round((activeTask.completed_units / Math.max(activeTask.total_units, 1)) * 100) : 0

  return (
    <div style={{ height: '100%', display: 'flex', flexDirection: 'column' }}>
      {/* ── Toolbar ── */}
      <div style={{
        padding: '8px 16px',
        borderBottom: '1px solid var(--color-border-light)',
        display: 'flex', alignItems: 'center', gap: 10,
        background: 'var(--color-bg-elevated)',
        transition: 'background var(--transition)',
        flexShrink: 0,
      }}>
        <Select
          placeholder="选择题包"
          value={selectedPkgId ?? undefined}
          onChange={(v) => { setSelectedPkgId(v); setSelectedDetail(null); setSelectedUnitId(null); setResults([]); setFilter('all'); }}
          style={{ width: 200 }}
          options={packages.map(p => ({
            value: p.id,
            label: `${p.source_id} · ${p.total_units}题`,
          }))}
        />
        <Select
          value={selectedRound}
          onChange={setSelectedRound}
          style={{ width: 90 }}
          options={['一校', '二校', '三校'].map(v => ({ value: v, label: v }))}
        />
        <Button
          type="primary"
          icon={<PlayCircleOutlined />}
          loading={creatingTask}
          disabled={!selectedPkgId}
          onClick={handleCreateAndRun}
          style={{ borderRadius: 'var(--radius-pill)' }}
        >
          启动校对
        </Button>

        {activeTask && activeTask.status === 'running' && (
          <>
            <Progress percent={progress} size="small" style={{ width: 140, margin: 0 }}
              strokeColor="var(--color-accent)" />
            <span style={{ fontSize: 11, color: 'var(--color-text-muted)' }}>
              {activeTask.completed_units}/{activeTask.total_units}
            </span>
          </>
        )}
        {activeTask && activeTask.status === 'completed' && (
          <Tag color="success">校对完成</Tag>
        )}

        {/* Batch retry failed */}
        {activeTask && results.filter(r => r.ai_status === 'error').length > 0 && (
          <Tooltip title="重新校对所有失败题目">
            <Button
              size="small"
              danger
              icon={<ReloadOutlined />}
              onClick={async () => {
                try {
                  const res = await api.proofread.retryFailed(activeTask.id)
                  message.success(`正在重试 ${res.count} 道失败题目`)
                  const updated = await api.proofread.getTask(activeTask.id)
                  setActiveTask(updated)
                } catch { message.error('批量重试失败') }
              }}
              style={{ borderRadius: 'var(--radius-pill)' }}
            >
              重试失败 ({results.filter(r => r.ai_status === 'error').length})
            </Button>
          </Tooltip>
        )}

        {/* Per-round export buttons */}
        {tasks.filter(t => t.status === 'completed').map(t => (
          <Dropdown
            key={t.id}
            menu={{
              items: [
                {
                  key: 'summary',
                  label: '📋 快速摘要 (.md)',
                  onClick: () => api.export.downloadSummary(t.id),
                },
                { type: 'divider' },
                {
                  key: 'report-all',
                  label: '📄 完整报告 (.docx)',
                  onClick: () => api.export.downloadReport(t.id, 'all'),
                },
                {
                  key: 'report-issues',
                  label: '📄 仅问题报告 (.docx)',
                  onClick: () => api.export.downloadReport(t.id, 'severe,minor'),
                },
                { type: 'divider' },
                {
                  key: 'preview-all',
                  label: '🖨️ 完整 PDF 预览',
                  onClick: () => api.export.openPreview(t.id, 'all'),
                },
                {
                  key: 'preview-issues',
                  label: '🖨️ 仅问题 PDF 预览',
                  onClick: () => api.export.openPreview(t.id, 'severe,minor'),
                },
              ],
            }}
          >
            <Button
              size="small"
              icon={<DownloadOutlined />}
              style={{ borderRadius: 'var(--radius-pill)' }}
            >
              {t.round}导出
            </Button>
          </Dropdown>
        ))}

        <div style={{ flex: 1 }} />

        {/* Two independent source toggle buttons */}
        {selectedDetail && (
          <>
            <Tooltip title={questionRawMode ? '题目：预览模式' : '题目：源码模式'}>
              <button
                className={`pill-btn ${questionRawMode ? 'active' : ''}`}
                onClick={() => setQuestionRawMode(!questionRawMode)}
              >
                {questionRawMode ? <EyeOutlined /> : <CodeOutlined />}
                {'</>题'}
              </button>
            </Tooltip>
            <Tooltip title={aiRawMode ? 'AI：预览模式' : 'AI：源码模式'}>
              <button
                className={`pill-btn ${aiRawMode ? 'active' : ''}`}
                onClick={() => setAiRawMode(!aiRawMode)}
              >
                {aiRawMode ? <EyeOutlined /> : <CodeOutlined />}
                {'</>AI'}
              </button>
            </Tooltip>
          </>
        )}
      </div>

      {/* ── Main Content ── */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden' }}>

        {/* Left: Question list */}
        <div style={{
          width: 220,
          borderRight: '1px solid var(--color-border-light)',
          overflow: 'hidden',
          display: 'flex', flexDirection: 'column',
          flexShrink: 0,
          transition: 'border-color var(--transition)',
        }}>
          <div style={{
            padding: '8px 12px',
            borderBottom: '1px solid var(--color-border-light)',
            fontSize: 11, fontWeight: 600,
            color: 'var(--color-text-muted)',
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
          }}>
            题目列表 ({units.length})
          </div>
          <QuestionList
            units={units}
            selectedId={selectedUnitId}
            onSelect={handleSelectUnit}
            loading={loadingUnits}
            results={results}
            filter={filter}
            onFilterChange={setFilter}
          />
        </div>

        {/* Center: Question Preview */}
        <div style={{
          flex: 1,
          overflow: 'auto',
          borderRight: '1px solid var(--color-border-light)',
          display: 'flex',
          flexDirection: 'column',
          transition: 'border-color var(--transition)',
        }}>
          <div style={{
            padding: '8px 20px',
            borderBottom: '1px solid var(--color-border-light)',
            fontSize: 11, fontWeight: 600,
            color: 'var(--color-text-muted)',
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
            display: 'flex', alignItems: 'center', gap: 8,
          }}>
            {questionRawMode ? (
              <><CodeOutlined /> 题目源码</>
            ) : (
              <>题目预览</>
            )}
            <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 4 }}>
              <span style={{ fontSize: 10, opacity: 0.8, marginRight: 4, textTransform: 'none', letterSpacing: 0 }}>
                {selectedUnitId ? `${units.findIndex(u => u.id === selectedUnitId) + 1}/${units.length}` : ''}
              </span>
              <Button
                size="small"
                type="text"
                icon={<LeftOutlined style={{ fontSize: 10 }} />}
                disabled={!selectedUnitId || units.findIndex(u => u.id === selectedUnitId) <= 0}
                onClick={() => {
                  const idx = units.findIndex(u => u.id === selectedUnitId)
                  if (idx > 0) handleSelectUnit(units[idx - 1].id)
                }}
                style={{ width: 24, height: 24, minWidth: 24 }}
              />
              <Button
                size="small"
                type="text"
                icon={<RightOutlined style={{ fontSize: 10 }} />}
                disabled={!selectedUnitId || units.findIndex(u => u.id === selectedUnitId) >= units.length - 1}
                onClick={() => {
                  const idx = units.findIndex(u => u.id === selectedUnitId)
                  if (idx < units.length - 1) handleSelectUnit(units[idx + 1].id)
                }}
                style={{ width: 24, height: 24, minWidth: 24 }}
              />
            </div>
          </div>

          {loadingDetail ? (
            <div style={{ display: 'flex', justifyContent: 'center', padding: 40 }}>
              <Spin indicator={<LoadingOutlined />} />
            </div>
          ) : (
            <div style={{ flex: 1, overflow: 'auto' }}>
              <QuestionPreview unit={selectedDetail} rawMode={questionRawMode} />
            </div>
          )}
        </div>

        {/* Right: AI Panel + Action Bar */}
        <div style={{
          width: '40%',
          minWidth: 380,
          display: 'flex', flexDirection: 'column',
          overflow: 'hidden',
          flexShrink: 0,
        }}>
          <div style={{
            padding: '8px 16px',
            borderBottom: '1px solid var(--color-border-light)',
            fontSize: 11, fontWeight: 600,
            color: 'var(--color-text-muted)',
            textTransform: 'uppercase',
            letterSpacing: '0.05em',
            display: 'flex', alignItems: 'center', gap: 8,
          }}>
            {aiRawMode ? (
              <><CodeOutlined /> AI 源码</>
            ) : (
              <>AI 校对意见</>
            )}
          </div>
          <div style={{ flex: 1, overflow: 'auto' }}>
            <AIPanel result={currentResult} loading={loadingDetail} rawMode={aiRawMode} />
          </div>
          <ActionBar
            result={currentResult}
            onUpdate={(updated) => {
              setResults(prev => prev.map(r => r.id === updated.id ? updated : r))
              setCurrentResult(updated)
            }}
          />
        </div>
      </div>
    </div>
  )
}
