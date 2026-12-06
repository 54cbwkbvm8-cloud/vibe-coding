import { useEffect, useState, type FormEvent } from 'react'
import { version } from '../../package.json'
import { SettingsNavigation, SettingsRow, SettingsSection } from '../components/layout'
import type { IconName } from '../components/icons'
import { ProfileAvatar } from '../components/profile-avatar'
import { Avatar, Badge, Button, Input, Switch, Textarea } from '../components/ui/controls'
import { AlertDialog, SegmentedControl } from '../components/ui/surfaces'
import { configureAi, getWindowOptions, native, performPet, safeMessage, saveAiKey, updateWindow,
  type AiSettings, type AiSettingsInput, type AiStatus, type PetAction, type PetStatus, type WindowAction } from '../desktop/api'
import { themes, type Emphasis, type Theme } from '../design/theme'

type SettingsProps = {
  theme: Theme
  setTheme: (theme: Theme) => void
  reduced: boolean
  setReduced: (reduced: boolean) => void
  dark: boolean
  aiStatus: AiStatus | null
  onKeySaved: () => void
  historyEnabled: boolean
  restoreLast: boolean
  onHistory: (enabled: boolean, restoreLast: boolean) => Promise<boolean>
  onDeleteSavedHistory: () => Promise<boolean>
  emphasis: Emphasis
  setEmphasis: (value: Emphasis) => void
  fontScale: number
  setFontScale: (value: number) => void
  userAvatar: string | null
  onAvatarChange: (value: string | null) => void
}

