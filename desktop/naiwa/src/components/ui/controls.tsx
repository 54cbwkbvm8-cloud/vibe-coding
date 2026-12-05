import { cva, type VariantProps } from 'class-variance-authority'
import { Avatar as RadixAvatar, Checkbox as RadixCheckbox, RadioGroup as RadixRadio, Slot, Switch as RadixSwitch, Toggle as RadixToggle } from 'radix-ui'
import type { ComponentProps } from 'react'
import { Icon } from '../icons'
import { cn } from '../../design/classes'

// The shadcn Radix Button pattern shares variants with IconButton and slot-based triggers.
const buttonVariants = cva('ui-button', {
  variants: {
    variant: { soft: 'ui-soft', ghost: 'ui-ghost', primary: 'ui-primary' },
    size: { normal: '', icon: 'ui-icon' },
  },
  defaultVariants: { variant: 'soft', size: 'normal' },
})

type ButtonProps = ComponentProps<'button'> & VariantProps<typeof buttonVariants> & { asChild?: boolean }

export function Button({ asChild, variant, size, className, type, ...props }: ButtonProps) {
  const Component = asChild ? Slot.Root : 'button'
  return <Component className={cn(buttonVariants({ variant, size }), className)} type={asChild ? undefined : (type ?? 'button')} {...props} />
}

export function IconButton(props: Omit<ButtonProps, 'size'> & { 'aria-label': string }) {
  return <Button variant="ghost" {...props} size="icon" />
}

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input className={cn('ui-field', className)} {...props} />
}

export function Textarea({ className, ...props }: ComponentProps<'textarea'>) {
  return <textarea className={cn('ui-field', className)} {...props} />
}

export function Switch({ className, ...props }: ComponentProps<typeof RadixSwitch.Root>) {
  return <RadixSwitch.Root className={cn('ui-switch', className)} {...props}><RadixSwitch.Thumb className="ui-thumb" /></RadixSwitch.Root>
}

export function Avatar({ user = false, className, src }: { user?: boolean; className?: string; src?: string }) {
  return <RadixAvatar.Root className={cn('ui-avatar', className)}>
    {!user && <img src="./naiwa.png" alt="" />}
    {user && (src?.startsWith("data:image/png;base64,") ? <img src={src} alt="" /> : <Icon name="user" />)}
  </RadixAvatar.Root>
}

export function Badge({ className, ...props }: ComponentProps<'span'>) {
  return <span className={cn('ui-badge', className)} {...props} />
}

export function Toggle({ className, ...props }: ComponentProps<typeof RadixToggle.Root>) {
  return <RadixToggle.Root className={cn('ui-button ui-soft ui-toggle', className)} {...props} />
}

export function Checkbox({ className, ...props }: ComponentProps<typeof RadixCheckbox.Root>) {
  return <RadixCheckbox.Root className={cn('ui-checkbox', className)} {...props}>
    <RadixCheckbox.Indicator><Icon name="check" /></RadixCheckbox.Indicator>
  </RadixCheckbox.Root>
}

export function RadioGroup({ label, options, ...props }: ComponentProps<typeof RadixRadio.Root> & { label: string; options: { value: string; label: string }[] }) {
  return <RadixRadio.Root aria-label={label} className="ui-radio-group" {...props}>
    {options.map(option => <label key={option.value}>
      <RadixRadio.Item value={option.value} className="ui-radio"><RadixRadio.Indicator /></RadixRadio.Item>
      {option.label}
    </label>)}
  </RadixRadio.Root>
}

export function SearchInput({ className, ...props }: ComponentProps<'input'>) {
  return <div className={cn('ui-search', className)}><Icon name="search" /><Input type="search" {...props} /></div>
}
