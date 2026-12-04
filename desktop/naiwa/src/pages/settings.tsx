import { useEffect, useState } from 'react'
import { Button, Input, Switch } from '../components/ui/controls'
import { Tabs } from '../components/ui/surfaces'
import { getWindowOptions, native, performPet, safeMessage, saveAiKey, type AiStatus, updateWindow, type PetAction, type PetStatus, type WindowAction } from '../desktop/api'
import { themes, type Theme } from '../design/theme'

type SettingsProps = {
  theme: Theme
  setTheme: (theme: Theme) => void
  reduced: boolean
  setReduced: (reduced: boolean) => void
  dark: boolean
  aiStatus: AiStatus | null
  onKeySaved: () => void
}

const availableThemes = themes.map(([value, label]) => ({ value, label }))
const windowRows = [
  ['topmost', '保持置顶', '在普通桌面窗口上方显示'],
  ['passive', '唤出时不抢焦点', '点击输入框或托盘图标进入正常输入模式'],
  ['compact', '紧凑窗口', '缩小原生窗口，适合桌面边缘'],
  ['shortcut', '全局快捷键', 'Ctrl + Alt + F10 显示或隐藏窗口'],
] as const

export function Settings({ theme, setTheme, reduced, setReduced, dark, aiStatus, onKeySaved }: SettingsProps) {
  const [options, setOptions] = useState({ topmost: true, passive: false, compact: false, shortcut: true })
  const [working, setWorking] = useState(false)
  const [pet, setPet] = useState<PetStatus | null>(null)
  const [notice, setNotice] = useState('')
  useEffect(() => {
    if (!native) return
    let active = true
    void getWindowOptions().then(result => {
      if (active) setOptions(current => ({ ...current, topmost: result.topmost, compact: result.compact, passive: result.passive, shortcut: result.hotkey }))
    }).catch(() => { if (active) setNotice('无法读取原生窗口状态。') })
    return () => { active = false }
  }, [])

  async function toggle(operation: Exclude<WindowAction, 'activate'>, enabled: boolean) {
    setNotice('')
    try {
      await updateWindow(operation, enabled)
      setOptions(current => ({ ...current, [operation]: enabled }))
    } catch (error) {
      setNotice(safeMessage(error))
    }
  }

  async function petAction(action: PetAction) {
    setWorking(true)
    setNotice('')
    try {
      setPet(await performPet(action, dark))
    } catch (error) {
      setNotice(safeMessage(error))
    } finally {
      setWorking(false)
    }
  }

  return <div className="column"><h1>设置</h1><h2>外观</h2>
    <div className="setting"><div><strong>主题</strong><p className="muted">应用窗口与对话配色</p></div>
      <Tabs value={theme} onValueChange={value => setTheme(value as Theme)} options={availableThemes} label="主题" />
    </div>
    <div className="setting"><div><strong id="reduce-label">减少动画</strong><p className="muted">关闭页面过渡和按压缩放</p></div>
      <Switch aria-labelledby="reduce-label" checked={reduced} onCheckedChange={setReduced} />
    </div>
    {native && <>
      <h2>AI 服务</h2>
      <form className="setting" onSubmit={event => {
        event.preventDefault()
        const field = event.currentTarget.elements.namedItem('api-key')
        if (!(field instanceof HTMLInputElement)) return
        const key = field.value.trim()
        field.value = ''
        if (!key) return
        void saveAiKey(key).then(() => {
          setNotice('API Key 已加密保存。')
          onKeySaved()
        }).catch(error => setNotice(safeMessage(error)))
      }}>
        <div><strong>DeepSeek API Key</strong><p className="muted">{aiStatus?.credential === 'configured' ? '已保存' : '未保存'}{aiStatus ? ` · ${aiStatus.model} · ${aiStatus.mode === 'quiz' ? '搜题' : '助手'}` : ''}</p></div>
        <div className="flex gap-2">
          <Input name="api-key" aria-label="DeepSeek API Key" type="password" autoComplete="off" maxLength={512} required />
          <Button type="submit">保存 Key</Button>
        </div>
      </form>
      <h2>Windows 窗口</h2>
      {windowRows.map(([key, name, description]) =>
        <div className="setting" key={key}><div><strong id={`label-${key}`}>{name}</strong><p className="muted">{description}</p></div>
          <Switch aria-labelledby={`label-${key}`} checked={options[key]} onCheckedChange={enabled => void toggle(key, enabled)} />
        </div>)}
      <h2>桌宠联动</h2>
      <div className="setting"><div><strong>测试会话</strong><p className="muted">{pet?.trusted ? `已验证身份 · ${pet.visible ? '可见' : '隐藏'}${pet.visibility_event ? ' · 收到可见性事件' : ''}` : '等待启动本地桌宠'}</p></div>
        <div className="flex flex-wrap gap-2">
          <Button disabled={working} onClick={() => void petAction('start')}>启动桌宠</Button>
          <Button disabled={working || !pet?.trusted} onClick={() => void petAction('toggle')}>切换显隐</Button>
          <Button disabled={working || !pet?.trusted} onClick={() => void petAction('bubble')}>测试气泡</Button>
          <Button disabled={working || !pet?.trusted} onClick={() => void petAction('stop')}>停止桌宠</Button>
        </div>
      </div>
    </>}
    {notice && <p role="status">{notice}</p>}
  </div>
}