const availableThemes = themes.map(([value, label]) => ({ value, label }))
const emphasisOptions = [{ value: 'light', label: '轻' }, { value: 'lighter', label: '更轻' }, { value: 'faint', label: '最轻' }]
const fontOptions = [90, 100, 110, 120].map(value => ({ value: String(value), label: `${value}%` }))
const aiOrigin = 'https://api.deepseek.com'
const categories: { id: string; label: string; icon: IconName; description: string }[] = [
  { id: 'general', label: '通用', icon: 'settings', description: '调整应用窗口的显示方式。' },
  { id: 'appearance', label: '外观', icon: 'sun', description: '选择配色与页面动效。' },
  { id: 'models', label: 'AI 模型', icon: 'model', description: '设置 DeepSeek 模型、超时与凭据。' },
  { id: 'modes', label: '工作模式', icon: 'chat', description: '选择回答方式与系统提示词。' },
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

type AiDraft = Pick<AiSettingsInput, 'model' | 'mode'> & { timeout: string; prompt: string }

function requireSettings(result: AiSettings | null) {
  if (!result) throw 'config_error'
  return result
}

function draftFor(settings: AiSettings): AiDraft {
  return { model: settings.model, mode: settings.mode, timeout: String(settings.timeout_seconds), prompt: settings.system_prompt ?? '' }
}

function AiPreferences({ category, aiStatus, onSaved }: {
  category: 'models' | 'modes'; aiStatus: AiStatus | null; onSaved: () => void
}) {
  const [settings, setSettings] = useState<AiSettings | null>(null)
  const [draft, setDraft] = useState<AiDraft | null>(null)
  const [working, setWorking] = useState(false)
  const [notice, setNotice] = useState('')
  const [attempt, setAttempt] = useState(0)
  const models = category === 'models'

  useEffect(() => {
    if (!native) return
    let active = true
    void configureAi({ kind: 'get' }).then(requireSettings).then(result => {
      if (!active) return
      setSettings(result)
      setDraft(draftFor(result))
    }).catch(error => { if (active) setNotice(safeMessage(error)) })
    return () => { active = false }
  }, [attempt])

  async function perform(operation: () => Promise<void>) {
    setWorking(true)
    setNotice('')
    try {
      await operation()
    } catch (error) {
      setNotice(safeMessage(error))
    } finally {
      setWorking(false)
    }
  }

  function accept(result: AiSettings | null, message: string) {
    const next = requireSettings(result)
    setSettings(next)
    setDraft(draftFor(next))
    setNotice(message)
    onSaved()
  }

  if (!native) return <SettingsSection title={models ? 'AI 服务' : '工作模式'}>
    <SettingsRow title={models ? 'DeepSeek 官方 API' : '回答方式'} description={models ? aiOrigin : modeLabel(aiStatus?.mode)} />
    <SettingsRow title="桌面设置" description="请在 Windows 桌面版修改 AI 配置。" />
  </SettingsSection>

  if (!settings || !draft) return <SettingsSection title="AI 设置">
    <SettingsRow title={notice ? '无法读取 AI 设置' : '正在读取 AI 设置'} description={notice || aiOrigin}>
      {notice && <Button onClick={() => { setNotice(''); setAttempt(value => value + 1) }}>重新读取</Button>}
    </SettingsRow>
  </SettingsSection>

  const saved = settings
  const current = draft
  const unsupported = saved.source === 'legacy_invalid'
  const credentialConfigured = saved.credential === 'configured'
  const settingSummary = unsupported ? '旧配置无法安全读取。请保存此处的设置或恢复默认后再连接。'
    : saved.source === 'legacy' ? '当前值来自旧版。保存后将使用新版设置文件。' : '更改将在之后的请求中生效。'

  function update<K extends keyof AiDraft>(field: K, value: AiDraft[K]) {
    setDraft(previous => previous && { ...previous, [field]: value })
  }

  function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const timeout = Number(current.timeout)
    const prompt = current.prompt.trim() ? current.prompt : null
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/.test(current.model)) {
      setNotice('模型名称限 1 至 128 个字母、数字、点、下划线或连字符，且须以字母或数字开头。')
      return
    }
    if (!/^[0-9]+$/.test(current.timeout) || timeout < 1 || timeout > 300) {
      setNotice('请输入 1 至 300 之间的整数秒数。')
      return
    }
    if (prompt && (new TextEncoder().encode(prompt).length > 4096 || Array.from(prompt).some(character =>
      /\p{Cc}/u.test(character) && character !== '\n' && character !== '\r' && character !== '\t'))) {
      setNotice('系统提示词最多 4,096 个 UTF-8 字节，只允许换行和制表等常用空白字符。')
      return
    }
    const next: AiSettingsInput = { schema_version: 1, model: current.model, mode: current.mode,
      timeout_seconds: timeout, system_prompt: prompt }
    void perform(async () => accept(await configureAi({ kind: 'update', settings: next }), 'AI 设置已保存。'))
  }

  function saveCredential(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const field = event.currentTarget.elements.namedItem('api-key')
    if (!(field instanceof HTMLInputElement)) return
    const key = field.value.trim()
    field.value = ''
    if (!key) return
    if (key.length > 512 || !/^[!-~]+$/.test(key)) { setNotice('API Key 只接受无空格的可打印字符。'); return }
    void perform(async () => {
      await saveAiKey(key)
      setSettings(previous => previous && { ...previous, credential: 'configured' })
      setNotice('API Key 已加密保存。')
      onSaved()
    })
  }

  return <>
    <SettingsSection title={models ? 'AI 服务' : '回答方式'}>
      {models && <SettingsRow title="DeepSeek 官方 API" description={aiOrigin}><Badge>自定义地址尚未接入</Badge></SettingsRow>}
      <form onSubmit={saveSettings} noValidate>
        {models ? <>
          <SettingsRow id="setting-ai-model" title="模型名称" description="使用 DeepSeek 提供的模型 ID。">
            <Input aria-labelledby="setting-ai-model" value={current.model} maxLength={128} disabled={working}
              onChange={event => update('model', event.target.value)} />
          </SettingsRow>
          <SettingsRow id="setting-ai-timeout" title="请求超时" description="整数，1 至 300 秒。">
            <Input aria-labelledby="setting-ai-timeout" type="number" inputMode="numeric" min={1} max={300} value={current.timeout}
              disabled={working} onChange={event => update('timeout', event.target.value)} />
          </SettingsRow>
        </> : <>
          <SettingsRow id="setting-ai-mode" title="工作模式" description="搜题模式按步骤作答，助手模式直接回答。">
            <select className="ui-field" aria-labelledby="setting-ai-mode" value={current.mode} disabled={working}
              onChange={event => update('mode', event.target.value === 'quiz' ? 'quiz' : 'global_assistant')}>
              <option value="quiz">搜题模式</option><option value="global_assistant">助手模式</option>
            </select>
          </SettingsRow>
          <SettingsRow id="setting-ai-prompt" title="系统提示词" description="留空使用模式默认提示词。自定义内容将随聊天请求发给 DeepSeek。">
            <Textarea aria-labelledby="setting-ai-prompt" value={current.prompt} rows={4} maxLength={4096} disabled={working}
              style={{ width: 'min(300px, 100%)', resize: 'vertical' }} onChange={event => update('prompt', event.target.value)} />
          </SettingsRow>
        </>}
        <SettingsRow title="AI 配置" description={settingSummary}>
          <AlertDialog title="恢复默认 AI 设置" description="恢复默认模型、工作模式和超时，并清除自定义系统提示词。已保存的 API Key 会保留。" confirm="确认恢复"
            trigger={<Button disabled={working}>恢复默认</Button>}
            onConfirm={() => void perform(async () => accept(await configureAi({ kind: 'reset' }), '已恢复默认 AI 设置。'))} />
          <Button type="submit" variant="primary" disabled={working}>保存 AI 设置</Button>
        </SettingsRow>
      </form>
    </SettingsSection>
    {models && <SettingsSection title="凭据与连接">
      <form onSubmit={saveCredential}>
        <SettingsRow title="DeepSeek API Key" description={credentialConfigured ? '已由 Windows 加密保存。输入新 Key 可替换。' : '未保存。输入后由 Windows 加密保存。'}>
          <Input name="api-key" aria-label="DeepSeek API Key" type="password" autoComplete="off" maxLength={512} required
            disabled={working || unsupported} />
          <Button type="submit" disabled={working || unsupported}>保存 Key</Button>
          <AlertDialog title="删除本机 API Key" description="此操作会移除本机 Windows 账户已保存的 DeepSeek API Key。再次使用时需要重新输入。"
            confirm="确认删除" trigger={<Button disabled={working || !credentialConfigured}>删除 Key</Button>}
            onConfirm={() => void perform(async () => {
              await configureAi({ kind: 'delete_key' })
              setSettings(previous => previous && { ...previous, credential: 'missing' })
              setNotice('已删除本机保存的 API Key。')
              onSaved()
            })} />
        </SettingsRow>
      </form>
      <SettingsRow title="连接测试" description="使用已保存的模型和 Key 发送简短测试请求。DeepSeek 可能计费。">
        <AlertDialog title="测试 DeepSeek 连接" confirm="开始测试"
          description={`将向 ${aiOrigin} 发送固定测试文本，最多请求 1 个输出 token，可能产生计费。聊天记录和附件不会发送。`}
          trigger={<Button disabled={working || unsupported || !credentialConfigured}>测试连接</Button>}
          onConfirm={() => void perform(async () => {
            setNotice('正在测试连接…')
            await configureAi({ kind: 'test_connection' })
            setNotice('DeepSeek 连接测试通过。')
          })} />
      </SettingsRow>
    </SettingsSection>}
    {notice && <p className="setting-notice" role="status">{notice}</p>}
  </>
}

