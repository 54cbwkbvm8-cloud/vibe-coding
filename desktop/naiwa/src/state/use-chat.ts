import { startTransition, useEffect, useRef, useState } from 'react'
import { inputFits, native, safeMessage, streamAnswer, type AiStatus } from '../desktop/api'
import { contextFor, linearTurn, type Message, type MessageStatus } from './conversation'
import { createHistory, emptyWorkspace, type Session, type Summary, type Workspace } from './history'

type Active = { controller: AbortController; done: Promise<void> }
type Outcome = { status: MessageStatus; code?: string }
const previewModes = { mode: 'quiz' as const, model: '' }

export function useChat(initial: () => Message[], aiStatus: AiStatus | null, onFault: (error: string) => void) {
  const [backend] = useState(() => createHistory(initial()))
  const [workspace, setWorkspace] = useState<Workspace>(emptyWorkspace)
  const [messages, setMessages] = useState<Message[]>([])
  const [loading, setLoading] = useState(true)
  const [mutating, setMutating] = useState(false)
  const [activeReply, setActiveReply] = useState<number | null>(null)
  const [stopping, setStopping] = useState(false)
  const [notice, setNotice] = useState('')
  const [query, setQuery] = useState('')
  const [filtered, setFiltered] = useState<Summary[]>([])
  const current = useRef<Session | null>(null)
  const active = useRef<Active | null>(null)
  const locked = useRef(false)
  const nextRequest = useRef(0)

  function acceptWorkspace(value: Workspace) {
    current.current = value.active
    setWorkspace(value)
    setMessages(value.active?.messages ?? [])
  }

  function acceptSession(value: Session) {
    current.current = value
    setWorkspace(previous => ({ ...previous, active: value,
      sessions: previous.sessions.map(summary => summary.id === value.id ? { ...summary, title: value.title, updated_at: value.updated_at, revision: value.revision } : summary).sort((a, b) => b.updated_at - a.updated_at || b.id - a.id) }))
    setMessages(value.messages)
  }

  useEffect(() => {
    let cancelled = false
    void backend.open().then(value => { if (!cancelled) acceptWorkspace(value) })
      .catch(error => { if (!cancelled) setNotice(safeMessage(error)) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true; active.current?.controller.abort() }
  }, [backend])

  useEffect(() => {
    if (!query.trim()) return
    let cancelled = false
    void backend.search(query).then(items => { if (!cancelled) setFiltered(items) })
      .catch(error => { if (!cancelled) setNotice(safeMessage(error)) })
    return () => { cancelled = true }
  }, [backend, query, workspace.sessions])

  function stop() {
    if (!active.current) return
    setStopping(true)
    active.current.controller.abort()
  }

  async function change(action: () => Promise<void>, cancelActive = true) {
    if (locked.current) return false
    locked.current = true
    setMutating(true)
    setNotice('')
    try {
      if (cancelActive && active.current) {
        const pending = active.current
        stop()
        await pending.done
      }
      await action()
      return true
    } catch (error) {
      setNotice(safeMessage(error))
      return false
    } finally {
      locked.current = false
      setMutating(false)
    }
  }

  function newChat() {
    const { mode, model } = aiStatus ?? previewModes
    return change(async () => acceptWorkspace(await backend.create(mode, model)))
  }

  function select(id: number) {
    if (id === current.current?.id) return Promise.resolve(true)
    return change(async () => acceptSession(await backend.select(id)))
  }

  function rename(id: number, title: string) {
    // Rename updates only metadata and can safely retain the current stream.
    return change(async () => {
      const value = await backend.rename(id, title)
      const updated = value.sessions.find(item => item.id === id)
      if (updated && current.current?.id === id) {
        current.current = { ...current.current, title: updated.title }
      }
      setWorkspace(previous => ({ ...previous, sessions: value.sessions,
        active: updated && previous.active?.id === id ? { ...previous.active, title: updated.title } : previous.active }))
    }, false)
  }

  function remove(id: number) {
    return change(async () => acceptWorkspace(await backend.delete(id)))
  }

  function clearHistory() {
    return change(async () => acceptWorkspace(await backend.clear()))
  }

  function clearSavedHistory() {
    return change(async () => acceptWorkspace(await backend.clearSaved()))
  }

  function setPreferences(enabled: boolean, restoreLast: boolean) {
    return change(async () => acceptWorkspace(await backend.preferences(enabled, restoreLast)))
  }

  function clearMessages() {
    return change(async () => {
      const session = current.current
      if (session) acceptSession(await backend.put(session, []))
    })
  }

  function removeTurn(id: number) {
    return change(async () => {
      const session = current.current
      const turn = session && linearTurn(session.messages, id)
      if (session && turn) acceptSession(await backend.put(session, turn.prefix))
    })
  }

  function questionFor(id: number) {
    return current.current ? linearTurn(current.current.messages, id)?.question : undefined
  }

  function send(text: string, revision?: number, attachmentIds?: number[]) {
    if (locked.current || active.current || loading || !text.trim() || !inputFits(text)) return false
    const controller = new AbortController()
    const run = async () => {
      let session = current.current
      let timer: number | undefined
      let lastCheckpoint = 0
      let checkpoint = Promise.resolve()
      let answer = ''
      let expected = 0
      try {
        if (!session) {
          const { mode, model } = aiStatus ?? previewModes
          const created = await backend.create(mode, model)
          acceptWorkspace(created)
          session = created.active
        }
        if (!session) throw 'history_storage'
        const prefix = revision === undefined ? session.messages : linearTurn(session.messages, revision)?.prefix
        if (!prefix) throw 'history_missing'
        const id = ++nextRequest.current
        const userId = prefix.reduce((max, message) => Math.max(max, message.id), 0) + 1
        const replyId = userId + 1
        const user: Message = { id: userId, author: 'user', body: text, status: 'completed' }
        const chat = [...prefix, user]
        const snapshot = (status: MessageStatus): Message[] => [...chat, { id: replyId, author: 'assistant', body: answer, status, attachmentPrivate: Boolean(attachmentIds?.length) }]
        const sessionId = session.id
        let saved = await backend.put(session, snapshot('pending'))
        acceptSession(saved)
        setActiveReply(replyId)
        let terminal: Outcome = { status: 'cancelled' }
        if (!controller.signal.aborted) {
          if (native && workspace.enabled) {
            timer = window.setInterval(() => {
              if (lastCheckpoint === answer.length) return
              lastCheckpoint = answer.length
              const partial = snapshot('pending')
              checkpoint = checkpoint.then(async () => { saved = await backend.put(saved, partial) })
                .catch(error => setNotice(safeMessage(error)))
            }, 2000)
          }
          try {
            const result = await streamAnswer({ id, session: sessionId, text, history: contextFor(prefix), attachmentIds }, chunk => {
              if (chunk.id !== id || chunk.session !== sessionId || chunk.seq !== expected || controller.signal.aborted) return
              expected++
              answer += chunk.text
              const body = answer
              startTransition(() => setMessages(previous => active.current?.controller === controller
                ? previous.map(message => message.id === replyId ? { ...message, body } : message) : previous))
            }, controller.signal)
            terminal = { status: result.status === 'timed_out' ? 'failed' : result.status, code: 'code' in result ? result.code : undefined }
            if (result.status === 'completed') onFault('AI 服务就绪')
          } catch (error) {
            terminal = { status: controller.signal.aborted ? 'cancelled' : 'failed' }
            if (!controller.signal.aborted) {
              setNotice(safeMessage(error))
              if (error === 'exited') onFault('AI 服务已退出 · 下次发送时恢复')
            }
          }
        }
        if (controller.signal.aborted) terminal = { status: 'cancelled' }
        if (terminal.code) setNotice(safeMessage(terminal.code))
        if (timer !== undefined) window.clearInterval(timer)
        await checkpoint
        const finished = snapshot(terminal.status)
        setMessages(finished)
        const persisted = await backend.put(saved, finished)
        acceptSession({ ...persisted, messages: finished })
      } catch (error) {
        setNotice(safeMessage(error))
      } finally {
        if (timer !== undefined) window.clearInterval(timer)
        active.current = null
        setActiveReply(null)
        setStopping(false)
      }
    }
    setNotice('')
    // Register the request before any asynchronous database operation.
    active.current = { controller, done: Promise.resolve().then(run) }
    return true
  }

  return { messages, activeReply, busy: activeReply !== null || active.current !== null, stopping, loading, mutating, notice, setNotice,
    activeSession: workspace.active, sessions: query.trim() ? filtered : workspace.sessions,
    historyEnabled: workspace.enabled, restoreLast: workspace.restore_last, query, setQuery,
    send, stop, newChat, select, rename, remove, clearHistory, clearSavedHistory, setPreferences, clearMessages, removeTurn, questionFor }
}
