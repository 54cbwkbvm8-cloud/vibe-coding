// @vitest-environment jsdom
import { expect, it } from 'vitest'
import { resolveTheme, setDesignTokens } from '../src/design/theme'

it('resolves the system preference and honours explicit themes', () => {
  expect(resolveTheme('system', true)).toBe('dark')
  expect(resolveTheme('system', false)).toBe('light')
  expect(resolveTheme('light', true)).toBe('light')
})

it('applies different legacy token sets and reduced motion state', () => {
  setDesignTokens('dark', true)
  const root = document.documentElement
  const dark = root.style.getPropertyValue('--surface')
  expect(root.dataset.theme).toBe('dark')
  expect(root.dataset.reduceMotion).toBe('yes')
  setDesignTokens('light', false)
  expect(dark).not.toBe(root.style.getPropertyValue('--surface'))
  expect(root.dataset.reduceMotion).toBe('no')
})