function modeLabel(mode?: AiStatus['mode']) {
  return mode === 'global_assistant' ? '助手模式' : '搜题模式'
}

function HistoryPreferences({ historyEnabled, restoreLast, onHistory, onDeleteSavedHistory }:
  Pick<SettingsProps, 'historyEnabled' | 'restoreLast' | 'onHistory' | 'onDeleteSavedHistory'>) {
  const [working, setWorking] = useState(false)
  const [notice, setNotice] = useState('')

  async function update(operation: () => Promise<boolean>, failure: string, success = '') {
    setWorking(true)
    setNotice('')
    try {
      setNotice(await operation() ? success : failure)
    } catch (error) {
      setNotice(safeMessage(error))
    } finally {
      setWorking(false)
    }
  }

  function change(enabled: boolean, restore: boolean) {
    return update(() => onHistory(enabled, restore), '无法修改会话保存设置，请稍后重试。')
  }

  return <>
    <SettingsSection title="数据与权限">
      <SettingsRow title="密钥存储" description="API Key 由当前 Windows 账户加密保存。" />
      <SettingsRow title="会话保存" description={historyEnabled ? '会话标题和消息保存在这台电脑。' : '会话仅留在运行内存中。'}>
        <AlertDialog title={historyEnabled ? '关闭会话保存？' : '启用会话保存？'}
          description={historyEnabled ? '已保存的历史会保留在本机。关闭后新会话只保留在内存中，重新开启时可查看之前保存的会话。'
            : '开启后，新会话标题和普通聊天消息以未加密形式保存在这台电脑。附件原件、提取内容、对该附件的直接回答及 API Key 不写入历史。'}
          confirm={historyEnabled ? '确认关闭' : '确认启用'}
          trigger={<Button disabled={!native || working}>{historyEnabled ? '关闭会话保存' : '启用会话保存'}</Button>}
          onConfirm={() => void change(!historyEnabled, restoreLast)} />
      </SettingsRow>
      <SettingsRow id="restore-last-conversation" title="启动时恢复上次会话" description="下次打开应用时继续上一条本地会话。">
        <Switch aria-labelledby="restore-last-conversation" checked={restoreLast && historyEnabled}
          disabled={!native || working || !historyEnabled} onCheckedChange={checked => void change(true, checked)} />
      </SettingsRow>
      <SettingsRow title="本机历史" description="会话保存关闭后仍可清除之前保存的历史。">
        <AlertDialog title="清除保存的本机历史？" description="将删除已写入这台电脑的会话和消息。此操作无法撤销。"
          confirm="确认清除" trigger={<Button disabled={!native || working}>清除本机历史</Button>}
          onConfirm={() => void update(onDeleteSavedHistory, '无法清除本机历史，请稍后重试。', '已清除保存的本机历史。')} />
      </SettingsRow>
    </SettingsSection>
    {notice && <p className="setting-notice" role="status">{notice}</p>}
  </>
}

