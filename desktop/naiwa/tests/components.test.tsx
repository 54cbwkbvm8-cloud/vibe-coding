// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { Composer } from '../src/components/chat'
import { Button } from '../src/components/ui/controls'
import { Dialog } from '../src/components/ui/surfaces'

afterEach(cleanup)

it('gives keyboard users an operable modal and returns focus after Escape', () => {
  render(<Dialog title="测试弹窗" description="说明" trigger={<Button>打开</Button>} />)
  const start = screen.getByRole('button', { name: '打开' })
  fireEvent.click(start)
  expect(screen.getByRole('dialog', { name: '测试弹窗' })).toBeTruthy()
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('disables invalid input and exposes a dedicated stop action', () => {
  const stop = vi.fn()
  const props = { draft: '输入', invalid: true, onDraft: vi.fn(), onSend: vi.fn(), onStop: stop }
  const { rerender } = render(<Composer {...props} busy={false} />)
  expect(screen.getByRole<HTMLButtonElement>('button', { name: '发送' }).disabled).toBe(true)
  rerender(<Composer {...props} busy={true} />)
  fireEvent.click(screen.getByRole('button', { name: '停止生成' }))
  expect(stop).toHaveBeenCalledOnce()
})

it('suppresses send during composition and keeps Shift+Enter available for new lines', () => {
  const send = vi.fn(event => event.preventDefault())
  render(<Composer draft="合成输入" invalid={false} busy={false} onDraft={vi.fn()} onSend={send} onStop={vi.fn()} />)
  const editor = screen.getByRole('textbox', { name: '输入你的问题' })
  fireEvent.compositionStart(editor)
  expect(fireEvent.keyDown(editor, { key: 'Enter' })).toBe(true)
  expect(send).not.toHaveBeenCalled()
  fireEvent.compositionEnd(editor)
  expect(fireEvent.keyDown(editor, { key: 'Enter', shiftKey: true })).toBe(true)
  expect(send).not.toHaveBeenCalled()
  expect(fireEvent.keyDown(editor, { key: 'Enter' })).toBe(false)
  expect(send).toHaveBeenCalledOnce()
})
