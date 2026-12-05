import { useEffect, useState } from 'react'
import { SettingsNavigation, SettingsRow, SettingsSection } from '../components/layout'
import type { IconName } from '../components/icons'
import { Avatar, Badge, Button, Input, Switch } from '../components/ui/controls'
import { SegmentedControl } from '../components/ui/surfaces'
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
const categories: { id: string; label: string; icon: IconName; description: string }[] = [
  { id: 'general', label: '通用', icon: 'settings', description: '调整应用窗口的显示方式。' },
  { id: 'appearance', label: '外观', icon: 'sun', description: '选择配色与页面动效。' },
  { id: 'models', label: 'AI 模型', icon: 'model', description: '查看当前模型和密钥状态。' },
  { id: 'modes', label: '工作模式', icon: 'chat', description: '查看当前会话使用的工作模式。' },
  { id: 'shortcuts', label: '快捷键', icon: 'keyboard', description: '从 Windows 桌面快速唤出助手。' },
  { id: 'voice', label: '语音', icon: 'mic', description: '语音输入与本地识别。' },
  { id: 'pet', label: '桌宠', icon: 'capture', description: '管理当前桌宠会话。' },
  { id: 'personal', label: '个性化', icon: 'user', description: '管理显示在界面中的品牌与头像。' },
  { id: 'privacy', label: '隐私与安全', icon: 'shield', description: '查看密钥存储和本地数据的处理方式。' },
  { id: 'about', label: '关于', icon: 'info', description: '关于奶蛙的荣光。' },
]
const windowRows = [
  ['topmost', '保持置顶', '在普通桌面窗口上方显示'],
  ['passive', '唤出时不抢焦点', '点击输入框或托盘图标进入正常输入模式'],
  ['compact', '紧凑窗口', '缩小原生窗口，适合桌面边缘'],
  ['shortcut', '全局快捷键', 'Ctrl + Alt + F10 显示或隐藏窗口'],
] as const

export function Settings({ theme, setTheme, reduced, setReduced, dark, aiStatus, onKeySaved }: SettingsProps) {
  const [category, setCategory] = useState('appearance')
  const [options, setOptions] = useState({ topmost: true, passive: false, compact: false, shortcut: true })
  const [working, setWorking] = useState(false)
  const [pet, setPet] = useState<PetStatus | null>(null)
  const [notice, setNotice] = useState('')
  const current = categories.find(item => item.id === category) ?? categories[1]
  useEffect(() => {
    if (!native) return
    let active = true
    void getWindowOptions().then(result => {
      if (active) setOptions({ topmost: result.topmost, compact: result.compact, passive: result.passive, shortcut: result.hotkey })
    }).catch(() => { if (active) setNotice('无法读取原生窗口状态。') })
    return () => { active = false }
  }, [category])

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

  return <div className="settings-layout">
    <div className="settings-sidebar"><h1>设置</h1><SettingsNavigation items={categories} active={category}
      onSelect={value => { setNotice(''); setCategory(value) }} /></div>
    <div className="settings-main">
      <header className="settings-heading"><h1>{current.label}</h1><p>{current.description}</p></header>
      {category === 'appearance' && <SettingsSection title="界面显示">
        <SettingsRow title="主题" description="应用窗口与对话配色">
          <SegmentedControl value={theme} onValueChange={value => { if (value) setTheme(value as Theme) }} options={availableThemes} label="主题" />
        </SettingsRow>
        <SettingsRow id="reduce-label" title="减少动画" description="减少页面过渡、状态动画与按压缩放">
          <Switch aria-labelledby="reduce-label" checked={reduced} onCheckedChange={setReduced} />
        </SettingsRow>
      </SettingsSection>}
      {(category === 'general' || category === 'shortcuts') && <SettingsSection title={category === 'general' ? 'Windows 窗口' : '系统快捷键'}>
        {windowRows.filter(([key]) => category === 'shortcuts' ? key === 'shortcut' : key !== 'shortcut').map(([key, name, description]) =>
          <SettingsRow key={key} id={`label-${key}`} title={name} description={description}>
            <Switch aria-labelledby={`label-${key}`} disabled={!native} checked={options[key]} onCheckedChange={enabled => void toggle(key, enabled)} />
          </SettingsRow>)}
      </SettingsSection>}
      {category === 'models' && <SettingsSection title="AI 服务">
        <SettingsRow title="当前模型" description={aiStatus?.model ?? '等待本地 AI 服务'} />
        <form onSubmit={event => {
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
          <SettingsRow title="DeepSeek API Key" description={aiStatus?.credential === 'configured' ? '已保存' : '未保存'}>
            <Input name="api-key" aria-label="DeepSeek API Key" type="password" autoComplete="off" maxLength={512} required disabled={!native} />
            <Button type="submit" disabled={!native}>保存 Key</Button>
          </SettingsRow>
        </form>
      </SettingsSection>}
      {category === 'modes' && <SettingsSection title="当前配置">
        <SettingsRow title={aiStatus?.mode === 'quiz' ? '搜题模式' : '助手模式'} description="按 Python 服务返回的配置显示"><Badge>当前模式</Badge></SettingsRow>
        <SettingsRow title="切换模式" description="设置迁移后可在此切换"><Badge>尚未接入</Badge></SettingsRow>
      </SettingsSection>}
      {category === 'voice' && <SettingsSection title="语音输入">
        <SettingsRow title="本地语音识别" description="语音系统迁移后可在此设置麦克风与模型"><Badge>尚未接入</Badge></SettingsRow>
      </SettingsSection>}
      {category === 'pet' && <SettingsSection title="桌宠联动">
        <SettingsRow title="测试会话" description={pet?.trusted ? `已验证身份 · ${pet.visible ? '可见' : '隐藏'}${pet.visibility_event ? ' · 收到可见性事件' : ''}` : '等待启动本地桌宠'}>
          <Button disabled={!native || working} onClick={() => void petAction('start')}>启动桌宠</Button>
          <Button disabled={working || !pet?.trusted} onClick={() => void petAction('toggle')}>切换显隐</Button>
          <Button disabled={working || !pet?.trusted} onClick={() => void petAction('bubble')}>测试气泡</Button>
          <Button disabled={working || !pet?.trusted} onClick={() => void petAction('stop')}>停止桌宠</Button>
        </SettingsRow>
      </SettingsSection>}
      {category === 'personal' && <SettingsSection title="头像">
        <SettingsRow title="奶蛙助手" description="应用品牌头像"><Avatar /></SettingsRow>
        <SettingsRow title="用户头像" description="自定义头像将在个性化设置迁移后开放"><Avatar user /><Badge>尚未接入</Badge></SettingsRow>
      </SettingsSection>}
      {category === 'privacy' && <SettingsSection title="数据与权限">
        <SettingsRow title="密钥存储" description="应用在 Windows 账户下加密保存 API Key" />
        <SettingsRow title="会话存储" description="当前会话保留在内存中，持久化能力将在后续接入" />
      </SettingsSection>}
      {category === 'about' && <SettingsSection title="应用信息">
        <SettingsRow title="奶蛙的荣光" description="超级奶蛙助手 · Windows 桌面客户端"><Avatar /></SettingsRow>
      </SettingsSection>}
      {notice && <p className="setting-notice" role="status">{notice}</p>}
    </div>
  </div>
}
