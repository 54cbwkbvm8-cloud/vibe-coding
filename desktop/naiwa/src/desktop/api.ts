import { Channel, invoke, isTauri } from '@tauri-apps/api/core'

export const native = isTauri()
export const maxInputBytes = 2000
export type Chunk = { id: number; seq: number; text: string }
export type WindowAction = 'topmost' | 'passive' | 'compact' | 'activate' | 'shortcut'
export type PetAction = 'start' | 'status' | 'toggle' | 'bubble' | 'stop'
export type PetStatus = { trusted: boolean; visible: boolean | null; state: string | null; visibility_event: boolean }

export const inputFits = (text: string) => new TextEncoder().encode(text.trim()).length <= maxInputBytes

const browserChunks = ['### 浏览器离线演示\n\n', '这段示例来自浏览器测试。', '\n\n`source: browser fixture`']

export async function streamFixture(id: number, text: string, onChunk: (chunk: Chunk) => void, signal: AbortSignal) {
  if (!native) {
    for (const [seq, text] of browserChunks.entries()) {
      await new Promise(resolve => window.setTimeout(resolve, 130))
      if (signal.aborted) return
      onChunk({ id, seq, text })
    }
    return
  }
  const output = new Channel<Chunk>()
  output.onmessage = chunk => { if (!signal.aborted) onChunk(chunk) }
  const cancel = () => { void invoke('fixture_cancel', { id }).catch(() => undefined) }
  if (signal.aborted) return
  signal.addEventListener('abort', cancel, { once: true })
  try {
    await invoke('fixture_stream', { id, text, output })
  } finally {
    signal.removeEventListener('abort', cancel)
  }
}

export function updateWindow(operation: WindowAction, enabled: boolean) {
  return invoke<void>('window_policy', { operation, enabled })
}

export function getWindowOptions() {
  return invoke<{ passive: boolean; hotkey: boolean; compact: boolean; topmost: boolean }>('window_options')
}

export function performPet(action: PetAction, dark: boolean) {
  return invoke<PetStatus>('pet_demo', { action, dark })
}

export function safeMessage(error: unknown) {
  switch (error) {
    case 'missing_component': return '测试构建缺少配套组件。'
    case 'timeout': return '本地测试服务未及时响应。'
    case 'exited': return '本地测试服务已退出，请重新启动。'
    case 'busy': return '操作暂不可用，组件忙碌或快捷键已占用。'
    case 'identity': return '本地组件身份核验失败。'
    case 'cancelled': return '已停止生成。'
    default: return '本地操作未完成。'
  }
}
