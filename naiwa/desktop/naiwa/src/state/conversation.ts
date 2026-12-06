import type { Chunk, HistoryItem } from '../desktop/api'

export type MessageStatus = 'pending' | 'completed' | 'cancelled' | 'failed' | 'interrupted'
export type Message = { id: number; author: 'user' | 'assistant'; body: string; committed?: boolean; status?: MessageStatus; attachmentPrivate?: boolean }
export type Exchange = { id: number; session: number; expected: number }
export type Conversation = { messages: Message[]; exchange: Exchange | null }

type Action =
  | { type: 'start'; userId: number; replyId: number; session: number; text: string }
  | { type: 'chunk'; chunk: Chunk }
  | { type: 'finish'; id: number; complete?: boolean }
  | { type: 'clear' }

export function conversation(current: Conversation, action: Action): Conversation {
  switch (action.type) {
    case 'start':
      return { messages: [...current.messages, { id: action.userId, author: 'user', body: action.text }, { id: action.replyId, author: 'assistant', body: '' }], exchange: { id: action.replyId, session: action.session, expected: 0 } }
    case 'chunk': {
      const { chunk } = action
      if (current.exchange?.id !== chunk.id || current.exchange.session !== chunk.session || current.exchange.expected !== chunk.seq) return current
      return {
        messages: current.messages.map(message => message.id === chunk.id ? { ...message, body: message.body + chunk.text } : message),
        exchange: { id: chunk.id, session: chunk.session, expected: chunk.seq + 1 },
      }
    }
    case 'finish': {
      if (current.exchange?.id !== action.id) return current
      const complete = action.complete && current.messages.some(message => message.id === action.id && message.body.trim())
      const messages = current.messages.filter(message => message.id !== action.id || message.body !== '')
      return {
        messages: complete ? messages.map(message => message.id === action.id || message.id === action.id - 1
          ? { ...message, committed: true }
          : message) : messages,
        exchange: null,
      }
    }
    case 'clear':
      return { messages: [], exchange: null }
  }
}

export function contextFor(messages: Message[]): HistoryItem[] {
  const selected: HistoryItem[] = []
  const utf8 = new TextEncoder()
  let bytes = 0
  for (let index = messages.length - 1; index > 0 && selected.length < 32; index--) {
    const assistant = messages[index]
    const user = messages[index - 1]
    if (assistant.author !== 'assistant' || user.author !== 'user' || assistant.attachmentPrivate) continue
    if (!(assistant.status === 'completed' || (assistant.committed && user.committed))) continue
    if (!user.body.trim() || !assistant.body.trim()) continue
    bytes += utf8.encode(user.body).length + utf8.encode(assistant.body).length
    if (bytes > 48 * 1024) break
    selected.unshift({ role: 'user', content: user.body }, { role: 'assistant', content: assistant.body })
    index--
  }
  return selected
}

export function linearTurn(messages: Message[], id: number) {
  const index = messages.findIndex(message => message.id === id)
  if (index === -1) return null
  const start = messages[index].author === 'assistant' ? index - 1 : index
  if (start < 0 || messages[start].author !== 'user') return null
  return { prefix: messages.slice(0, start), question: messages[start].body }
}
