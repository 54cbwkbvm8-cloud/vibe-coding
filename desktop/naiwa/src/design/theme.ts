import tokens from '../../../../app/src/ai_quiz_overlay/ui/design/tokens.json'

export type Theme = 'light' | 'dark' | 'system'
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
