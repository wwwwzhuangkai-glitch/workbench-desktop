import { Tag, Divider, Empty, Space } from 'antd'
import type { QuestionUnit } from '@/api/client'
import LatexRenderer from './LatexRenderer'

const TYPE_LABELS: Record<string, [string, string]> = {
  single: ['单题', 'var(--color-accent)'],
  compound: ['复合题', '#A855F7'],
}

interface Props {
  unit: QuestionUnit | null
  showSolution?: boolean
  rawMode?: boolean
}

export default function QuestionPreview({ unit, showSolution = true, rawMode }: Props) {
  if (!unit) {
    return (
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        height: '100%', color: 'var(--color-text-muted)',
      }}>
        <Empty description="请选择题目" />
      </div>
    )
  }

  // ── Raw mode: show unrendered source text ──
  if (rawMode) {
    const parts: string[] = []
    
    if (unit.stem_latex) parts.push(unit.stem_latex)
    
    if (unit.unit_type === 'compound' && unit.sub_questions?.length > 0) {
      unit.sub_questions.forEach((sq: any, i: number) => {
        parts.push('')
        parts.push(`--- 第${i + 1}小题 (ID: ${sq.thisid}) ---`)
        if (sq.stem_latex) parts.push(sq.stem_latex)
        if (sq.options) {
          Object.entries(sq.options as Record<string, string>).forEach(([k, v]) => {
            parts.push(`${k}. ${v}`)
          })
        }
        if (sq.answer) parts.push(`答案：${sq.answer}`)
        if (sq.solution_latex) {
          parts.push(`解析：`)
          parts.push(sq.solution_latex)
        }
      })
    } else {
      if (unit.options) {
        parts.push('')
        Object.entries(unit.options).forEach(([k, v]) => {
          parts.push(`${k}. ${v}`)
        })
      }
      if (unit.answer) {
        parts.push('')
        parts.push(`答案：${unit.answer}`)
      }
      if (unit.solution_latex) {
        parts.push('')
        parts.push(`解析：`)
        parts.push(unit.solution_latex)
      }
    }

    return (
      <div className="raw-source-view" style={{ height: '100%' }}>
        {parts.join('\n')}
      </div>
    )
  }

  // ── Rendered mode ──
  const [typeLabel, typeColor] = TYPE_LABELS[unit.question_type ?? ''] ?? [unit.question_type, 'var(--color-text-muted)']

  // Build display ID: for compound questions, show all sub-IDs separated by slashes
  const displayId = unit.unit_type === 'compound' && unit.sub_questions?.length > 0
    ? unit.sub_questions.map((sq: any) => sq.thisid).join(' / ')
    : unit.primary_question_id

  // Helper: check if a given option label is part of the answer (handles multi-select like "B,C,D")
  const isAnswered = (answer: string | undefined, label: string) =>
    answer?.split(',').map(s => s.trim()).includes(label) ?? false

  return (
    <div style={{ padding: '16px 20px' }}>
      {/* Header */}
      <Space size={6} style={{ marginBottom: 14 }}>
        <Tag style={{
          background: `${typeColor}22`, color: typeColor,
          border: `1px solid ${typeColor}44`, borderRadius: 6,
        }}>
          {typeLabel}
        </Tag>
        {unit.subject && <Tag style={{ background: 'var(--color-bg-hover)', color: 'var(--color-text-secondary)', border: '1px solid var(--color-border)' }}>{unit.subject}</Tag>}
        <Tag style={{ fontFamily: 'var(--font-mono)', fontSize: 11, background: 'var(--color-bg-hover)', color: 'var(--color-text-muted)', border: '1px solid var(--color-border)' }}>
          ID: {displayId}
        </Tag>
      </Space>

      {/* Stem */}
      <div style={{
        background: 'var(--color-bg-elevated)',
        borderRadius: 'var(--radius-md)',
        padding: '14px 18px',
        marginBottom: 10,
        border: '1px solid var(--color-border-light)',
        boxShadow: 'var(--shadow-sm)',
      }}>
        <LatexRenderer latex={unit.stem_latex ?? ''} />
      </div>

      {/* Options */}
      {unit.options && (
        <div style={{ marginBottom: 10 }}>
          {Object.entries(unit.options).map(([label, text]) => (
            <div
              key={label}
              style={{
                display: 'flex',
                gap: 8,
                padding: '5px 10px',
                borderRadius: 'var(--radius-sm)',
                background: isAnswered(unit.answer ?? undefined, label) ? 'var(--color-success-surface)' : 'transparent',
              }}
            >
              <span style={{
                fontWeight: 600,
                color: isAnswered(unit.answer ?? undefined, label) ? 'var(--color-success)' : 'var(--color-text-muted)',
                minWidth: 22,
              }}>
                {label}.
              </span>
              <LatexRenderer latex={text} />
            </div>
          ))}
        </div>
      )}

      {/* Sub-questions (compound) */}
      {unit.unit_type === 'compound' && unit.sub_questions?.length > 0 && (
        <div style={{ marginTop: 12 }}>
          {unit.sub_questions.map((sq: any, i: number) => (
            <div key={sq.thisid} style={{
              marginBottom: 16, paddingLeft: 14,
              borderLeft: '3px solid var(--color-border-light)',
            }}>
              <div style={{ fontSize: 11, color: 'var(--color-text-muted)', marginBottom: 4 }}>
                ({i + 1}) ID: {sq.thisid}
              </div>
              <LatexRenderer latex={sq.stem_latex ?? ''} />
              
              {sq.options && (
                <div style={{ marginTop: 4, marginBottom: 4 }}>
                  {Object.entries(sq.options as Record<string, string>).map(([label, text]) => (
                    <div
                      key={label}
                      style={{
                        display: 'flex', gap: 8, padding: '3px 8px',
                        borderRadius: 'var(--radius-sm)',
                        background: isAnswered(sq.answer, label) ? 'var(--color-success-surface)' : 'transparent',
                      }}
                    >
                      <span style={{
                        fontWeight: 600, minWidth: 22,
                        color: isAnswered(sq.answer, label) ? 'var(--color-success)' : 'var(--color-text-muted)',
                      }}>{label}.</span>
                      <LatexRenderer latex={text} />
                    </div>
                  ))}
                </div>
              )}
              
              {showSolution && sq.answer && (
                <div style={{ marginTop: 6 }}>
                  <span style={{ fontWeight: 600, color: 'var(--color-success)', fontSize: 13 }}>答案：</span>
                  <LatexRenderer latex={sq.answer} />
                </div>
              )}
              {showSolution && sq.solution_latex && (
                <div style={{ marginTop: 4 }}>
                  <div style={{ fontWeight: 600, color: 'var(--color-accent)', fontSize: 13, marginBottom: 2 }}>解析：</div>
                  <div style={{
                    background: 'var(--color-accent-surface)',
                    borderRadius: 'var(--radius-sm)',
                    padding: '8px 12px',
                    borderLeft: '2px solid var(--color-accent)',
                    fontSize: 13,
                  }}>
                    <LatexRenderer latex={sq.solution_latex} />
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Answer & Solution (single) */}
      {showSolution && unit.unit_type !== 'compound' && (
        <>
          <Divider style={{ margin: '14px 0', borderColor: 'var(--color-border-light)' }} />
          <div style={{ marginBottom: 8 }}>
            <span style={{ fontWeight: 600, color: 'var(--color-success)', marginRight: 8 }}>答案：</span>
            <LatexRenderer latex={unit.answer ?? '（暂无）'} />
          </div>
          {unit.solution_latex && (
            <div>
              <div style={{ fontWeight: 600, color: 'var(--color-accent)', marginBottom: 4 }}>解析：</div>
              <div style={{
                background: 'var(--color-accent-surface)',
                borderRadius: 'var(--radius-md)',
                padding: '12px 16px',
                borderLeft: '3px solid var(--color-accent)',
              }}>
                <LatexRenderer latex={unit.solution_latex} />
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
