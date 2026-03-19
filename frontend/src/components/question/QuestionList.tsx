import { Skeleton, Empty } from 'antd'
import type { QuestionUnitList, ProofreadResult } from '@/api/client'

const TYPE_COLORS: Record<string, string> = {
  choice: 'var(--color-accent)',
  fill: 'var(--color-success)',
  essay: 'var(--color-warning)',
  compound: '#A855F7',
}

const TYPE_SHORT: Record<string, string> = {
  choice: '选',
  fill: '填',
  essay: '解',
  compound: '综',
}

const CONCLUSION_COLORS: Record<string, string> = {
  无问题: 'var(--color-success)',
  轻微问题: 'var(--color-warning)',
  严重问题: 'var(--color-error)',
}

export type FilterType = 'all' | 'ok' | 'minor' | 'severe' | 'pending'

const FILTER_MAP: Record<FilterType, string | null> = {
  all: null,
  ok: '无问题',
  minor: '轻微问题',
  severe: '严重问题',
  pending: '__pending__',
}

interface Props {
  units: QuestionUnitList[]
  selectedId: number | null
  onSelect: (id: number) => void
  loading?: boolean
  results?: ProofreadResult[]
  filter?: FilterType
  onFilterChange?: (filter: FilterType) => void
}

export default function QuestionList({ units, selectedId, onSelect, loading, results, filter = 'all', onFilterChange }: Props) {
  // Build result map for conclusion dots & filtering
  const resultMap = new Map<number, ProofreadResult>()
  if (results) {
    results.forEach(r => resultMap.set(r.unit_id, r))
  }

  // Filter units
  const filteredUnits = filter === 'all' ? units : units.filter(unit => {
    const r = resultMap.get(unit.id)
    if (filter === 'pending') {
      return !r || r.ai_status !== 'done' || !r.ai_conclusion
    }
    return r?.ai_conclusion === FILTER_MAP[filter]
  })

  // Count per category
  const counts = {
    all: units.length,
    ok: 0, minor: 0, severe: 0, pending: 0,
  }
  units.forEach(u => {
    const r = resultMap.get(u.id)
    if (!r || r.ai_status !== 'done' || !r.ai_conclusion) {
      counts.pending++
    } else if (r.ai_conclusion === '无问题') counts.ok++
    else if (r.ai_conclusion === '轻微问题') counts.minor++
    else if (r.ai_conclusion === '严重问题') counts.severe++
  })

  if (loading) {
    return (
      <div style={{ padding: 10 }}>
        {Array.from({ length: 8 }).map((_, i) => (
          <Skeleton key={i} active paragraph={{ rows: 1 }} style={{ marginBottom: 6 }} />
        ))}
      </div>
    )
  }

  const filters: { key: FilterType; label: string; count: number }[] = [
    { key: 'all', label: '全部', count: counts.all },
    { key: 'ok', label: '✅', count: counts.ok },
    { key: 'minor', label: '⚠️', count: counts.minor },
    { key: 'severe', label: '❌', count: counts.severe },
    { key: 'pending', label: '⏳', count: counts.pending },
  ]

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      {/* Filter bar */}
      {results && results.length > 0 && onFilterChange && (
        <div className="filter-bar">
          {filters.map(f => (
            <button
              key={f.key}
              className={`filter-tag ${filter === f.key ? 'active' : ''}`}
              data-filter={f.key}
              onClick={() => onFilterChange(f.key)}
            >
              {f.label} {f.count > 0 && <span style={{ opacity: 0.7 }}>{f.count}</span>}
            </button>
          ))}
        </div>
      )}

      {/* List */}
      <div style={{ overflow: 'auto', flex: 1 }}>
        {filteredUnits.length === 0 ? (
          <Empty description={filter === 'all' ? '暂无题目' : '无匹配题目'} 
            style={{ marginTop: 40, color: 'var(--color-text-muted)' }} />
        ) : (
          filteredUnits.map(unit => {
            const isActive = selectedId === unit.id
            const typeColor = TYPE_COLORS[unit.question_type ?? ''] ?? 'var(--color-text-muted)'
            const result = resultMap.get(unit.id)
            const conclusionColor = result?.ai_conclusion ? CONCLUSION_COLORS[result.ai_conclusion] ?? null : null

            return (
              <div
                key={unit.id}
                onClick={() => onSelect(unit.id)}
                style={{
                  padding: '8px 12px',
                  cursor: 'pointer',
                  background: isActive ? 'var(--color-accent-surface)' : 'transparent',
                  borderLeft: `3px solid ${isActive ? 'var(--color-accent)' : 'transparent'}`,
                  borderBottom: '1px solid var(--color-border-light)',
                  transition: 'var(--transition)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                }}
              >
                {/* Type tag */}
                <span
                  style={{
                    fontSize: 10,
                    padding: '0 4px',
                    minWidth: 22,
                    textAlign: 'center',
                    background: `color-mix(in srgb, ${typeColor} 15%, transparent)`,
                    color: typeColor,
                    border: `1px solid color-mix(in srgb, ${typeColor} 25%, transparent)`,
                    borderRadius: 4,
                    lineHeight: '18px',
                    fontWeight: 500,
                    display: 'inline-block',
                  }}
                >
                  {TYPE_SHORT[unit.question_type ?? ''] ?? '?'}
                </span>

                {/* Question text */}
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{
                    fontSize: 11,
                    color: isActive ? 'var(--color-text-primary)' : 'var(--color-text-secondary)',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                  }}>
                    #{unit.order_index + 1} · {unit.stem_preview
                      ? unit.stem_preview.replace(/\$[^$]+\$/g, '[式]').slice(0, 40)
                      : unit.primary_question_id}
                  </div>
                </div>

                {/* Conclusion dot */}
                {conclusionColor && (
                  <div
                    className="conclusion-dot"
                    style={{ background: conclusionColor }}
                    title={result?.ai_conclusion ?? ''}
                  />
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}
