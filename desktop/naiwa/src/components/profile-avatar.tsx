import { invoke } from '@tauri-apps/api/core'
import { Dialog } from 'radix-ui'
import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { native, safeMessage } from '../desktop/api'
import { Avatar, Button } from './ui/controls'
import './profile-avatar.css'

type Crop = { x: number; y: number; edge: number }
type Draft = { kind: 'draft'; token: string; width: number; height: number; preview: string }
type Reply = Draft | { kind: 'current'; image: string | null } | { kind: 'dismissed' }
type Request = { kind: 'load' | 'pick' | 'reset' }
  | { kind: 'save'; token: string; crop: Crop }
  | { kind: 'discard'; token: string }
type Position = { zoom: number; horizontal: number; vertical: number }

const defaultPosition: Position = { zoom: 100, horizontal: 50, vertical: 50 }
const imagePattern = /^data:image\/png;base64,[A-Za-z0-9+/]+={0,2}$/
const maxImageUrl = 3_200_000
const isPng = (value: unknown): value is string =>
  typeof value === 'string' && value.length <= maxImageUrl && imagePattern.test(value)
const avatarRequest = (request: Request) => invoke<Reply>('profile_avatar', { request })

function currentImage(reply: Reply): string | null {
  if (reply.kind !== 'current' || (reply.image !== null && !isPng(reply.image))) throw 'protocol'
  return reply.image
}

export async function loadProfileAvatar() {
  return native ? currentImage(await avatarRequest({ kind: 'load' })) : null
}

function cropFor(draft: Draft, position: Position): Crop {
  const edge = Math.max(1, Math.floor(Math.min(draft.width, draft.height) * 100 / position.zoom))
  return {
    edge,
    x: Math.round((draft.width - edge) * position.horizontal / 100),
    y: Math.round((draft.height - edge) * position.vertical / 100),
  }
}

function validDraft(reply: Reply): reply is Draft {
  return reply.kind === 'draft' && /^[A-Za-z0-9_-]{32}$/.test(reply.token)
    && [reply.width, reply.height].every(size => Number.isInteger(size) && size >= 1 && size <= 8192)
    && reply.width * reply.height <= 24_000_000 && isPng(reply.preview)
}

export function ProfileAvatar({ image, onChange }: { image: string | null; onChange: (value: string | null) => void }) {
  const [draft, setDraft] = useState<Draft | null>(null)
  const [pending, setPending] = useState(false)
  const [notice, setNotice] = useState('')
  const alive = useRef(false)
  const pendingToken = useRef<string | null>(null)
  const pickButton = useRef<HTMLButtonElement>(null)
  const restorePickFocus = useRef(false)

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
      if (pendingToken.current) void avatarRequest({ kind: 'discard', token: pendingToken.current }).catch(() => {})
    }
  }, [])

  useEffect(() => {
    if (!pending && restorePickFocus.current) {
      restorePickFocus.current = false
      pickButton.current?.focus()
    }
  }, [pending])

  async function choose() {
    setPending(true)
    setNotice('')
    try {
      const reply = await avatarRequest({ kind: 'pick' })
      if (reply.kind === 'dismissed') return
      if (!validDraft(reply)) throw 'protocol'
      if (!alive.current) {
        await avatarRequest({ kind: 'discard', token: reply.token })
        return
      }
      pendingToken.current = reply.token
      setDraft(reply)
    } catch (error) {
      if (alive.current) setNotice(error === 'bad_input' ? '图片无法打开或超出 20 MiB、8192 像素或 2400 万总像素限制。' : safeMessage(error))
    } finally {
      if (alive.current) setPending(false)
    }
  }

  async function dismiss() {
    if (!draft || pending) return
    pendingToken.current = null
    restorePickFocus.current = true
    setDraft(null)
    setNotice('')
    setPending(true)
    try {
      await avatarRequest({ kind: 'discard', token: draft.token })
    } catch (error) {
      if (alive.current) setNotice(safeMessage(error))
    } finally {
      if (alive.current) setPending(false)
    }
  }

  async function write(request: Extract<Request, { kind: 'save' }> | { kind: 'reset' }) {
    setPending(true)
    setNotice('')
    try {
      const saved = currentImage(await avatarRequest(request))
      pendingToken.current = null
      onChange(saved)
      if (alive.current) {
        if (request.kind === 'save') restorePickFocus.current = true
        setDraft(null)
        setNotice(saved ? '头像已保存。' : '已恢复默认头像。')
      }
    } catch (error) {
      if (alive.current) setNotice(error === 'bad_input' ? '裁剪无效或选图已过期，请重新选择。' : safeMessage(error))
    } finally {
      if (alive.current) setPending(false)
    }
  }

  return <div className="profile-avatar">
    {isPng(image) ? <span className="ui-avatar"><img src={image} alt="当前用户头像" /></span> : <Avatar user />}
    <Button ref={pickButton} disabled={!native || pending} onClick={() => void choose()}>选择图片</Button>
    <Button disabled={!native || pending} onClick={() => void write({ kind: 'reset' })}>恢复默认</Button>
    {notice && !draft && <p role="status" className="profile-avatar-status">{notice}</p>}
    <Dialog.Root open={draft !== null} onOpenChange={open => { if (!open) void dismiss() }}>
      {draft && <Dialog.Portal>
        <Dialog.Overlay className="ui-overlay" />
        <Dialog.Content className="ui-dialog profile-avatar-dialog"
          onCloseAutoFocus={event => event.preventDefault()}>
          <Dialog.Title>裁剪头像</Dialog.Title>
          <Dialog.Description>拖动图片或调整滑块，圆形区域会用作头像。</Dialog.Description>
          <CropEditor key={draft.token} draft={draft} pending={pending} notice={notice}
            onCancel={() => void dismiss()}
            onSave={crop => void write({ kind: 'save', token: draft.token, crop })} />
        </Dialog.Content>
      </Dialog.Portal>}
    </Dialog.Root>
  </div>
}

