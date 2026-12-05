import { getCurrentWindow } from '@tauri-apps/api/window'
import { AnimatePresence, motion, MotionConfig, useAnimationControls, useReducedMotion } from 'motion/react'
import { lazy, startTransition, Suspense, useEffect, useLayoutEffect, useReducer, useRef, useState, type FormEvent } from 'react'
import { ChatMessage, Composer, ScrollToBottom } from '../components/chat'
import { Icon } from '../components/icons'
import { Button } from '../components/ui/controls'
import { AppSidebar, MobileSidebar, WindowTitleBar } from '../components/layout'
import { ConnectionStatus, EmptyState, ErrorState } from '../components/ui/status'
import { syntheticConversation } from './sample'
import { getAiStatus, getWindowOptions, inputFits, native, safeMessage, streamAnswer, updateWindow, type AiStatus } from '../desktop/api'
import { initialAppearance, resolveTheme, saveAppearance, setDesignTokens, type Theme } from '../design/theme'
import { contextFor, conversation } from '../state/conversation'
import { Settings } from './settings'

const nativeWindow = native ? getCurrentWindow() : null
const galleryEnabled = import.meta.env.DEV || import.meta.env.VITE_M3_PREVIEW === '1'
const Gallery = galleryEnabled ? lazy(() => import('./gallery')) : null
const welcomePrompts = ['解释一个概念', '拆解一道题', '帮我梳理思路']
const compactQuery = '(max-width: 660px)'

function demoConversation() {
  if (!galleryEnabled) return []
  const count = Number(new URLSearchParams(location.search).get('messages') ?? (!native ? 2 : 0))
  return syntheticConversation(Number.isInteger(count) && count >= 0 ? Math.min(count, 300) : 0)
}

type ResizeDirection = Parameters<ReturnType<typeof getCurrentWindow>['startResizeDragging']>[0]
const resizeDirections: ResizeDirection[] = ['North', 'East', 'South', 'West', 'NorthEast', 'NorthWest', 'SouthEast', 'SouthWest']
type Page = 'chat' | 'settings' | 'gallery'

