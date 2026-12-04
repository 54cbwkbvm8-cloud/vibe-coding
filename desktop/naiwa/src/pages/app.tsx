import { getCurrentWindow } from '@tauri-apps/api/window'
import { AnimatePresence, motion, MotionConfig, useAnimationControls, useReducedMotion } from 'motion/react'
import { lazy, Suspense, useEffect, useReducer, useRef, useState, type FormEvent } from 'react'
import { ChatBubble, Composer } from '../components/chat'
import { Icon } from '../components/icons'
import { Button, IconButton } from '../components/ui/controls'
import { getAiStatus, inputFits, native, safeMessage, streamAnswer, updateWindow, type AiStatus } from '../desktop/api'
import { resolveTheme, setDesignTokens, type Theme } from '../design/theme'
import { contextFor, conversation, type Message } from '../state/conversation'
import { Settings } from './settings'

const sample: Message[] = [
  { id: 1, author: 'user', body: '怎样区分线程与进程？给我一个实用的判断方法。' },
  { id: 2, author: 'assistant', body: '### 先看它们是否共享内存\n\n进程通常拥有独立的地址空间，线程则共享所属进程的内存。\n\n- **需要隔离故障**，例如运行独立的桌宠，优先考虑进程。\n- **需要共享工作状态**，例如等待网络时保持界面响应，可以使用线程。\n\n记住一句话：进程管资源，线程负责执行。' },
]
const nativeWindow = native ? getCurrentWindow() : null
const Gallery = lazy(() => import('./gallery'))
type ResizeDirection = Parameters<ReturnType<typeof getCurrentWindow>['startResizeDragging']>[0]
const resizeDirections: ResizeDirection[] = ['North', 'East', 'South', 'West', 'NorthEast', 'NorthWest', 'SouthEast', 'SouthWest']
type Page = 'chat' | 'settings' | 'gallery'

