// @vitest-environment jsdom
import { act, cleanup, renderHook } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { manageAttachments, type Attachment } from '../src/desktop/api'
import { describeAttachment, useAttachments } from '../src/state/use-attachments'

vi.mock('../src/desktop/api', async importOriginal => ({
  ...await importOriginal<typeof import('../src/desktop/api')>(),
  manageAttachments: vi.fn(),
}))

const image: Attachment = {
  id: 1, name: '合成图片.png', state: 'ok', reason: null, kind: 'image', size_bytes: 150,
  estimated_tokens: 30, truncated: false, preview: 'image/png', estimated_cny: null, pricing_date: null,
}

afterEach(() => { cleanup(); vi.resetAllMocks() })

it('labels the metadata sent for images', () => {
  expect(describeAttachment(image)).toBe('仅发送图片文件信息')
})

it('never submits an approval that finishes after the attachment list is cleared', async () => {
  let finishAuthorization!: (items: Attachment[]) => void
  const authorize = new Promise<Attachment[]>(resolve => { finishAuthorization = resolve })
  vi.mocked(manageAttachments).mockImplementation(action => {
    if (action.kind === 'choose') return Promise.resolve([image])
    if (action.kind === 'authorize') return authorize
    return Promise.resolve([])
  })
  const { result } = renderHook(() => useAttachments(vi.fn()))
  await act(() => result.current.choose())
  const submit = vi.fn(() => true)
  const approval = result.current.approve(submit)
  await act(() => result.current.clear())
  await act(async () => { finishAuthorization([image]); await approval })
  expect(submit).not.toHaveBeenCalled()
  expect(result.current.items).toEqual([])
})
