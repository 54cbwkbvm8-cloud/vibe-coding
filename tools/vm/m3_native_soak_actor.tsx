import { useState } from 'react'

const outcomes = [
  ['answer', '正式 Provider 已接收网络回复。'],
  ['auth', 'DeepSeek 拒绝了 API Key，请检查设置。'],
  ['sse', 'DeepSeek 的流式回复无效或中断。'],
  ['limit', '请求太频繁，请稍后重试。'],
  ['answer', '正式 Provider 已接收网络回复。'],
  ['server', 'DeepSeek 服务暂时不可用，请稍后重试。'],
  ['timeout', '等待 DeepSeek 回复超时，请重试。'],
] as const
// The worker can take 8 s to handshake, 1 s to read the loopback API,
// and another second to exit. Allow 2 s for rendering under VM load.
const terminalBudget = 12_000
const interval = (ms: number) => new Promise<void>(resolve => setTimeout(resolve, ms))

async function observed(condition: () => boolean, stage: string, limit = 8000) {
  const deadline = performance.now() + limit
  while (!condition()) {
    if (performance.now() >= deadline) throw new Error(stage)
    await interval(35)
  }
}

function button(text: string) {
  const node = [...document.querySelectorAll('button')].find(candidate => !candidate.disabled &&
    (candidate.textContent?.trim() === text || candidate.getAttribute('aria-label') === text))
  if (!node) throw new Error('button')
  return node
}

async function exercise(update: (text: string) => void, setDraft: (text: string) => void, step: (name: string) => void) {
  button('设置').click()
  await observed(() => Boolean(document.querySelector('.settings-nav')), 'settings navigation')
  button('桌宠').click()
  await observed(() => Boolean(document.querySelector('.settings-main')?.textContent?.includes('启动桌宠')), 'pet page')
  button('启动桌宠').click()
  await observed(() => Boolean(document.querySelector('.settings-main')?.textContent?.includes('已验证身份 · 可见')), 'trusted pet', 30000)
  button('切换显隐').click()
  await observed(() => Boolean(document.querySelector('.settings-main')?.textContent?.includes('已验证身份 · 隐藏 · 收到可见性事件')), 'hidden pet', 15000)
  update('M3 桌宠已连接')
  const started = performance.now()
  let turns = 0
  let themes = 0
  while (performance.now()-started < 1_800_000 || turns < 30) {
    if (turns % 12 === 0) {
      step('设置与主题')
      button('设置').click()
      await observed(() => Boolean(document.querySelector('.settings-nav')), 'settings navigation')
      button('外观').click()
      await observed(() => Boolean(document.querySelector('[role=radiogroup]')), 'appearance category')
      const mode = themes % 2 ? 'light' : 'dark'
      button(mode === 'dark' ? '深色' : '浅色').click()
      await observed(() => document.documentElement.dataset.theme === mode, 'theme')
      themes++
    }
    step('清除旧会话')
    button('新建对话').click()
    await observed(() => Boolean(document.querySelector('.chat-pane textarea')) &&
      !document.querySelector('.chat-pane .message, .chat-pane .error-state'), 'clear')
    step('填写受控输入框')
    const [label, message] = outcomes[turns % outcomes.length]
    setDraft(`${label} M3-合成持续验收-${turns}`)
    await observed(() => Boolean(document.querySelector('button[aria-label="发送"]:not(:disabled)')), 'draft')
    step('发送并观察终态')
    button('发送').click()
    await observed(() => Boolean(document.querySelector('.chat-pane')?.textContent?.includes(message)) &&
      !document.querySelector('button[aria-label="停止生成"]'), 'terminal', terminalBudget)
    turns++
    await interval(6000)
  }
  update('M3 合成交互完成')
}

export default function NativeSoak({ setDraft }: { setDraft: (text: string) => void }) {
  const [status, setStatus] = useState('')
  const [step, setStep] = useState('桌宠握手')
  const [ambientInput, setAmbientInput] = useState(false)

  function begin() {
    setStatus('M3 合成交互进行中')
    const events = ['pointerdown', 'click', 'keydown']
    // Only the isolated test app is guarded. Its scripted DOM events are
    // untrusted by design. System input and the real user profile are untouched.
    const isolate = (event: Event) => {
      if (!event.isTrusted) return
      event.preventDefault()
      event.stopImmediatePropagation()
      setAmbientInput(true)
    }
    events.forEach(name => document.addEventListener(name, isolate, true))
    void exercise(setStatus, setDraft, setStep).catch(() => setStatus('M3 合成交互失败')).finally(() => {
      events.forEach(name => document.removeEventListener(name, isolate, true))
    })
  }

  return <div style={{ position: 'absolute', top: 0, left: '50%', width: 'max-content', zIndex: 300 }}>
    {status ? <output>{status}</output> : <button onClick={begin}>启动 M3 合成交互</button>}
    {status === 'M3 合成交互失败' && <span> · {step}</span>}
    {ambientInput && <span className="sr-only">M3 外部输入已隔离</span>}
  </div>
}
