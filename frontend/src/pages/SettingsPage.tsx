import { useState, useEffect } from 'react'
import { Form, Input, Select, Button, Divider, message, Space, Tabs, InputNumber, Tag } from 'antd'
import {
  SaveOutlined,
  ExperimentOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  UndoOutlined,
  PictureOutlined,
  FileTextOutlined,
} from '@ant-design/icons'
import { api } from '@/api/client'
import type { AppSettings } from '@/api/client'

const DEFAULT_PROMPTS: Record<string, string> = {
  ai_prompt_round_1: `你是一位高中教研试题校对专家，正在进行【一校】。
一校的核心目标是检查 **实质性错误** ，包括：

1. 科学性错误：概念、定理、公式使用是否正确
2. 答案正确性：给定答案是否确实是正确答案
3. 解析逻辑：推导过程是否严密，是否存在跳步或逻辑漏洞
4. 题干歧义：是否存在多解、条件不足、表述不清等导致无法唯一作答的情况
5. 图文一致性：题目描述与配图是否一致（若有配图）

请重点关注内容正确性，排版和格式问题不在一校范围内。`,

  ai_prompt_round_2: `你是一位高中教研试题校对专家，正在进行【二校】。
二校的核心目标是检查 **录入错误和文字问题** ，包括：

1. 错别字：中文错别字、同音字混淆
2. 标点符号：中英文标点混用、缺失、多余
3. 数学符号：LaTeX 公式中的符号拼写错误、上下标遗漏
4. 选项编号：ABCD 标号是否连续、是否重复
5. 单位标注：物理量单位是否正确标注、是否遗漏
6. 数字准确：题目中的数值是否有明显的录入笔误

一校已检查过实质性错误，请不要重复一校的工作。`,

  ai_prompt_round_3: `你是一位高中教研试题校对专家，正在进行【三校（终审）】。
三校是最终审核，请以出版级别的严格标准进行全面检查：

1. 回顾性检查：综合一校和二校可能遗漏的任何问题
2. 整体通顺性：从学生视角阅读题目，检查表述是否流畅、易懂
3. 格式规范性：题号、选项、公式排版是否符合出版规范
4. 完整性：题干条件是否完整，解析步骤是否充分
5. 最终判定：对该题目的整体质量给出终审评价

请以极高标准严格审查，宁可多报不可漏报。`,
}

const ROUND_TABS = [
  { key: 'ai_prompt_round_1', label: '一校（实质性错误）' },
  { key: 'ai_prompt_round_2', label: '二校（录入错误）' },
  { key: 'ai_prompt_round_3', label: '三校（终审）' },
]

interface TestResult {
  success: boolean
  response: string
  latency_ms: number
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<AppSettings | null>(null)
  const [loading, setLoading] = useState(false)
  const [testingText, setTestingText] = useState(false)
  const [testingImage, setTestingImage] = useState(false)
  const [textResult, setTextResult] = useState<TestResult | null>(null)
  const [imageResult, setImageResult] = useState<TestResult | null>(null)
  const [form] = Form.useForm()

  useEffect(() => {
    api.settings.get().then(s => {
      setSettings(s)
      form.setFieldsValue(s)
    })
  }, [form])

  const handleSave = async () => {
    setLoading(true)
    try {
      const values = form.getFieldsValue()
      const updated = await api.settings.update(values)
      setSettings(updated)
      message.success('设置已保存')
    } catch {
      message.error('保存失败')
    } finally {
      setLoading(false)
    }
  }

  const handleTestText = async () => {
    setTestingText(true)
    setTextResult(null)
    try {
      await handleSave()
      const res = await api.settings.testText()
      setTextResult(res)
    } catch {
      setTextResult({ success: false, response: '请求失败', latency_ms: 0 })
    } finally {
      setTestingText(false)
    }
  }

  const handleTestImage = async () => {
    setTestingImage(true)
    setImageResult(null)
    try {
      await handleSave()
      const res = await api.settings.testImage()
      setImageResult(res)
    } catch {
      setImageResult({ success: false, response: '请求失败', latency_ms: 0 })
    } finally {
      setTestingImage(false)
    }
  }

