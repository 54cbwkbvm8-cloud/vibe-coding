import { AlertDialog as RadixAlert, ContextMenu as RadixContext, Dialog as RadixDialog, DropdownMenu as RadixMenu, Popover as RadixPopover, ScrollArea as RadixScroll, RadioGroup as RadixRadio,
  Select as RadixSelect, Slider as RadixSlider, Tabs as RadixTabs, Tooltip as RadixTooltip } from 'radix-ui'
import type { ComponentProps, ReactElement, ReactNode } from 'react'
import { Button } from './controls'

export type Option = { value: string; label: string }

export function Select({ label, options, value, onChange }: { label: string; options: Option[]; value: string; onChange: (value: string) => void }) {
  return <RadixSelect.Root value={value} onValueChange={onChange}>
    <RadixSelect.Trigger aria-label={label} className="ui-button ui-soft"><RadixSelect.Value /><RadixSelect.Icon aria-hidden>⌄</RadixSelect.Icon></RadixSelect.Trigger>
    <RadixSelect.Portal><RadixSelect.Content className="ui-popover" position="popper" sideOffset={6}>
      <RadixSelect.Viewport><RadixSelect.Group>{options.map(option =>
        <RadixSelect.Item className="ui-menu-item" key={option.value} value={option.value}>
          <RadixSelect.ItemText>{option.label}</RadixSelect.ItemText><RadixSelect.ItemIndicator aria-hidden>✓</RadixSelect.ItemIndicator>
        </RadixSelect.Item>
      )}</RadixSelect.Group></RadixSelect.Viewport>
    </RadixSelect.Content></RadixSelect.Portal>
  </RadixSelect.Root>
}

export function Slider({ label, value, onChange }: { label: string; value: number; onChange: (value: number) => void }) {
  return <RadixSlider.Root className="ui-slider" value={[value]} onValueChange={([next]) => onChange(next)}>
    <RadixSlider.Track className="ui-slider-track"><RadixSlider.Range className="ui-slider-range" /></RadixSlider.Track>
    <RadixSlider.Thumb className="ui-slider-thumb" aria-label={label} />
  </RadixSlider.Root>
}

export function ModalScrim() {
  return <RadixDialog.Overlay className="ui-overlay" />
}

export function Dialog({ title, description, trigger, children, open, onOpenChange, variant, actions }: {
  title: string; description: string; trigger?: ReactElement; children?: ReactNode
  open?: boolean; onOpenChange?: (open: boolean) => void; variant?: 'drawer'; actions?: ReactNode
}) {
  return <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
    {trigger && <RadixDialog.Trigger asChild>{trigger}</RadixDialog.Trigger>}
    <RadixDialog.Portal>
      <ModalScrim />
      <RadixDialog.Content className={variant === 'drawer' ? 'ui-dialog ui-drawer' : 'ui-dialog'}>
        <RadixDialog.Title>{title}</RadixDialog.Title>
        <RadixDialog.Description>{description}</RadixDialog.Description>
        {children}
        <footer>{actions ?? <RadixDialog.Close asChild><Button>关闭</Button></RadixDialog.Close>}</footer>
      </RadixDialog.Content>
    </RadixDialog.Portal>
  </RadixDialog.Root>
}

export function Tooltip({ text, children }: { text: string; children: ReactElement }) {
  return <RadixTooltip.Provider delayDuration={400}><RadixTooltip.Root>
    <RadixTooltip.Trigger asChild>{children}</RadixTooltip.Trigger>
    <RadixTooltip.Portal><RadixTooltip.Content className="ui-popover ui-tooltip" sideOffset={6}>{text}</RadixTooltip.Content></RadixTooltip.Portal>
  </RadixTooltip.Root></RadixTooltip.Provider>
}

