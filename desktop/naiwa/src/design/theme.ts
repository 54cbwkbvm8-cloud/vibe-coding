import tokens from '../../../../app/src/ai_quiz_overlay/ui/design/tokens.json'

export type Theme = 'light' | 'dark' | 'system'
export type Emphasis = 'light' | 'lighter' | 'faint'
export type Appearance = { schema_version: 1; theme: Theme; reduced: boolean; emphasis: Emphasis; font_scale: number }
export const themes: [Theme, string][] = [['light', '浅色'], ['dark', '深色'], ['system', '跟随系统']]

export function resolveTheme(theme: Theme, systemDark: boolean) {
  return theme === 'system' ? (systemDark ? 'dark' : 'light') : theme
}

export function setDesignTokens(mode: 'light' | 'dark', reduced: boolean) {
  const root = document.documentElement
  for (const [key, value] of Object.entries(tokens.color[mode])) root.style.setProperty(`--${key}`, value)
  root.style.setProperty('--radius', `${tokens.radius.base}px`)
  root.dataset.theme = mode
  root.dataset.reduceMotion = reduced ? 'yes' : 'no'
}

const preferencesKey = 'naiwa.appearance.v1'

export function readAppearance(storage: Pick<Storage, 'getItem'>): { theme: Theme; reduced: boolean } {
  try {
    const value = JSON.parse(storage.getItem(preferencesKey) ?? 'null') as { theme?: unknown; reduced?: unknown } | null
    const theme = value?.theme
    return { theme: theme === 'light' || theme === 'dark' ? theme : 'system', reduced: value?.reduced === true }
  } catch {
    return { theme: 'system', reduced: false }
  }
}

export function saveAppearance(storage: Pick<Storage, 'setItem'>, theme: Theme, reduced: boolean) {
  try { storage.setItem(preferencesKey, JSON.stringify({ theme, reduced })) } catch { /* Optional persistence. */ }
}

export function initialAppearance() {
  const preferences = readAppearance(window.localStorage)
  const override = import.meta.env.DEV ? new URLSearchParams(location.search).get('theme') : null
  return { ...preferences, theme: override === 'light' || override === 'dark' ? override : preferences.theme } as const
}
