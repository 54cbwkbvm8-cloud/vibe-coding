import type { Chunk } from '../desktop/api'

export type Message = { id: number; author: 'user' | 'assistant'; body: string }
export type Exchange = { id: number; expected: number }
export type Conversation = { messages: Message[]; exchange: Exchange | null }

type Action =
  | { type: 'start'; userId: number; replyId: number; text: string }
  | { type: 'chunk'; chunk: Chunk }
  | { type: 'finish'; id: number }
  | { type: 'clear' }

export function conversation(current: Conversation, action: Action): Conversation {
  switch (action.type) {
    case 'start':
      return { messages: [...current.messages, { id: action.userId, author: 'user', body: action.text }, { id: action.replyId, author: 'assistant', body: '' }], exchange: { id: action.replyId, expected: 0 } }
    case 'chunk': {
      const { chunk } = action
      if (current.exchange?.id !== chunk.id || current.exchange.expected !== chunk.seq) return current
      return {
        messages: current.messages.map(message => message.id === chunk.id ? { ...message, body: message.body + chunk.text } : message),
        exchange: { id: chunk.id, expected: chunk.seq + 1 },
      }
    }
    case 'finish':
      if (current.exchange?.id !== action.id) return current
      return { messages: current.messages.filter(message => message.id !== action.id || message.body !== ''), exchange: null }
    case 'clear':
      return { messages: [], exchange: null }
  }
}
