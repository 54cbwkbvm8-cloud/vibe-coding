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

it('stores only appearance and falls back safely for malformed or unavailable data', async () => {
  const { readAppearance, saveAppearance } = await import('../src/design/theme')
  const storage = new Map<string, string>()
  const client = { setItem: (key: string, value: string) => storage.set(key, value), getItem: (key: string) => storage.get(key) ?? null }
  saveAppearance(client, 'dark', true)
  expect([...storage.values()].map(value => JSON.parse(value))).toEqual([{ theme: 'dark', reduced: true }])
  expect(readAppearance(client)).toEqual({ theme: 'dark', reduced: true })
  expect(readAppearance({ getItem: () => '{' })).toEqual({ theme: 'system', reduced: false })
  expect(readAppearance({ getItem: () => { throw new Error('blocked') } })).toEqual({ theme: 'system', reduced: false })
})