function CropEditor({ draft, pending, notice, onCancel, onSave }: {
  draft: Draft; pending: boolean; notice: string; onCancel: () => void; onSave: (crop: Crop) => void
}) {
  const [position, setPosition] = useState(defaultPosition)
  const pointer = useRef<{ id: number; x: number; y: number; start: Position } | null>(null)
  const crop = cropFor(draft, position)
  const spanX = draft.width - crop.edge
  const spanY = draft.height - crop.edge

  function dragStart(event: PointerEvent<HTMLDivElement>) {
    if (pending || event.button !== 0) return
    event.currentTarget.setPointerCapture(event.pointerId)
    pointer.current = { id: event.pointerId, x: event.clientX, y: event.clientY, start: position }
  }

  function dragMove(event: PointerEvent<HTMLDivElement>) {
    const drag = pointer.current
    if (!drag || drag.id !== event.pointerId) return
    const scale = crop.edge / event.currentTarget.getBoundingClientRect().width
    const clamp = (percent: number) => Math.max(0, Math.min(100, percent))
    setPosition(current => ({
      ...current,
      horizontal: spanX ? clamp(drag.start.horizontal - (event.clientX - drag.x) * scale * 100 / spanX) : current.horizontal,
      vertical: spanY ? clamp(drag.start.vertical - (event.clientY - drag.y) * scale * 100 / spanY) : current.vertical,
    }))
  }

  return <>
    <div className="profile-avatar-crop" onPointerDown={dragStart} onPointerMove={dragMove}
      onLostPointerCapture={() => { pointer.current = null }}>
      <img src={draft.preview} alt="" draggable={false} style={{
        width: `${draft.width / crop.edge * 100}%`,
        height: `${draft.height / crop.edge * 100}%`,
        top: `${-crop.y / crop.edge * 100}%`,
        left: `${-crop.x / crop.edge * 100}%`,
      }} />
      <span aria-hidden="true" />
    </div>
    <label className="profile-avatar-range">缩放
      <input type="range" min={100} max={400} value={position.zoom} disabled={pending}
        onChange={event => setPosition({ ...position, zoom: event.currentTarget.valueAsNumber })} />
      <span aria-hidden="true">{(position.zoom / 100).toFixed(2)}×</span>
    </label>
    <label className="profile-avatar-range">水平位置
      <input type="range" min={0} max={100} value={position.horizontal} disabled={pending || spanX === 0}
        onChange={event => setPosition({ ...position, horizontal: event.currentTarget.valueAsNumber })} />
    </label>
    <label className="profile-avatar-range">垂直位置
      <input type="range" min={0} max={100} value={position.vertical} disabled={pending || spanY === 0}
        onChange={event => setPosition({ ...position, vertical: event.currentTarget.valueAsNumber })} />
    </label>
    {notice && <p role="status" className="profile-avatar-status">{notice}</p>}
    <footer>
      <Button disabled={pending} onClick={onCancel}>取消</Button>
      <Button disabled={pending} variant="primary" onClick={() => onSave(crop)}>保存头像</Button>
    </footer>
  </>
}
