import { Dialog as RadixDialog, DropdownMenu as RadixMenu, ScrollArea as RadixScroll,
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

export function Dialog({ title, description, trigger, children }: { title: string; description: string; trigger: ReactElement; children?: ReactNode }) {
  return <RadixDialog.Root>
    <RadixDialog.Trigger asChild>{trigger}</RadixDialog.Trigger>
    <RadixDialog.Portal>
      <RadixDialog.Overlay className="ui-overlay" />
      <RadixDialog.Content className="ui-dialog">
        <RadixDialog.Title>{title}</RadixDialog.Title>
        <RadixDialog.Description>{description}</RadixDialog.Description>
        {children}
        <footer><RadixDialog.Close asChild><Button>关闭</Button></RadixDialog.Close></footer>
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
