import { Progress as RadixProgress, Toast as RadixToast } from 'radix-ui'
import type { ReactNode } from 'react'
import { Icon } from '../icons'
import { Avatar } from './controls'

export function StatusIndicator({ children, state = 'idle' }: { children: ReactNode; state?: 'idle' | 'busy' | 'error' }) {
  return <span className="status-indicator" data-state={state}><span className="status-dot" aria-hidden="true" />{children}</span>
}

export const ConnectionStatus = StatusIndicator

export function Progress({ label, value }: { label: string; value: number }) {
  return <RadixProgress.Root className="ui-progress" value={value} aria-label={label}>
    <RadixProgress.Indicator style={{ inlineSize: `${value}%` }} />
  </RadixProgress.Root>
}

export function LoadingIndicator({ label }: { label: string }) {
  return <span className="ui-loading" role="status"><span aria-hidden="true"><i /><i /><i /></span>{label}</span>
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="empty-state"><Avatar className="welcome-avatar" /><h2>{title}</h2>{children}</div>
}

export function ErrorState({ children }: { children: ReactNode }) {
  return <div className="error-state" role="status"><Icon name="warning" />{children}</div>
}

export function Skeleton() {
  return <div className="ui-skeleton" aria-hidden="true" />
}

export function Toast({ open, onOpenChange, title }: { open: boolean; onOpenChange: (open: boolean) => void; title: string }) {
  return <RadixToast.Provider swipeDirection="right" duration={2400}>
    <RadixToast.Root className="ui-toast" open={open} onOpenChange={onOpenChange}><RadixToast.Title>{title}</RadixToast.Title></RadixToast.Root>
    <RadixToast.Viewport className="ui-toast-view" />
  </RadixToast.Provider>
}
