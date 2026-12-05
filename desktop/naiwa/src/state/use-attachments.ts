import { useEffect, useRef, useState } from 'react'
import { manageAttachments, safeMessage, type Attachment } from '../desktop/api'

export function describeAttachment(item: Attachment) {
  if (item.state === 'queued' || item.state === 'parsing') return '正在解析'
  if (item.state === 'ok') {
    if (item.kind === 'image') return '仅发送图片文件信息'
    return item.truncated ? '就绪，已截断' : '已就绪'
  }
  if (item.state === 'timeout') return '解析超时'
  if (item.state === 'memory') return '超过内存限制'
  if (item.state === 'cancelled') return '已取消'
  switch (item.reason) {
    case 'sensitive_file': return '敏感文件已拒绝'
    case 'unsupported_type': return '格式不支持'
    case 'file_too_large': return '超过 20 MiB'
    case 'empty_file': return '文件为空'
    case 'invalid_path': return '文件路径已拒绝'
    default: return '解析失败'
  }
}

export function canRetryAttachment(item: Attachment) {
  return item.state === 'timeout' || item.state === 'crashed' || item.reason === 'parse_failed'
}

export function useAttachments(notify: (message: string) => void) {
  const [items, setItems] = useState<Attachment[]>([])
  const [detailId, setDetailId] = useState<number | null>(null)
  const [confirmation, setConfirmation] = useState(false)
  const running = useRef(false)
  const generation = useRef(0)
  const approving = useRef(false)

  useEffect(() => {
    const item = items.find(value => value.state === 'queued')
    if (running.current || !item) return
    const ticket = generation.current
    running.current = true
    setItems(current => current.map(value => value.id === item.id ? { ...value, state: 'parsing' } : value))
    void manageAttachments({ kind: 'parse', id: item.id })
      .then(values => { if (ticket === generation.current) setItems(values) })
      .catch(error => {
        if (ticket === generation.current) {
          notify(safeMessage(error))
          setItems(current => current.map(value => value.id === item.id ? { ...value, state: 'error' } : value))
        }
      }).finally(() => {
        running.current = false
        // Also wake a queue replenished while the previous parser was cancelled.
        setItems(current => [...current])
      })
  }, [items, notify])

  async function choose() {
    const ticket = generation.current
    try {
      const values = await manageAttachments({ kind: 'choose' })
      if (ticket === generation.current) setItems(values)
    } catch (error) { if (ticket === generation.current) notify(safeMessage(error)) }
  }

  async function remove(id: number) {
    const ticket = generation.current
    try {
      const values = await manageAttachments({ kind: 'remove', id })
      if (ticket === generation.current) {
        setItems(values)
        setDetailId(null)
      }
    } catch (error) { if (ticket === generation.current) notify(safeMessage(error)) }
  }

  async function retry(id: number) {
    const ticket = generation.current
    try {
      const values = await manageAttachments({ kind: 'retry', id })
      if (ticket === generation.current) setItems(values)
    } catch (error) { if (ticket === generation.current) notify(safeMessage(error)) }
  }

  async function clear() {
    generation.current++
    setItems([])
    setDetailId(null)
    setConfirmation(false)
    try { await manageAttachments({ kind: 'clear' }) }
    catch (error) { notify(safeMessage(error)) }
  }

  async function approve(submit: (ids: number[]) => boolean) {
    const ids = items.filter(item => item.state === 'ok').map(item => item.id)
    if (!ids.length || approving.current) return
    const ticket = generation.current
    approving.current = true
    try {
      await manageAttachments({ kind: 'authorize', ids })
      if (ticket === generation.current && submit(ids)) {
        generation.current++
        setConfirmation(false)
        setDetailId(null)
        // The Rust start command consumes these exact authorized items.
        setItems(current => current.filter(item => !ids.includes(item.id)))
      }
    } catch (error) { if (ticket === generation.current) notify(safeMessage(error)) }
    finally { approving.current = false }
  }

  return { items, detail: items.find(item => item.id === detailId), setDetailId, choose, remove, retry, clear, approve,
    confirmation, setConfirmation, parsing: items.some(item => item.state === 'queued' || item.state === 'parsing') }
}
