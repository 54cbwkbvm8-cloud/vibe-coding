import { isTauri } from '@tauri-apps/api/core'
import { getCurrentWindow } from '@tauri-apps/api/window'
import { AnimatePresence, motion, MotionConfig, useReducedMotion } from 'motion/react'
import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import tokens from '../../../app/src/ai_quiz_overlay/ui/design/tokens.json'
import './style.css'

type Theme = 'light' | 'dark' | 'system'
type Message = { id: number; author: 'user' | 'assistant'; body: string }
const themes: [Theme, string][] = [['light', '浅色'], ['dark', '深色'], ['system', '跟随系统']]
const demo: Message[] = [
  { id: 1, author: 'user', body: '怎样区分线程与进程？给我一个实用的判断方法。' },
  { id: 2, author: 'assistant', body: '### 先看它们是否共享内存\n\n进程通常拥有独立的地址空间，线程则共享所属进程的内存。\n\n- **需要隔离故障**，例如运行独立的桌宠，优先考虑进程。\n- **需要共享工作状态**，例如等待网络时保持界面响应，可以使用线程。\n\n记住一句话：进程管资源，线程负责执行。' },
]
const sampleChunks = ['### 示例回答\n\n', '这是离线模拟对话。', '可用它检查流式文本是否连续、停止按钮是否及时。\n\n', '`source: local fixture`']
const nativeWindow = isTauri() ? getCurrentWindow() : null
const Markdown = lazy(() => import('react-markdown'))
type ResizeDirection = Parameters<ReturnType<typeof getCurrentWindow>['startResizeDragging']>[0]
const resizeDirections: ResizeDirection[] = ['North', 'East', 'South', 'West', 'NorthEast', 'NorthWest', 'SouthEast', 'SouthWest']

type IconName = 'plus' | 'chat' | 'settings' | 'arrow' | 'stop' | 'minus' | 'close' | 'panel'
const paths: Record<IconName, string> = {
  plus: 'M12 5v14M5 12h14', chat: 'M20 11a7 7 0 0 1-7 7H6l2-3a7 7 0 1 1 12-4Z',
  settings: 'M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7ZM12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6l1.5 1.5m9.8 9.8 1.5 1.5m0-12.8-1.5 1.5m-9.8 9.8-1.5 1.5',
  arrow: 'M12 19V5M6 11l6-6 6 6', stop: 'M8 8h8v8H8z', minus: 'M5 12h14', close: 'm6 6 12 12M6 18 18 6',
  panel: 'M4 5h16v14H4zM9 5v14',
}
function Icon({ name }: { name: IconName }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}

