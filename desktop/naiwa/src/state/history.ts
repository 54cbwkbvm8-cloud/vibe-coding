import { invoke } from '@tauri-apps/api/core'
import { native } from '../desktop/api'
import type { Message, MessageStatus } from './conversation'

export type Mode = 'quiz' | 'global_assistant'
export type Summary = { id: number; title: string; model: string; mode: Mode; revision: number; created_at: number; updated_at: number }
export type Session = Summary & { messages: Message[] }
type StoredMessage = Omit<Message, 'status' | 'committed' | 'attachmentPrivate'> & { status: MessageStatus }
export type Workspace = { kind: 'workspace'; enabled: boolean; restore_last: boolean; sessions: Summary[]; active: Session | null }

type Action = { kind: 'open' | 'clear' | 'clear_saved' }
  | { kind: 'list'; query: string }
  | { kind: 'create'; mode: Mode; model: string }
  | { kind: 'open_session' | 'delete'; id: number }
  | { kind: 'rename'; id: number; title: string }
  | { kind: 'put'; id: number; revision: number; messages: StoredMessage[] }
  | { kind: 'preferences'; enabled: boolean; restore_last: boolean }
type Reply = Workspace | { kind: 'list'; sessions: Summary[] } | { kind: 'session'; value: Session }

const blank: Workspace = { kind: 'workspace', enabled: false, restore_last: true, sessions: [], active: null }

function browserWorkspace(initial: Message[]) {
  let id = 0
  let active: Session | null = null
  const sessions = new Map<number, Session>()
  const customTitles = new Set<number>()
  const create = (mode: Mode, model: string, messages: Message[] = []) => {
    active = { id: ++id, title: messages[0]?.body.split('\n')[0].slice(0, 32) || '新对话', mode, model,
      revision: 0, created_at: Date.now(), updated_at: Date.now(), messages }
    sessions.set(id, active)
  }
  if (initial.length) create('quiz', '', initial)
  const list = (query = '') => [...sessions.values()]
    .filter(item => !query || [item.title, ...item.messages.map(message => message.body)].some(text => text.toLocaleLowerCase().includes(query)))
    .sort((a, b) => b.updated_at - a.updated_at || b.id - a.id)
    .map(({ id, title, model, mode, revision, created_at, updated_at }) => ({ id, title, model, mode, revision, created_at, updated_at }))
  return async (action: Action): Promise<Reply> => {
    switch (action.kind) {
      case 'open': break
      case 'create': create(action.mode, action.model); break
      case 'open_session': {
        const value = sessions.get(action.id)
        if (!value) throw 'history_missing'
        active = value
        return { kind: 'session', value }
      }
      case 'list': return { kind: 'list', sessions: list(action.query.toLocaleLowerCase().trim()) }
      case 'put': {
        const previous = sessions.get(action.id)
        if (!previous || previous.revision !== action.revision) throw 'history_conflict'
        const title = customTitles.has(previous.id) ? previous.title : (action.messages.find(message => message.author === 'user')?.body.split('\n')[0].slice(0, 32) || '新对话')
        const value = { ...previous, title, revision: previous.revision + 1, messages: action.messages, updated_at: Date.now() }
        sessions.set(value.id, value)
        if (active?.id === value.id) active = value
        return { kind: 'session', value }
      }
      case 'rename': {
        const value = sessions.get(action.id)
        if (!value) throw 'history_missing'
        const renamed = { ...value, title: action.title }
        customTitles.add(value.id)
        sessions.set(value.id, renamed)
        if (active?.id === value.id) active = renamed
        break
      }
      case 'delete':
        sessions.delete(action.id)
        customTitles.delete(action.id)
        if (active?.id === action.id) active = null
        break
      case 'clear': sessions.clear(); customTitles.clear(); active = null; break
      case 'clear_saved':
      case 'preferences': throw 'history_storage'
    }
    return { ...blank, active, sessions: list() }
  }
}

export function createHistory(initial: Message[]) {
  const request = native ? (action: Action) => invoke<Reply>('chat_history', { action }) : browserWorkspace(initial)
  async function workspace(action: Action): Promise<Workspace> {
    const result = await request(action)
    if (result.kind !== 'workspace') throw 'history_storage'
    return result
  }
  async function session(action: Action): Promise<Session> {
    const result = await request(action)
    if (result.kind !== 'session') throw 'history_storage'
    return result.value
  }
  return {
    open: () => workspace({ kind: 'open' }),
    create: (mode: Mode, model: string) => workspace({ kind: 'create', mode, model }),
    select: (id: number) => session({ kind: 'open_session', id }),
    put: (chat: Session, messages: Message[]) => session({ kind: 'put', id: chat.id, revision: chat.revision,
      messages: messages.map(({ id, author, body, status, attachmentPrivate }) => attachmentPrivate
        ? { id, author, body: '附件分析内容仅在当次会话中显示。', status: 'interrupted' }
        : { id, author, body, status: status ?? 'completed' }) }),
    rename: (id: number, title: string) => workspace({ kind: 'rename', id, title }),
    delete: (id: number) => workspace({ kind: 'delete', id }),
    clear: () => workspace({ kind: 'clear' }),
    clearSaved: () => workspace({ kind: 'clear_saved' }),
    preferences: (enabled: boolean, restore_last: boolean) => workspace({ kind: 'preferences', enabled, restore_last }),
    async search(query: string) {
      const result = await request({ kind: 'list', query })
      if (result.kind !== 'list') throw 'history_storage'
      return result.sessions
    },
  }
}

export const emptyWorkspace = blank
