import { cva, type VariantProps } from 'class-variance-authority'
import { Avatar as RadixAvatar, Slot, Switch as RadixSwitch } from 'radix-ui'
import type { ComponentProps } from 'react'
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

export function Avatar() {
  return <RadixAvatar.Root className="ui-avatar">
    <RadixAvatar.Image src="./naiwa.png" alt="" />
    <RadixAvatar.Fallback aria-hidden="true">蛙</RadixAvatar.Fallback>
  </RadixAvatar.Root>
}

export function Badge({ className, ...props }: ComponentProps<'span'>) {
  return <span className={cn('ui-badge', className)} {...props} />
}
