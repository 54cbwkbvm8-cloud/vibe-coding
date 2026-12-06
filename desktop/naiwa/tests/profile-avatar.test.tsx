// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { ProfileAvatar, loadProfileAvatar } from '../src/components/profile-avatar'

const mock = vi.hoisted(() => ({ invoke: vi.fn() }))
vi.mock('@tauri-apps/api/core', () => ({ invoke: mock.invoke, isTauri: () => true }))

const preview = 'data:image/png;base64,aW1hZ2U='
const draft = { kind: 'draft', token: 'x'.repeat(32), width: 800, height: 400, preview }

beforeEach(() => mock.invoke.mockReset())
afterEach(cleanup)

it('starts a native pick and saves only the token plus square crop coordinates', async () => {
  const onChange = vi.fn()
  mock.invoke.mockResolvedValueOnce(draft).mockResolvedValueOnce({ kind: 'current', image: preview })
  render(<ProfileAvatar image={null} onChange={onChange} />)

  fireEvent.click(screen.getByRole('button', { name: '选择图片' }))
  expect(await screen.findByRole('dialog', { name: '裁剪头像' })).toBeTruthy()
  expect(mock.invoke).toHaveBeenNthCalledWith(1, 'profile_avatar', { request: { kind: 'pick' } })

  fireEvent.change(screen.getByRole('slider', { name: '缩放' }), { target: { value: '200' } })
  fireEvent.change(screen.getByRole('slider', { name: '水平位置' }), { target: { value: '25' } })
  fireEvent.click(screen.getByRole('button', { name: '保存头像' }))

  await waitFor(() => expect(onChange).toHaveBeenCalledWith(preview))
  expect(mock.invoke).toHaveBeenNthCalledWith(2, 'profile_avatar', {
    request: { kind: 'save', token: draft.token, crop: { x: 150, y: 100, edge: 200 } },
  })
})

it('discards a pending image on cancel and keeps the prior avatar', async () => {
  const onChange = vi.fn()
  mock.invoke.mockResolvedValueOnce(draft).mockResolvedValueOnce({ kind: 'dismissed' })
  render(<ProfileAvatar image={preview} onChange={onChange} />)
  fireEvent.click(screen.getByRole('button', { name: '选择图片' }))
  await screen.findByRole('dialog')
  fireEvent.click(screen.getByRole('button', { name: '取消' }))

  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  expect(mock.invoke).toHaveBeenNthCalledWith(2, 'profile_avatar', {
    request: { kind: 'discard', token: draft.token },
  })
  expect(onChange).not.toHaveBeenCalled()
  expect(screen.getByAltText('当前用户头像').getAttribute('src')).toBe(preview)
})

it('restores the default only after the native reset succeeds', async () => {
  const onChange = vi.fn()
  mock.invoke.mockResolvedValueOnce({ kind: 'current', image: null })
  render(<ProfileAvatar image={preview} onChange={onChange} />)

  fireEvent.click(screen.getByRole('button', { name: '恢复默认' }))

  await waitFor(() => expect(onChange).toHaveBeenCalledWith(null))
  expect(mock.invoke).toHaveBeenCalledWith('profile_avatar', { request: { kind: 'reset' } })
})

it('rejects non-PNG and remote renderer URLs from the reply', async () => {
  mock.invoke.mockResolvedValueOnce({ kind: 'current', image: 'https://example.invalid/image.png' })
  await expect(loadProfileAvatar()).rejects.toBe('protocol')
  mock.invoke.mockResolvedValueOnce({ kind: 'current', image: preview })
  await expect(loadProfileAvatar()).resolves.toBe(preview)
})
