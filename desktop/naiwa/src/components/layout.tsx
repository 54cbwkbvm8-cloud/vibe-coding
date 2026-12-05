import type { ComponentProps, ReactNode, Ref } from 'react'
import { Avatar, Button, IconButton, SearchInput } from './ui/controls'
import { Dialog, DropdownMenu, Tooltip } from './ui/surfaces'
import { Icon, type IconName } from './icons'
import type { Summary } from '../state/history'

export function NavigationItem({ icon, selected, children, ...props }: ComponentProps<typeof Button> & { icon: IconName; selected?: boolean }) {
  return <Button variant="ghost" className="nav" aria-current={selected ? 'page' : undefined} {...props}>
    <Icon name={icon} /><span>{children}</span>
  </Button>
}

type TitleBarProps = {
  sidebar: boolean
  onSidebar: () => void
  toggleRef: Ref<HTMLButtonElement>
  actions?: { minimize: () => void; maximize: () => void; close: () => void; compact: () => void; maximized: boolean; compacted: boolean }
}

export function WindowTitleBar({ sidebar, onSidebar, toggleRef, actions }: TitleBarProps) {
  return <header className="title" data-tauri-drag-region>
    <div className="title-brand" data-tauri-drag-region>
      <Tooltip text="切换侧栏"><IconButton ref={toggleRef} aria-label="切换侧栏" aria-controls="app-sidebar" aria-expanded={sidebar} onClick={onSidebar}><Icon name="panel" /></IconButton></Tooltip>
      <span className="title-mark" data-tauri-drag-region><img src="./naiwa.png" alt="" /></span>
      <strong data-tauri-drag-region>超级奶蛙助手</strong>
    </div>
    {actions && <div className="window-controls">
      <Tooltip text={actions.compacted ? '退出紧凑模式' : '紧凑模式'}><IconButton aria-label="紧凑模式" aria-pressed={actions.compacted} onClick={actions.compact}><Icon name="compact" /></IconButton></Tooltip>
      <Tooltip text="最小化"><IconButton aria-label="最小化" onClick={actions.minimize}><Icon name="minus" /></IconButton></Tooltip>
      <Tooltip text={actions.maximized ? '还原' : '最大化'}><IconButton aria-label="最大化或还原" onClick={actions.maximize}><Icon name={actions.maximized ? 'restore' : 'maximize'} /></IconButton></Tooltip>
      <Tooltip text="隐藏到托盘"><IconButton className="window-close" aria-label="关闭窗口" onClick={actions.close}><Icon name="close" /></IconButton></Tooltip>
    </div>}
  </header>
}

type SidebarProps = {
  page: string
  gallery: boolean
  mode: string
  query: string
  sessions: Summary[]
  activeId?: number
  userAvatar?: string | null
  waiting: boolean
  onQuery: (value: string) => void
  onChat: () => void
  onSelect: (id: number) => void
  onNewChat: () => void
  onSettings: () => void
  onGallery: () => void
  onRename: (session: Summary) => void
  onRemove: (session: Summary) => void
  onClear: () => void
}

export function AppSidebar({ page, gallery, mode, query, sessions, activeId, userAvatar, waiting, onQuery, onChat, onSelect,
  onNewChat, onSettings, onGallery, onRename, onRemove, onClear }: SidebarProps) {
  return <aside id="app-sidebar" className="app-sidebar" aria-label="应用导航">
    <div className="sidebar-top">
      <Button variant="soft" className="new-chat" onClick={onNewChat} disabled={waiting}><Icon name="plus" />新建对话</Button>
      <SearchInput aria-label="搜索会话" placeholder="搜索会话" maxLength={128} value={query} onChange={event => onQuery(event.target.value)} />
    </div>
    <div className="sidebar-list">
      <div className="sidebar-list-heading"><h2>会话</h2>{sessions.length > 0 && <Button variant="ghost" onClick={onClear} disabled={waiting}>清空历史</Button>}</div>
      {sessions.length > 0 ? sessions.map(session => <div className="conversation-nav" key={session.id}>
        <NavigationItem icon="chat" aria-label={session.id === activeId ? '当前对话' : session.title}
          title={session.title} selected={session.id === activeId && page === 'chat'} disabled={waiting} onClick={() => onSelect(session.id)}>{session.title}</NavigationItem>
        <DropdownMenu trigger={<IconButton className="conversation-menu" aria-label={`会话操作 ${session.title}`} disabled={waiting}><Icon name="more" /></IconButton>}
          items={[{ value: 'rename', label: '重命名会话', run: () => onRename(session) },
            { value: 'delete', label: '删除会话', run: () => onRemove(session) }]} />
      </div>) : query.trim() ? <p className="sidebar-empty">没有匹配的会话</p> :
        <NavigationItem icon="chat" aria-label="当前对话" selected={page === 'chat'} onClick={onChat}>当前对话</NavigationItem>}
    </div>
    <div className="sidebar-bottom">
      {gallery && <NavigationItem icon="gallery" selected={page === 'gallery'} onClick={onGallery}>基础组件</NavigationItem>}
      <NavigationItem icon="settings" selected={page === 'settings'} onClick={onSettings}>设置</NavigationItem>
      <div className="profile-row"><Avatar user src={userAvatar ?? undefined} /><div><strong>本地用户</strong><small>{mode}</small></div></div>
    </div>
  </aside>
}

export function SettingsNavigation({ items, active, onSelect }: { items: { id: string; label: string; icon: IconName }[]; active: string; onSelect: (id: string) => void }) {
  return <nav className="settings-nav" aria-label="设置分类">{items.map(item =>
    <NavigationItem key={item.id} icon={item.icon} selected={active === item.id} onClick={() => onSelect(item.id)}>{item.label}</NavigationItem>)}</nav>
}

export function SettingsSection({ title, children }: { title: string; children: ReactNode }) {
  return <section className="settings-section"><h2>{title}</h2><div className="settings-group">{children}</div></section>
}

export function SettingsRow({ title, description, id, children }: { title: string; description: ReactNode; id?: string; children?: ReactNode }) {
  return <div className="setting"><div className="setting-copy"><strong id={id}>{title}</strong><p className="muted">{description}</p></div>
    {children && <div className="setting-actions">{children}</div>}
  </div>
}

export function Divider() {
  return <hr className="ui-divider" />
}

export function Card({ className = '', ...props }: ComponentProps<'section'>) {
  return <section className={`ui-card ${className}`} {...props} />
}

export function MobileSidebar({ open, onClose, children }: { open: boolean; onClose: () => void; children: ReactNode }) {
  return <Dialog title="会话导航" description="选择会话或打开设置。" open={open} onOpenChange={value => { if (!value) onClose() }}
    variant="drawer">{children}</Dialog>
}