export function App() {
  const [theme, setTheme] = useState<Theme>(() => {
    const initial = new URLSearchParams(location.search).get('theme')
    return initial === 'light' || initial === 'dark' ? initial : 'system'
  })
  const [systemDark, setSystemDark] = useState(() => matchMedia('(prefers-color-scheme: dark)').matches)
  const [lessMotion, setLessMotion] = useState(false)
  const systemReduce = useReducedMotion()
  const shellMotion = useAnimationControls()
  const isClosing = useRef(false)
  const [page, setPage] = useState<Page>('chat')
  const [{ messages, exchange }, dispatch] = useReducer(conversation, { messages: native ? [] : sample, exchange: null })
  const [sidebar, setSidebar] = useState(true)
  const [draft, setDraft] = useState('')
  const [notice, setNotice] = useState('')
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null)
  const [serviceLabel, setServiceLabel] = useState('正在检查 AI 服务…')
  const [stopping, setStopping] = useState(false)
  const nextId = useRef(3)
  const session = useRef(1)
  const active = useRef<{ id: number; controller: AbortController } | null>(null)
  const list = useRef<HTMLDivElement>(null)
  const editor = useRef<HTMLTextAreaElement>(null)
  const reduced = lessMotion || Boolean(systemReduce)
  const mode = resolveTheme(theme, systemDark)
  const busy = exchange !== null
  const invalid = !inputFits(draft)

  useEffect(() => {
    const media = matchMedia('(prefers-color-scheme: dark)')
    function sync() { setSystemDark(media.matches) }
    media.addEventListener('change', sync)
    return () => media.removeEventListener('change', sync)
  }, [])

  useEffect(() => { setDesignTokens(mode, reduced) }, [mode, reduced])
  useEffect(() => {
    if (!nativeWindow) return
    if (reduced) shellMotion.set({ opacity: 1, scale: 1 })
    else void shellMotion.start({ opacity: 1, scale: 1, transition: { duration: 0.14, ease: 'easeOut' } })
  }, [reduced, shellMotion])
  useEffect(() => () => active.current?.controller.abort(), [])
  useEffect(() => {
    if (busy && list.current) list.current.scrollTop = list.current.scrollHeight
  }, [messages, busy])

  useEffect(() => {
    if (!native) return
    let mounted = true
    void getAiStatus().then(status => {
      if (!mounted) return
      setAiStatus(status)
      setServiceLabel(status.credential === 'missing' ? 'AI 服务就绪 · 待配置 API Key' : 'AI 服务就绪')
    }).catch(error => { if (mounted) setServiceLabel(safeMessage(error)) })
    return () => { mounted = false }
  }, [])

  function stop() {
    const pending = active.current
    if (!pending) return
    pending.controller.abort()
    setStopping(true)
  }

  function send(event: FormEvent) {
    event.preventDefault()
    const text = draft.trim()
    if (active.current || !text || invalid) return
    const userId = nextId.current++
    const id = nextId.current++
    const controller = new AbortController()
    active.current = { id, controller }
    setDraft('')
    setNotice('')
    const currentSession = session.current
    dispatch({ type: 'start', userId, replyId: id, session: currentSession, text })
    let complete = false
    void streamAnswer({ id, session: currentSession, text, history: contextFor(messages) }, chunk => {
      dispatch({ type: 'chunk', chunk })
    }, controller.signal).then(result => {
      if (session.current !== currentSession || controller.signal.aborted) return
      if (result.status === 'completed') {
        complete = true
        setServiceLabel('AI 服务就绪')
      }
      if ('code' in result) setNotice(safeMessage(result.code))
    }).catch(error => {
      if (session.current !== currentSession || controller.signal.aborted) return
      setNotice(safeMessage(error))
      if (error === 'exited') setServiceLabel('AI 服务已退出 · 下次发送时恢复')
    }).finally(() => {
      if (active.current?.id !== id) return
      active.current = null
      setStopping(false)
      dispatch({ type: 'finish', id, complete })
    })
  }

  function newChat() {
    stop()
    session.current += 1
    dispatch({ type: 'clear' })
    setDraft('')
    setNotice('')
    setPage('chat')
    requestAnimationFrame(() => editor.current?.focus())
  }

  function runWindowAction(action: () => Promise<void>) {
    setNotice('')
    void action().catch(error => setNotice(safeMessage(error)))
  }

  async function closeWindow() {
    if (!nativeWindow || isClosing.current) return
    isClosing.current = true
    try {
      if (!reduced) await shellMotion.start({ opacity: 0, scale: 0.98, transition: { duration: 0.12, ease: 'easeIn' } })
      await nativeWindow.close()
    } finally {
      shellMotion.set({ opacity: 1, scale: 1 })
      isClosing.current = false
    }
  }

  return <MotionConfig reducedMotion={reduced ? 'always' : 'never'}>
    <motion.div initial={nativeWindow && !reduced ? { opacity: 0, scale: 0.98 } : false} animate={shellMotion} className="shell flex h-dvh flex-col overflow-hidden" data-native={nativeWindow ? 'yes' : undefined}>
      {nativeWindow && resizeDirections.map(direction => <div aria-hidden="true" key={direction} className={`resize resize-${direction.toLowerCase()}`}
        onPointerDown={event => { if (event.button === 0) runWindowAction(() => nativeWindow.startResizeDragging(direction)) }} />)}
      <header className="title flex shrink-0 items-center justify-between" data-tauri-drag-region>
        <div className="flex items-center gap-3"><IconButton aria-label="切换侧栏" aria-expanded={sidebar} onClick={() => setSidebar(!sidebar)}><Icon name="panel" /></IconButton>
          <strong data-tauri-drag-region>奶蛙的荣光</strong></div>
        {nativeWindow && <div className="flex gap-1"><IconButton aria-label="最小化" onClick={() => runWindowAction(() => nativeWindow.minimize())}><Icon name="minus" /></IconButton>
          <IconButton aria-label="最大化或还原" onClick={() => runWindowAction(() => nativeWindow.toggleMaximize())}><Icon name="maximize" /></IconButton>
          <IconButton aria-label="关闭窗口" onClick={() => runWindowAction(closeWindow)}><Icon name="close" /></IconButton></div>}
      </header>
      {notice && <p role="status" className="window-error">{notice}</p>}
      <div className="workspace flex min-h-0 flex-1">
        {sidebar && <aside className="flex shrink-0 flex-col" aria-label="导航">
          <Button className="nav" onClick={newChat}><Icon name="plus" />新建对话</Button>
          <Button variant="ghost" className="nav" aria-current={page === 'chat' ? 'page' : undefined} onClick={() => setPage('chat')}><Icon name="chat" /><span className="truncate">当前对话</span></Button>
          <div className="mt-auto flex flex-col gap-1">
            <Button variant="ghost" className="nav" aria-current={page === 'gallery' ? 'page' : undefined} onClick={() => setPage('gallery')}><Icon name="gallery" />基础组件</Button>
            <Button variant="ghost" className="nav" aria-current={page === 'settings' ? 'page' : undefined} onClick={() => setPage('settings')}><Icon name="settings" />设置</Button>
          </div>
        </aside>}
        <main className="min-w-0 flex-1" id="main">
          <AnimatePresence mode="wait" initial={false}>
            <motion.section key={page} className={page === 'chat' ? 'pane flex h-full flex-col' : 'pane settings h-full'}
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: reduced ? 0 : 0.14 }}>
              {page === 'chat' && <>
                <div className="conversation" ref={list} aria-label="对话内容">
                  <div className="column flex flex-col gap-6">
                    <div><h1>对话</h1><p className="muted">{native ? serviceLabel : '浏览器验证 · 合成答案'}</p></div>
                    {messages.map(message => <ChatBubble key={message.id} message={message} />)}
                  </div>
                </div>
                <div className="composer-region">
                  {invalid && <p role="status" className="muted column">问题超过 2,000 字节，请缩短后发送。</p>}
                  <Composer draft={draft} busy={busy} stopping={stopping} invalid={invalid} onDraft={setDraft} onSend={send} onStop={stop} editor={editor}
                    onIntent={native ? () => { void updateWindow('activate', true).then(() => editor.current?.focus()).catch(() => undefined) } : undefined} />
                </div>
              </>}
              {page === 'settings' && <Settings theme={theme} setTheme={setTheme} reduced={lessMotion} setReduced={setLessMotion} dark={mode === 'dark'} aiStatus={aiStatus}
                onKeySaved={() => {
                  setServiceLabel('AI 服务就绪')
                  void getAiStatus().then(setAiStatus).catch(error => setNotice(safeMessage(error)))
                }} />}
              {page === 'gallery' && <Suspense fallback={<p className="muted">正在打开基础组件…</p>}><Gallery /></Suspense>}
            </motion.section>
          </AnimatePresence>
        </main>
      </div>
    </motion.div>
  </MotionConfig>
}
