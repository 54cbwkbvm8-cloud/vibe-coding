import { lazy, Suspense, type FormEvent, type ReactNode, type Ref } from 'react'
import type { Message } from '../state/conversation'
import { Avatar, IconButton, Textarea } from './ui/controls'
import { Icon } from './icons'

const Markdown = lazy(() => import('react-markdown'))
const markdownElements = ['p', 'h1', 'h2', 'h3', 'ul', 'ol', 'li', 'strong', 'em', 'pre', 'code', 'blockquote', 'hr']

export function ChatBubble({ message }: { message: Message }) {
  return <article className={`message ${message.author}`} aria-label={message.author === 'assistant' ? '奶蛙助手' : '你'}>
    {message.author === 'assistant' && <Avatar />}
    <div className="bubble">
      {message.author === 'assistant' ? <Suspense fallback={message.body || '正在生成…'}>
        <Markdown skipHtml allowedElements={markdownElements}>{message.body || '正在生成…'}</Markdown>
      </Suspense> : message.body}
    </div>
  </article>
}

type ComposerProps = {
  draft: string
  busy: boolean
  stopping?: boolean
  invalid: boolean
  onDraft: (draft: string) => void
  onSend: (event: FormEvent) => void
  onStop: () => void
  onIntent?: () => void
  editor?: Ref<HTMLTextAreaElement>
  children?: ReactNode
}

export function Composer({ draft, busy, stopping, invalid, onDraft, onSend, onStop, onIntent, editor, children }: ComposerProps) {
  return <form className="composer column flex items-end gap-2" onSubmit={onSend}>
    <Textarea ref={editor} aria-label="输入你的问题" placeholder="输入你的问题" rows={2} maxLength={2000}
      aria-invalid={invalid} value={draft} onPointerDown={onIntent} onChange={event => onDraft(event.target.value)} onKeyDown={event => {
        if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing && event.keyCode !== 229) {
          event.preventDefault()
          event.currentTarget.form?.requestSubmit()
        }
      }} />
    {children}
    {busy || stopping ? <IconButton className="send" aria-label="停止生成" disabled={stopping} onClick={onStop}><Icon name="stop" /></IconButton>
      : <IconButton type="submit" className="send" aria-label="发送" disabled={!draft.trim() || invalid}><Icon name="arrow" /></IconButton>}
  </form>
}
