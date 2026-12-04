import { describe, expect, it } from 'vitest'
import { contextFor, conversation, type Conversation } from '../src/state/conversation'
import { inputFits } from '../src/desktop/api'

const initial: Conversation = { messages: [], exchange: null }
const start = (current: Conversation, replyId: number) => conversation(current, { type: 'start', userId: replyId - 1, replyId, session: 1, text: '合成问题' })
const receive = (current: Conversation, id: number, seq: number, text = '回答🐸') => conversation(current, { type: 'chunk', chunk: { id, session: 1, seq, text } })

describe('聊天流式状态', () => {
  it('按序累积 Unicode 分片', () => {
    const first = receive(start(initial, 2), 2, 0)
    expect(receive(first, 2, 1, '完成').messages[1]?.body).toBe('回答🐸完成')
  })
  it('拒绝重复、乱序和其他请求的数据', () => {
    const state = receive(start(initial, 2), 2, 0)
    expect(receive(state, 2, 0)).toBe(state)
    expect(receive(state, 2, 5)).toBe(state)
    expect(receive(state, 9, 1)).toBe(state)
  })
  it('清空后旧分片和旧结束消息不会清理新请求', () => {
    const state = start(conversation(start(initial, 2), { type: 'clear' }), 4)
    expect(receive(state, 2, 0)).toBe(state)
    expect(conversation(state, { type: 'finish', id: 2 })).toBe(state)
  })
  it('停止后保留部分结果，但不保留空白的回复气泡', () => {
    const pending = start(initial, 2)
    expect(conversation(pending, { type: 'finish', id: 2 }).messages).toHaveLength(1)
    const partial = receive(pending, 2, 0)
    expect(conversation(partial, { type: 'finish', id: 2 }).messages).toHaveLength(2)
  })
  it('只把完成的完整对话轮次作为下一次请求的上下文', () => {
    const first = conversation(receive(start(initial, 2), 2, 0), { type: 'finish', id: 2, complete: true })
    const second = conversation(receive(start(first, 4), 4, 0, '已取消的内容'), { type: 'finish', id: 4 })
    expect(contextFor(second.messages)).toEqual([{ role: 'user', content: '合成问题' }, { role: 'assistant', content: '回答🐸' }])
  })
  it('同一请求编号也拒绝其他会话分片', () => {
    const state = start(initial, 4)
    expect(conversation(state, { type: 'chunk', chunk: { id: 4, session: 3, seq: 0, text: '迟到数据' } })).toBe(state)
  })
  it('以 UTF-8 字节为准限制输入', () => {
    expect(inputFits('蛙'.repeat(666))).toBe(true)
    expect(inputFits('蛙'.repeat(667))).toBe(false)
  })
})
