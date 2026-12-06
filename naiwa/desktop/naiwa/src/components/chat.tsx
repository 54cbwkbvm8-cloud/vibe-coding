import { lazy, memo, Suspense, useLayoutEffect, useRef, type FormEvent, type ReactNode, type Ref } from 'react'
import type { Message } from '../state/conversation'
import { Avatar, IconButton, Textarea } from './ui/controls'
import { LoadingIndicator } from './ui/status'
import { Tooltip } from './ui/surfaces'
import { Icon, type IconName } from './icons'

const Markdown = lazy(() => import('./markdown'))
const CopyAction = lazy(() => import('./markdown').then(module => ({ default: module.CopyAction })))

type Actions = { edit?: () => void; regenerate?: () => void; remove?: () => void }

export function MessageActions({ text, edit, regenerate, remove }: { text: string } & Actions) {
  return <div className="message-actions">
    {text && <Suspense><CopyAction label="复制消息" text={text} /></Suspense>}
    {edit && <IconButton aria-label="编辑消息" onClick={edit}><Icon name="edit" /></IconButton>}
    {regenerate && <IconButton aria-label="重新生成或重试" onClick={regenerate}><Icon name="retry" /></IconButton>}
    {remove && <IconButton aria-label="删除消息" onClick={remove}><Icon name="close" /></IconButton>}
  </div>
}

export const UserMessage = memo(function UserMessage({ message, actions, avatar }: { message: Message; actions?: Actions; avatar?: string | null }) {
  return <article className="message user" aria-label="你">
    {avatar && <Avatar user src={avatar} />}<div className="user-content"><div className="bubble">{message.body}</div><MessageActions text={message.body} {...actions} /></div>
  </article>
})

export function ThinkingIndicator() {
  return <LoadingIndicator label="正在思考…" />
}

export function StreamingIndicator() {
  return <span className="streaming-indicator" role="status">正在生成<span aria-hidden="true">…</span></span>
}

export const AssistantMessage = memo(function AssistantMessage({ message, streaming, actions }: { message: Message; streaming: boolean; actions?: Actions }) {
  return <article className="message assistant" aria-label="奶蛙助手">
    <Avatar /><div className="answer">
      <div className="message-byline"><strong>奶蛙助手</strong>{streaming && message.body && <StreamingIndicator />}</div>
      <div className="bubble">
        {message.body ? <Suspense fallback={<div className="message-fallback">{message.body}</div>}><Markdown text={message.body} /></Suspense> : streaming ? <ThinkingIndicator /> : null}
      </div>
      {!streaming && message.status && message.status !== 'completed' && <p className="muted">
        {message.status === 'cancelled' ? '已停止生成' : message.status === 'failed' ? '回答未完成' : '生成中断'}
      </p>}
      {!streaming && <MessageActions text={message.body} {...actions} />}
    </div>
  </article>
})

export const ChatMessage = memo(function ChatMessage({ message, streaming = false, userAvatar, onEdit, onRegenerate, onRemove }: { message: Message; streaming?: boolean; userAvatar?: string | null; onEdit?: (id: number) => void; onRegenerate?: (id: number) => void; onRemove?: (id: number) => void }) {
  const remove = onRemove && (() => onRemove(message.id))
  return message.author === 'assistant'
    ? <AssistantMessage message={message} streaming={streaming} actions={{ remove, regenerate: onRegenerate && (() => onRegenerate(message.id)) }} />
    : <UserMessage message={message} avatar={userAvatar} actions={{ remove, edit: onEdit && (() => onEdit(message.id)) }} />
})

export const ChatBubble = ChatMessage

export function AttachmentChip({ name, error, onRemove, onDetails, detail }: { name: string; error?: boolean; onRemove?: () => void; onDetails?: () => void; detail?: string }) {
  return <div className="attachment-chip" data-error={error || undefined}><Icon name={error ? 'warning' : 'paperclip'} />
    {onDetails ? <button className="attachment-name" title={name} type="button" onClick={onDetails}>{name}</button> : <span title={name}>{name}</span>}
    {error ? <strong>{detail ?? '解析失败'}</strong> : detail && <small>{detail}</small>}
    {onRemove && <IconButton aria-label={`移除 ${name}`} onClick={onRemove}><Icon name="close" /></IconButton>}
  </div>
}