  const handleResetPrompt = (field: string) => {
    form.setFieldValue(field, DEFAULT_PROMPTS[field])
    message.info('已恢复默认（请点击保存生效）')
  }

  const provider = Form.useWatch('ai_provider', form)

  const renderTestResult = (label: string, result: TestResult | null) => {
    if (!result) return null
    return (
      <div style={{
        marginTop: 8, padding: '8px 12px',
        borderRadius: 'var(--radius-sm)',
        background: result.success ? 'var(--color-success-surface)' : 'var(--color-error-surface)',
        color: result.success ? 'var(--color-success)' : 'var(--color-error)',
        fontSize: 12,
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
          {result.success ? <CheckCircleOutlined /> : <CloseCircleOutlined />}
          <strong>{label}</strong>
          <Tag style={{ fontSize: 10, borderRadius: 'var(--radius-pill)' }}>{result.latency_ms}ms</Tag>
        </div>
        <div style={{ opacity: 0.85, whiteSpace: 'pre-wrap', maxHeight: 80, overflow: 'auto' }}>
          {result.response}
        </div>
      </div>
    )
  }

  return (
    <div style={{ height: '100%', overflow: 'auto', padding: 24 }}>
      <div style={{ maxWidth: 700, margin: '0 auto' }}>
        <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 20, color: 'var(--color-text-primary)' }}>AI 校对设置</h2>

        <div style={{
          background: 'var(--color-bg-card)',
          border: '1px solid var(--color-border-light)',
          borderRadius: 'var(--radius-lg)',
          padding: '24px 28px',
          boxShadow: 'var(--shadow-sm)',
        }}>
          <Form form={form} layout="vertical" requiredMark={false}>
            {/* AI Provider */}
            <Form.Item name="ai_provider" label="AI 调用方式">
              <Select
                options={[
                  { value: 'dify', label: '🔧 Dify 工作流' },
                  { value: 'direct', label: '🤖 直接调大模型 (Claude / OpenAI)' },
                  { value: 'gemini', label: '✨ Google Gemini（官方 API）' },
                  { value: 'tal', label: '🏢 公司 API（TAL · 多模型可选）' },
                ]}
              />
            </Form.Item>

            {provider === 'dify' && (
              <>
                <Form.Item name="dify_base_url" label="Dify 服务地址">
                  <Input placeholder="https://your-dify-server.com/v1" />
                </Form.Item>
                <Form.Item name="dify_api_key" label="Dify API Key">
                  <Input.Password placeholder="app-xxxxxxxxxxxx" />
                </Form.Item>
              </>
            )}

            {provider === 'direct' && (
              <>
                <Form.Item name="openai_api_key" label="OpenAI API Key">
                  <Input.Password placeholder="sk-..." />
                </Form.Item>
                <Form.Item name="anthropic_api_key" label="Anthropic API Key">
                  <Input.Password placeholder="sk-ant-..." />
                </Form.Item>
              </>
            )}

            {provider === 'gemini' && (
              <>
                <Form.Item name="gemini_api_key" label="Gemini API Key">
                  <Input.Password placeholder="AIza..." />
                </Form.Item>
                <Form.Item name="gemini_model" label="模型">
                  <Select options={[
                    { value: 'gemini-3.1-pro-preview', label: 'Gemini 3.1 Pro Preview（推荐）' },
                    { value: 'gemini-2.5-flash-preview-05-20', label: 'Gemini 2.5 Flash（快速）' },
                  ]} />
                </Form.Item>
              </>
            )}

            {provider === 'tal' && (
              <>
                <Form.Item name="tal_api_key" label="TAL API Key">
                  <Input.Password placeholder="your-api-key" />
                </Form.Item>
                <Form.Item name="tal_model" label="模型">
                  <Select options={[
                    { value: 'gemini-3.1-pro', label: 'Gemini 3.1 Pro（推荐）' },
                    { value: 'gemini-3-flash', label: 'Gemini 3 Flash（快速）' },
                  ]} />
                </Form.Item>
                <Form.Item name="tal_reasoning_effort" label="推理深度 (Reasoning Effort)">
                  <Select options={[
                    { value: 'disabled', label: '🚫 关闭' },
                    { value: 'low', label: '💡 Low（快速）' },
                    { value: 'medium', label: '🧠 Medium（推荐）' },
                    { value: 'high', label: '🔬 High（深度推理）' },
                  ]} />
                </Form.Item>
              </>
            )}

            {/* Concurrency */}
            <Form.Item name="max_concurrent" label="AI 请求并发数">
              <InputNumber min={1} max={20} style={{ width: 120 }} />
            </Form.Item>

            <Divider style={{ margin: '16px 0', borderColor: 'var(--color-border-light)' }} />

            {/* Three-round prompts */}
            <div style={{ marginBottom: 8 }}>
              <span style={{ fontSize: 14, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                校对提示词（分校次配置）
              </span>
              <span style={{ fontSize: 11, color: 'var(--color-text-muted)', marginLeft: 8 }}>
                系统会自动在末尾追加结构化输出要求，无需手动添加
              </span>
            </div>

            <Tabs
              type="card"
              items={ROUND_TABS.map(tab => ({
                key: tab.key,
                label: tab.label,
                children: (
                  <div>
                    <Form.Item name={tab.key} style={{ margin: 0 }}>
                      <Input.TextArea
                        rows={10}
                        style={{
                          fontFamily: 'var(--font-mono)',
                          fontSize: 12.5,
                          lineHeight: 1.7,
                          background: 'var(--color-bg-input)',
                        }}
                      />
                    </Form.Item>
                    <Button
                      type="link"
                      size="small"
                      icon={<UndoOutlined />}
                      onClick={() => handleResetPrompt(tab.key)}
                      style={{ fontSize: 12, padding: '4px 0', marginTop: 4 }}
                    >
                      恢复此校次默认提示词
                    </Button>
                  </div>
                ),
              }))}
            />

            <Divider style={{ margin: '16px 0', borderColor: 'var(--color-border-light)' }} />

            <Space size={10} wrap>
              <Button
                type="primary"
                icon={<SaveOutlined />}
                onClick={handleSave}
                loading={loading}
                style={{ borderRadius: 'var(--radius-pill)' }}
              >
                保存设置
              </Button>
              <Button
                icon={<FileTextOutlined />}
                onClick={handleTestText}
                loading={testingText}
                style={{ borderRadius: 'var(--radius-pill)' }}
              >
                测试文本
              </Button>
              <Button
                icon={<PictureOutlined />}
                onClick={handleTestImage}
                loading={testingImage}
                style={{ borderRadius: 'var(--radius-pill)' }}
              >
                测试图片
              </Button>
            </Space>

            {renderTestResult('文本测试（复述检测）', textResult)}
            {renderTestResult('图片测试（番茄识别）', imageResult)}
          </Form>
        </div>

        {/* Help text */}
        <div style={{
          marginTop: 20, padding: '12px 16px',
          background: 'var(--color-accent-surface)',
          borderRadius: 'var(--radius-md)',
          fontSize: 12, color: 'var(--color-text-muted)', lineHeight: 1.8,
        }}>
          <strong style={{ color: 'var(--color-accent)' }}>💡 提示</strong><br />
          • <strong>Gemini</strong>：Google 官方 API，需 Google AI API Key<br />
          • <strong>TAL 公司 API</strong>：内部 AI 服务，支持多模型 + 推理深度控制<br />
          • <strong>测试文本</strong>：发一段文字让 AI 复述，验证基本连通性<br />
          • <strong>测试图片</strong>：发一张番茄图片让 AI 识别，验证多模态能力<br />
          • 每个校次的提示词独立配置，系统会自动追加结构化输出格式要求
        </div>
      </div>
    </div>
  )
}