export function DropdownMenu({ trigger, items }: { trigger: ReactElement; items: (Option & { run: () => void })[] }) {
  return <RadixMenu.Root>
    <RadixMenu.Trigger asChild>{trigger}</RadixMenu.Trigger>
    <RadixMenu.Portal><RadixMenu.Content className="ui-popover" sideOffset={6}>
      <RadixMenu.Group>{items.map(item => <RadixMenu.Item key={item.value} className="ui-menu-item" onSelect={item.run}>{item.label}</RadixMenu.Item>)}</RadixMenu.Group>
    </RadixMenu.Content></RadixMenu.Portal>
  </RadixMenu.Root>
}

export function Tabs({ options, label, ...props }: ComponentProps<typeof RadixTabs.Root> & { options: Option[]; label: string }) {
  return <RadixTabs.Root {...props}><RadixTabs.List aria-label={label} className="ui-tabs">{options.map(option =>
    <RadixTabs.Trigger key={option.value} value={option.value}>{option.label}</RadixTabs.Trigger>
  )}</RadixTabs.List>{props.children}</RadixTabs.Root>
}

export const TabPanel = RadixTabs.Content

export function ScrollArea({ children }: { children: ReactNode }) {
  return <RadixScroll.Root className="ui-scroll">
    <RadixScroll.Viewport className="ui-scroll-view">{children}</RadixScroll.Viewport>
    <RadixScroll.Scrollbar orientation="vertical" className="ui-scrollbar"><RadixScroll.Thumb className="ui-scroll-thumb" /></RadixScroll.Scrollbar>
  </RadixScroll.Root>
}

export function SegmentedControl({ options, label, value, onValueChange }: { options: Option[]; label: string; value: string; onValueChange: (value: string) => void }) {
  const index = options.findIndex(option => option.value === value)
  return <RadixRadio.Root aria-label={label} className="ui-segment" value={value} onValueChange={onValueChange}
    style={{ '--index': index, '--segments': options.length } as React.CSSProperties}>
    <span aria-hidden="true" className="ui-segment-highlight" />
    {options.map(option => <RadixRadio.Item key={option.value} value={option.value}>{option.label}</RadixRadio.Item>)}
  </RadixRadio.Root>
}

export function AlertDialog({ title, description, confirm, trigger, onConfirm }: { title: string; description: string; confirm: string; trigger: ReactElement; onConfirm: () => void }) {
  return <RadixAlert.Root><RadixAlert.Trigger asChild>{trigger}</RadixAlert.Trigger>
    <RadixAlert.Portal><RadixAlert.Overlay className="ui-overlay" />
      <RadixAlert.Content className="ui-dialog">
        <RadixAlert.Title>{title}</RadixAlert.Title><RadixAlert.Description>{description}</RadixAlert.Description>
        <footer><RadixAlert.Cancel asChild><Button>取消</Button></RadixAlert.Cancel>
          <RadixAlert.Action asChild><Button className="ui-danger" onClick={onConfirm}>{confirm}</Button></RadixAlert.Action></footer>
      </RadixAlert.Content>
    </RadixAlert.Portal>
  </RadixAlert.Root>
}

export function Popover({ trigger, children }: { trigger: ReactElement; children: ReactNode }) {
  return <RadixPopover.Root><RadixPopover.Trigger asChild>{trigger}</RadixPopover.Trigger>
    <RadixPopover.Portal><RadixPopover.Content className="ui-popover" sideOffset={6}>{children}</RadixPopover.Content></RadixPopover.Portal>
  </RadixPopover.Root>
}

export function ContextMenu({ trigger, items }: { trigger: ReactElement; items: (Option & { run: () => void })[] }) {
  return <RadixContext.Root><RadixContext.Trigger asChild>{trigger}</RadixContext.Trigger>
    <RadixContext.Portal><RadixContext.Content className="ui-popover">
      {items.map(item => <RadixContext.Item className="ui-menu-item" key={item.value} onSelect={item.run}>{item.label}</RadixContext.Item>)}
    </RadixContext.Content></RadixContext.Portal>
  </RadixContext.Root>
}