function App() {
  const [theme, setTheme] = useState<Theme>(() => {
    const initial = new URLSearchParams(location.search).get('theme')
    return initial === 'light' || initial === 'dark' ? initial : 'system'
  })
  const [systemDark, setSystemDark] = useState(() => matchMedia('(prefers-color-scheme: dark)').matches)
  const [lessMotion, setLessMotion] = useState(false)
  const systemReduce = useReducedMotion()
  const [page, setPage] = useState<'chat' | 'settings'>('chat')
  const [messages, setMessages] = useState(demo)
  const [sidebar, setSidebar] = useState(true)
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [windowError, setWindowError] = useState('')
  const nextId = useRef(3)
  const timer = useRef<number | undefined>(undefined)
  const list = useRef<HTMLDivElement>(null)
  const editor = useRef<HTMLTextAreaElement>(null)
  const reduced = lessMotion || systemReduce
  const colorMode = theme === 'system' ? (systemDark ? 'dark' : 'light') : theme

  useEffect(() => {
    const media = matchMedia('(prefers-color-scheme: dark)')
    function sync() { setSystemDark(media.matches) }
    media.addEventListener('change', sync)
    return () => media.removeEventListener('change', sync)
  }, [])
  useEffect(() => {
    for (const [key, value] of Object.entries(tokens.color[colorMode])) {
      document.documentElement.style.setProperty(`--${key}`, value)
    }
    document.documentElement.style.setProperty('--radius', `${tokens.radius.base}px`)
    document.documentElement.dataset.theme = colorMode
    document.documentElement.dataset.reduceMotion = reduced ? 'yes' : 'no'
  }, [colorMode, reduced])
  useEffect(() => () => clearInterval(timer.current), [])
  useEffect(() => {
    if (busy && list.current) list.current.scrollTop = list.current.scrollHeight
  }, [messages, busy])

  function stop() {
    clearInterval(timer.current)
    setBusy(false)
  }

  function send(event: FormEvent) {
    event.preventDefault()
    if (busy || !draft.trim()) return
    const userId = nextId.current++
    const replyId = nextId.current++
    setMessages(current => [...current, { id: userId, author: 'user', body: draft.trim() }, { id: replyId, author: 'assistant', body: '' }])
    setDraft('')
    setBusy(true)
    let index = 0
    timer.current = window.setInterval(() => {
      const chunk = sampleChunks[index++]
      setMessages(current => current.map(message => message.id === replyId ? { ...message, body: message.body + chunk } : message))
      if (index === sampleChunks.length) stop()
    }, 180)
  }

  function newChat() {
    stop()
    setMessages([])
    setDraft('')
    setPage('chat')
    requestAnimationFrame(() => editor.current?.focus())
  }

  function runWindowAction(action: () => Promise<void>) {
    setWindowError('')
    void action().catch(() => setWindowError('当前窗口无法完成此操作。'))
  }

  return <MotionConfig reducedMotion={reduced ? 'always' : 'never'}>
    <div className="shell flex h-dvh flex-col overflow-hidden" data-native={nativeWindow ? 'yes' : undefined}>
      {nativeWindow && resizeDirections.map(direction => <div aria-hidden="true" key={direction} className={`resize resize-${direction.toLowerCase()}`}
        onPointerDown={event => { if (event.button === 0) runWindowAction(() => nativeWindow.startResizeDragging(direction)) }} />)}
      <header className="title flex shrink-0 items-center justify-between" data-tauri-drag-region>
        <div className="flex items-center gap-3"><button className="icon" aria-label="切换侧栏" aria-expanded={sidebar} onClick={() => setSidebar(!sidebar)}><Icon name="panel" /></button><strong data-tauri-drag-region>奶蛙的荣光</strong></div>
        {nativeWindow && <div className="flex gap-1"><button className="icon" aria-label="最小化" onClick={() => runWindowAction(() => nativeWindow.minimize())}><Icon name="minus" /></button><button className="icon" aria-label="关闭窗口" onClick={() => runWindowAction(() => nativeWindow.close())}><Icon name="close" /></button></div>}
      </header>
      {windowError && <p role="status" className="window-error">{windowError}</p>}
      <div className="workspace flex min-h-0 flex-1">
        {sidebar && <aside className="flex shrink-0 flex-col" aria-label="导航">
          <button className="nav control" onClick={newChat}><Icon name="plus" />新建对话</button>
          <button className="nav" aria-current={page === 'chat' ? 'page' : undefined} onClick={() => setPage('chat')}><Icon name="chat" /><span className="truncate">{messages.length ? '线程与进程' : '当前对话'}</span></button>
          <div className="mt-auto"><button className="nav" aria-current={page === 'settings' ? 'page' : undefined} onClick={() => setPage('settings')}><Icon name="settings" />设置</button></div>
        </aside>}
        <main className="min-w-0 flex-1" id="main">
          <AnimatePresence mode="wait" initial={false}>
          {page === 'chat' ? <motion.section key="chat" className="pane flex h-full flex-col" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: reduced ? 0 : 0.14 }}>
            <div className="conversation" ref={list} aria-label="对话内容">
              <div className="column flex flex-col gap-6">
                <div><h1>对话</h1><p className="muted">离线演示 · 回答来自合成数据</p></div>
                {messages.map(message => <article key={message.id} className={`message ${message.author}`} aria-label={message.author === 'assistant' ? '奶蛙助手' : '你'}>
                  {message.author === 'assistant' && <img src="./naiwa.png" width="34" height="34" alt="" />}
                  <div className="bubble">{message.author === 'assistant' ? <Suspense fallback={message.body || '正在生成…'}><Markdown skipHtml allowedElements={['p','h1','h2','h3','ul','ol','li','strong','em','pre','code','blockquote','hr']}>{message.body || '正在生成…'}</Markdown></Suspense> : message.body}</div>
                </article>)}
              </div>
            </div>
            <div className="composer-region"><form className="composer column flex items-end gap-2" onSubmit={send}>
              <textarea ref={editor} aria-label="输入你的问题" placeholder="输入你的问题" rows={2} maxLength={2000} value={draft}
                onChange={event => setDraft(event.target.value)} onKeyDown={event => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {
                  event.preventDefault()
                  event.currentTarget.form?.requestSubmit()
                }
              }} />
              {busy ? <button type="button" className="icon send" aria-label="停止生成" onClick={stop}><Icon name="stop" /></button>
                : <button className="icon send" aria-label="发送" disabled={!draft.trim()}><Icon name="arrow" /></button>}
            </form></div>
          </motion.section> : <motion.section key="settings" className="pane settings" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: reduced ? 0 : 0.14 }}>
            <div className="column"><h1>设置</h1><h2>外观</h2>
              <div className="setting"><div><strong>主题</strong><p className="muted">应用窗口与对话配色</p></div>
                <fieldset className="segment" aria-label="主题">{themes.map(([value, label]) => <label key={value}><input type="radio" name="theme" value={value} checked={theme === value} onChange={() => setTheme(value)} /><span>{label}</span></label>)}</fieldset>
              </div>
              <label className="setting"><div><strong>减少动画</strong><p className="muted">关闭页面过渡和按压缩放</p></div><input type="checkbox" className="switch" checked={lessMotion} onChange={event => setLessMotion(event.target.checked)} /></label>
            </div>
          </motion.section>}
          </AnimatePresence>
        </main>
      </div>
    </div>
  </MotionConfig>
}

createRoot(document.getElementById('root')!).render(<App />)
