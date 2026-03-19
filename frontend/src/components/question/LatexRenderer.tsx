import { useMemo } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'

const API_BASE = 'http://127.0.0.1:18920'

interface Props {
  latex: string
  className?: string
}

export default function LatexRenderer({ latex, className }: Props) {
  const normalized = useMemo(() => {
    if (!latex) return ''
    let text = latex
      // Convert LaTeX display math delimiters to markdown
      .replace(/\\\[/g, '$$')
      .replace(/\\\]/g, '$$')
      .replace(/\\\(/g, '$')
      .replace(/\\\)/g, '$')
    
    // Resolve image paths: ![img](/static/images/...) -> full URL
    text = text.replace(
      /!\[img\]\(\/static\/images\/([^)]+)\)/g,
      (_, path) => `![img](${API_BASE}/static/images/${path})`
    )
    
    return text
  }, [latex])

  return (
    <div className={className} style={{ lineHeight: 1.85, wordBreak: 'break-word' }}>
      <ReactMarkdown
        remarkPlugins={[remarkMath]}
        rehypePlugins={[rehypeKatex]}
        components={{
          img: ({ src, alt }) => (
            <img
              src={src}
              alt={alt || '题目图片'}
              style={{
                minWidth: 120,
                maxWidth: '40%',
                maxHeight: 400,
                objectFit: 'contain',
                borderRadius: 8,
                margin: '10px auto',
                display: 'block',
                border: '1px solid var(--color-border-light)',
                padding: 4,
                background: 'var(--color-bg-elevated)',
              }}
            />
          ),
          code: ({ children }) => (
            <span style={{
              background: 'var(--color-accent-surface)',
              border: '1px solid rgba(99, 102, 241, 0.25)',
              borderRadius: 4,
              padding: '1px 6px',
              fontSize: 11,
              color: 'var(--color-accent-light)',
            }}>
              {children}
            </span>
          ),
        }}
      >
        {normalized}
      </ReactMarkdown>
    </div>
  )
}