export function Settings({ theme, setTheme, reduced, setReduced, dark, aiStatus, onKeySaved, historyEnabled, restoreLast, onHistory, onDeleteSavedHistory,
  emphasis, setEmphasis, fontScale, setFontScale, userAvatar, onAvatarChange }: SettingsProps) {
  const [category, setCategory] = useState('appearance')
  const [options, setOptions] = useState({ topmost: true, passive: false, compact: false, shortcut: true })
  const [working, setWorking] = useState(false)
  const [pet, setPet] = useState<PetStatus | null>(null)
  const [notice, setNotice] = useState('')
  const current = categories.find(item => item.id === category) ?? categories[1]
  useEffect(() => {
    if (!native || (category !== 'general' && category !== 'shortcuts')) return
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
        <SettingsRow title="控件强度" description="调整控件边框和选中状态的醒目程度。">
          <SegmentedControl label="控件强度" options={emphasisOptions} value={emphasis} onValueChange={value => setEmphasis(value as Emphasis)} />
        </SettingsRow>
        <SettingsRow title="字号比例" description="调整界面文字大小。">
          <SegmentedControl label="字号比例" options={fontOptions} value={String(fontScale)} onValueChange={value => setFontScale(Number(value))} />
        </SettingsRow>
      </SettingsSection>}
      {(category === 'general' || category === 'shortcuts') && <SettingsSection title={category === 'general' ? 'Windows 窗口' : '系统快捷键'}>
        {windowRows.filter(([key]) => category === 'shortcuts' ? key === 'shortcut' : key !== 'shortcut').map(([key, name, description]) =>
          <SettingsRow key={key} id={`label-${key}`} title={name} description={description}>
            <Switch aria-labelledby={`label-${key}`} disabled={!native} checked={options[key]} onCheckedChange={enabled => void toggle(key, enabled)} />
          </SettingsRow>)}
      </SettingsSection>}
      {(category === 'models' || category === 'modes') && <AiPreferences category={category} aiStatus={aiStatus} onSaved={onKeySaved} />}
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
        <SettingsRow title="用户头像" description="从本机选择图片作为用户头像。"><ProfileAvatar image={userAvatar} onChange={onAvatarChange} /></SettingsRow>
      </SettingsSection>}
      {category === 'privacy' && <HistoryPreferences historyEnabled={historyEnabled} restoreLast={restoreLast} onHistory={onHistory} onDeleteSavedHistory={onDeleteSavedHistory} />}
      {category === 'about' && <SettingsSection title="应用信息">
        <SettingsRow title="奶蛙的荣光" description="超级奶蛙助手 · Windows 桌面客户端"><Avatar /></SettingsRow>
        <SettingsRow title="当前版本" description={`v${version}`} />
      </SettingsSection>}
      {notice && <p className="setting-notice" role="status">{notice}</p>}
    </div>
  </div>
}
