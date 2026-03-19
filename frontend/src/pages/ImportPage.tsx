import { useState, useEffect, useCallback } from 'react'
import { Upload, Button, Table, message, Popconfirm, Tag, Space, Tooltip } from 'antd'
import {
  UploadOutlined,
  InboxOutlined,
  DeleteOutlined,
  RightOutlined,
} from '@ant-design/icons'
import { useNavigate } from 'react-router-dom'
import { api } from '@/api/client'
import type { Package } from '@/api/client'

const { Dragger } = Upload

export default function ImportPage() {
  const navigate = useNavigate()
  const [packages, setPackages] = useState<Package[]>([])
  const [loading, setLoading] = useState(false)

  const fetchPackages = useCallback(async () => {
    setLoading(true)
    try {
      const data = await api.packages.list()
      setPackages(data)
    } catch {
      message.error('加载题包列表失败')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchPackages() }, [fetchPackages])

  const handleUpload = async (file: File) => {
    const hide = message.loading('正在导入题包...', 0)
    try {
      await api.packages.import(file)
      message.success('导入成功')
      fetchPackages()
    } catch {
      message.error('导入失败')
    } finally {
      hide()
    }
    return false
  }

  const handleDelete = async (id: number) => {
    try {
      await api.packages.delete(id)
      message.success('已删除')
      fetchPackages()
    } catch {
      message.error('删除失败')
    }
  }

  return (
    <div style={{ height: '100%', overflow: 'auto', padding: 24 }}>
      <div style={{ maxWidth: 860, margin: '0 auto' }}>
        {/* Header */}
        <h2 style={{
          fontSize: 18,
          fontWeight: 700,
          color: 'var(--color-text-primary)',
          marginBottom: 20,
        }}>
          题包导入
        </h2>

        {/* Upload area */}
        <Dragger
          accept=".zip"
          showUploadList={false}
          beforeUpload={(file) => { handleUpload(file); return false }}
          style={{
            padding: '32px 16px',
            background: 'var(--color-bg-card)',
            border: '2px dashed var(--color-border-light)',
            borderRadius: 'var(--radius-lg)',
            marginBottom: 24,
          }}
        >
          <p style={{ fontSize: 36, marginBottom: 4 }}>
            <InboxOutlined style={{ color: 'var(--color-accent)' }} />
          </p>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 14 }}>
            点击或拖拽 <code style={{ color: 'var(--color-accent-light)', background: 'var(--color-accent-surface)', padding: '1px 6px', borderRadius: 4 }}>jyXXXXXX.zip</code> 文件到此处
          </p>
          <p style={{ color: 'var(--color-text-muted)', fontSize: 12, marginTop: 4 }}>
            支持标准教研试题包格式
          </p>
        </Dragger>

        {/* Package table */}
        <div style={{
          background: 'var(--color-bg-card)',
          borderRadius: 'var(--radius-lg)',
          border: '1px solid var(--color-border)',
          overflow: 'hidden',
        }}>
          <Table
            dataSource={packages}
            rowKey="id"
            loading={loading}
            pagination={false}
            size="middle"
            columns={[
              {
                title: '题包ID',
                dataIndex: 'source_id',
                render: (v: string) => (
                  <Tag style={{
                    fontFamily: 'monospace', fontSize: 11,
                    background: 'var(--color-bg-hover)', color: 'var(--color-text-secondary)',
                    border: '1px solid var(--color-border)',
                  }}>
                    {v}
                  </Tag>
                ),
              },
              {
                title: '学科',
                dataIndex: 'subject',
                render: (v: string) => v ?? '—',
              },
              {
                title: '题目数',
                dataIndex: 'total_units',
                render: (v: number) => <span style={{ fontWeight: 600 }}>{v}</span>,
              },
              {
                title: '导入时间',
                dataIndex: 'imported_at',
                render: (v: string) => (
                  <span style={{ color: 'var(--color-text-muted)', fontSize: 12 }}>
                    {new Date(v).toLocaleString('zh-CN')}
                  </span>
                ),
              },
              {
                title: '操作',
                key: 'actions',
                render: (_: unknown, record: Package) => (
                  <Space size={4}>
                    <Tooltip title="前往校对">
                      <Button type="link" size="small" icon={<RightOutlined />}
                        onClick={() => navigate(`/proofread/${record.id}`)} />
                    </Tooltip>
                    <Popconfirm title="确定要删除这个题包吗？" onConfirm={() => handleDelete(record.id)}>
                      <Button type="link" size="small" danger icon={<DeleteOutlined />} />
                    </Popconfirm>
                  </Space>
                ),
              },
            ]}
          />
        </div>
      </div>
    </div>
  )
}