export function App() {
  const [theme, setTheme] = useState<Theme>(() => initialAppearance().theme)
  const [systemDark, setSystemDark] = useState(() => matchMedia('(prefers-color-scheme: dark)').matches)
  const [lessMotion, setLessMotion] = useState(() => initialAppearance().reduced)
  const systemReduce = useReducedMotion()
  const shellMotion = useAnimationControls()
  const isClosing = useRef(false)
  const [page, setPage] = useState<Page>('chat')
  const [{ messages, exchange }, dispatch] = useReducer(conversation, null, () => ({ messages: demoConversation(), exchange: null }))
  const [sidebar, setSidebar] = useState(true)
  const [drawer, setDrawer] = useState(false)
  const [narrow, setNarrow] = useState(() => matchMedia(compactQuery).matches)
  const [maximized, setMaximized] = useState(false)
  const [compacted, setCompacted] = useState(false)
  const [query, setQuery] = useState('')
  const [awayFromBottom, setAwayFromBottom] = useState(false)
  const [draft, setDraft] = useState('')
  const [notice, setNotice] = useState('')
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null)
  const [serviceLabel, setServiceLabel] = useState('正在检查 AI 服务…')
  const [stopping, setStopping] = useState(false)
  const nextId = useRef(messages.length + 1)
  const session = useRef(1)
  const active = useRef<{ id: number; controller: AbortController } | null>(null)
  const list = useRef<HTMLDivElement>(null)
  const followBottom = useRef(true)
  const sidebarToggle = useRef<HTMLButtonElement>(null)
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

  useLayoutEffect(() => { setDesignTokens(mode, reduced) }, [mode, reduced])
  useEffect(() => { saveAppearance(globalThis.localStorage, theme, lessMotion) }, [theme, lessMotion])
  useEffect(() => {
    const media = matchMedia(compactQuery)
    const sync = () => { setNarrow(media.matches); setDrawer(false) }
    media.addEventListener('change', sync)
    return () => media.removeEventListener('change', sync)
  }, [])
  useEffect(() => {
    if (!nativeWindow) return
    const window = nativeWindow
    let alive = true
    let ticket = 0
    function sync() {
      const current = ++ticket
      void Promise.all([window.isMaximized(), getWindowOptions()]).then(([isMaximized, options]) => {
        if (!alive || current !== ticket) return
        setMaximized(isMaximized)
        setCompacted(options.compact)
      }).catch(() => undefined)
    }
    sync()
    globalThis.addEventListener('resize', sync)
    return () => { alive = false; globalThis.removeEventListener('resize', sync) }
  }, [])
  useEffect(() => {
    if (!nativeWindow) return
    if (reduced) shellMotion.set({ opacity: 1, scale: 1 })
    else void shellMotion.start({ opacity: 1, scale: 1, transition: { duration: 0.14, ease: 'easeOut' } })
  }, [reduced, shellMotion])
  useEffect(() => () => active.current?.controller.abort(), [])
  useEffect(() => {
    const sync = () => { document.documentElement.dataset.inactive = document.hidden ? 'yes' : 'no' }
    sync()
    document.addEventListener('visibilitychange', sync)
    return () => document.removeEventListener('visibilitychange', sync)
  }, [])
  useLayoutEffect(() => {
    const scroller = list.current
    const content = scroller?.firstElementChild
    if (!scroller || !content || page !== 'chat') return
    let frame = 0
    const update = () => {
      if (frame) cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        if (followBottom.current) scroller.scrollTop = scroller.scrollHeight
      })
    }
    update()
    if (typeof ResizeObserver === 'undefined') return () => cancelAnimationFrame(frame)
    const observer = new ResizeObserver(update)
    observer.observe(content)
    observer.observe(scroller)
    return () => { cancelAnimationFrame(frame); observer.disconnect() }
  }, [page])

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
    followBottom.current = true
    setAwayFromBottom(false)
    const currentSession = session.current
    dispatch({ type: 'start', userId, replyId: id, session: currentSession, text })
    let complete = false
    void streamAnswer({ id, session: currentSession, text, history: contextFor(messages) }, chunk => {
      startTransition(() => dispatch({ type: 'chunk', chunk }))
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
      startTransition(() => dispatch({ type: 'finish', id, complete }))
    })
  }

  function newChat() {
    stop()
    session.current += 1
    followBottom.current = true
    setAwayFromBottom(false)
    setQuery('')
    setDrawer(false)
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

  function navigate(next: Page) {
    setDrawer(false)
    setPage(next)
  }

  function scrollToLatest() {
    followBottom.current = true
    setAwayFromBottom(false)
    const scroller = list.current
    if (scroller) scroller.scrollTop = scroller.scrollHeight
  }

  const topic = messages.find(message => message.author === 'user')?.body.split('\n')[0].slice(0, 48) || '当前对话'
  const modeLabel = aiStatus?.mode === 'quiz' ? '搜题模式' : '助手模式'
  const window = nativeWindow
  const navigation = <AppSidebar page={page} gallery={galleryEnabled} mode={modeLabel} topic={topic} query={query} onQuery={setQuery}
    onChat={() => navigate('chat')} onNewChat={newChat} onSettings={() => navigate('settings')} onGallery={() => navigate('gallery')}
    onCopy={() => { void navigator.clipboard?.writeText(topic).catch(() => setNotice('无法复制会话标题。')) }} />

  return <MotionConfig reducedMotion={reduced ? 'always' : 'never'}>
    <motion.div initial={window && !reduced ? { opacity: 0, scale: 0.98 } : false} animate={shellMotion} className="shell" data-native={window ? 'yes' : undefined}>
      {window && resizeDirections.map(direction => <div aria-hidden="true" key={direction} className={`resize resize-${direction.toLowerCase()}`}
        onPointerDown={event => { if (event.button === 0) runWindowAction(() => window.startResizeDragging(direction)) }} />)}
      <WindowTitleBar sidebar={narrow ? drawer : sidebar} onSidebar={() => narrow ? setDrawer(value => !value) : setSidebar(value => !value)}
        toggleRef={sidebarToggle} actions={window ? {
          maximize: () => runWindowAction(() => window.toggleMaximize()), minimize: () => runWindowAction(() => window.minimize()),
          close: () => runWindowAction(closeWindow),
          compact: () => runWindowAction(async () => {
            const options = await getWindowOptions()
            await updateWindow('compact', !options.compact)
          }),
          maximized, compacted,
        } : undefined} />
      <div className="workspace">
        {!narrow && <div className="sidebar-slot" data-open={sidebar} inert={!sidebar}>{navigation}</div>}
        {narrow && <MobileSidebar open={drawer} onClose={() => {
          setDrawer(false)
          requestAnimationFrame(() => sidebarToggle.current?.focus())
        }}>{navigation}</MobileSidebar>}
        <main className="app-main" id="main">
          <AnimatePresence mode="wait" initial={false}>
            <motion.section key={page} className={page === 'chat' ? 'pane chat-pane' : 'pane page-pane'}
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: reduced ? 0 : 0.14 }}>
              {page === 'chat' && <>
                <header className="chat-header"><div className="chat-header-inner">
                  <h1>{topic}</h1><ConnectionStatus state={busy ? 'busy' : 'idle'}>{native ? serviceLabel : '浏览器验证 · 合成答案'}</ConnectionStatus>
                </div></header>
                <div className="chat-body">
                  <div className="conversation" ref={list} aria-label="对话内容" role="region" tabIndex={0}
                    onScroll={event => {
                      const node = event.currentTarget
                      const atEnd = node.scrollHeight - node.scrollTop - node.clientHeight < 56
                      followBottom.current = atEnd
                      setAwayFromBottom(!atEnd)
                    }}>
                    <div className="column message-list" data-empty={!messages.length}>
                      {messages.length > 0 ? messages.map(message => <ChatMessage key={message.id} message={message} streaming={message.id === exchange?.id} />)
                        : <EmptyState title="今天想聊什么？"><div className="welcome-prompts">
                          {welcomePrompts.map(prompt => <Button key={prompt} onClick={() => { setDraft(prompt); editor.current?.focus() }}>{prompt}<Icon name="chevron" /></Button>)}
                        </div></EmptyState>}
                    </div>
                  </div>
                  {awayFromBottom && <ScrollToBottom onClick={scrollToLatest} />}
                </div>
                <div className="composer-region">
                  {(notice || invalid) && <div className="column"><ErrorState>{notice || '问题超过 2,000 字节，请缩短后发送。'}</ErrorState></div>}
                  <Composer draft={draft} busy={busy} stopping={stopping} invalid={invalid} onDraft={setDraft} onSend={send} onStop={stop} editor={editor}
                    model={aiStatus ? `${modeLabel} · ${aiStatus.model}` : modeLabel}
                    onIntent={native ? () => { void updateWindow('activate', true).then(() => editor.current?.focus()).catch(() => undefined) } : undefined} />
                </div>
              </>}
              {page === 'settings' && <Settings theme={theme} setTheme={setTheme} reduced={lessMotion} setReduced={setLessMotion} dark={mode === 'dark'} aiStatus={aiStatus}
                onKeySaved={() => {
                  setServiceLabel('AI 服务就绪')
                  void getAiStatus().then(setAiStatus).catch(error => setNotice(safeMessage(error)))
                }} />}
              {page === 'gallery' && Gallery && <Suspense fallback={<p className="muted">正在打开基础组件…</p>}><div className="gallery"><Gallery /></div></Suspense>}
            </motion.section>
          </AnimatePresence>
        </main>
      </div>
    </motion.div>
  </MotionConfig>
}
