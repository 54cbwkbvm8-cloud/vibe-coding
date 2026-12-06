import { expect, it } from 'vitest'
import capabilities from '../src-tauri/capabilities/main-window.json'
import config from '../src-tauri/tauri.conf.json'

it('authorizes only the app window and its explicitly listed operations', () => {
  expect(config.app.security.capabilities).toEqual(['main-window'])
  expect(capabilities.windows).toEqual(['main'])
  expect([...capabilities.permissions].sort()).toEqual([
    'allow-appearance-preferences', 'allow-profile-avatar', 'allow-attachment-manage', 'allow-chat-history', 'allow-ai-settings', 'allow-ai-cancel', 'allow-ai-save-key', 'allow-ai-start', 'allow-ai-status', 'allow-pet-demo', 'allow-window-options',
    'allow-window-policy', 'core:window:allow-close', 'core:window:allow-is-maximized',
    'core:window:allow-minimize', 'core:window:allow-start-dragging',
    'core:window:allow-start-resize-dragging', 'core:window:allow-toggle-maximize',
  ].sort())
  expect(capabilities).not.toHaveProperty('remote')
})

it('uses local production assets with no devtools or external connection directive', () => {
  const directives = new Map(config.app.security.csp.split(';').map(entry => {
    const [name, ...values] = entry.trim().split(' ')
    return [name, values]
  }))
  expect(directives.get('default-src')).toEqual(["'none'"])
  expect(directives.get('script-src')).toEqual(["'self'"])
  expect(directives.get('connect-src')).toEqual(['ipc:', 'http://ipc.localhost'])
  expect(directives.get('img-src')).toEqual(["'self'", 'data:'])
  expect(directives.get('frame-src')).toEqual(["'none'"])
  expect(config.build.frontendDist).toBe('../dist')
  expect(config.app.windows.every(window => !window.devtools)).toBe(true)
})