export function ScreenshotPreview({ src, onRemove }: { src: string; onRemove?: () => void }) {
  return <figure className="screenshot-preview"><img src={src} alt="待发送的截图" />
    {onRemove && <IconButton aria-label="移除截图" onClick={onRemove}><Icon name="close" /></IconButton>}
  </figure>
}

export function StopGeneratingButton({ onStop, stopping }: { onStop: () => void; stopping?: boolean }) {
  return <IconButton className="send" variant="primary" aria-label="停止生成" disabled={stopping} onClick={onStop}><Icon name="stop" /></IconButton>
}

export function ScrollToBottom({ onClick }: { onClick: () => void }) {
  return <Tooltip text="回到底部"><IconButton className="scroll-bottom" variant="soft" aria-label="回到底部" onClick={onClick}><Icon name="down" /></IconButton></Tooltip>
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
  onAttachments?: () => void
  hasAttachments?: boolean
  editor?: Ref<HTMLTextAreaElement>
  children?: ReactNode
  model?: string
}

function PendingTool({ label, icon }: { label: string; icon: IconName }) {
  return <Tooltip text={`${label} · 尚未接入`}><span className="composer-tool" tabIndex={0} aria-label={`${label}，尚未接入`} role="button" aria-disabled="true"><Icon name={icon} /></span></Tooltip>
}

export function Composer({ draft, busy, stopping, invalid, onDraft, onSend, onStop, onIntent, onAttachments, hasAttachments, editor, children, model }: ComposerProps) {
  const form = useRef<HTMLFormElement>(null)
  const composing = useRef(false)
  useLayoutEffect(() => {
    const input = form.current?.querySelector('textarea')
    if (!input) return
    const measure = () => {
      input.style.blockSize = '0px'
      const height = Math.max(36, input.scrollHeight)
      input.style.blockSize = `${height}px`
      input.style.overflowY = input.clientHeight < height ? 'auto' : 'hidden'
    }
    measure()
    if (typeof ResizeObserver === 'undefined' || !input.parentElement) return
    let width = input.clientWidth
    const observer = new ResizeObserver(() => {
      if (width === input.clientWidth) return
      width = input.clientWidth
      measure()
    })
    observer.observe(input.parentElement)
    return () => observer.disconnect()
  }, [draft])

  return <form ref={form} className="composer column" onSubmit={onSend}>
    {children && <div className="composer-extras">{children}</div>}
    <Textarea ref={editor} aria-label="输入你的问题" placeholder="输入你的问题" rows={1} maxLength={2000} aria-invalid={invalid}
      value={draft} onPointerDown={onIntent} onChange={event => onDraft(event.target.value)} onCompositionStart={() => { composing.current = true }}
      onCompositionEnd={() => { composing.current = false }} onKeyDown={event => {
        if (event.key !== 'Enter' || event.shiftKey || composing.current || event.nativeEvent.isComposing || event.keyCode === 229) return
        event.preventDefault()
        if (!busy && !stopping && !invalid && (draft.trim() || hasAttachments)) event.currentTarget.form?.requestSubmit()
      }} />
    <div className="composer-toolbar">
      <div className="composer-tools">
        {onAttachments ? <Tooltip text="添加附件"><IconButton type="button" aria-label="添加附件" disabled={busy} onClick={onAttachments}><Icon name="paperclip" /></IconButton></Tooltip>
          : <PendingTool label="附件" icon="paperclip" />}<PendingTool label="截图" icon="capture" /><PendingTool label="语音" icon="mic" />
        {model && <span className="composer-model" title={model}>{model}</span>}
      </div>
      {busy || stopping ? <StopGeneratingButton stopping={stopping} onStop={onStop} />
        : <IconButton type="submit" variant="primary" className="send" aria-label="发送" disabled={(!draft.trim() && !hasAttachments) || invalid}><Icon name="arrow" /></IconButton>}
    </div>
  </form>
}
