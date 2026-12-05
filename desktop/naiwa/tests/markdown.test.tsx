// @vitest-environment jsdom
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, it } from 'vitest'
import Markdown from '../src/components/markdown'

afterEach(cleanup)

it('renders GFM tables, code tokens and MathML', () => {
  const { container } = render(<Markdown text={'| 名称 | 值 |\n| --- | --- |\n| 基础 | 2 |\n\n代码 \n\n```python\nreturn 2\n```\n\n$x^2$\n\n$$\n\\frac{1}{2}\n$$'} />)
  expect(screen.getByRole('table')).toBeTruthy()
  expect(screen.getByRole('button', { name: '复制代码' })).toBeTruthy()
  expect(container.querySelector('.hljs-keyword')?.textContent).toBe('return')
  expect(container.querySelectorAll('math')).toHaveLength(2)
})

it('blocks raw HTML, resource loads, active links and trusted TeX commands', () => {
  const { container } = render(<Markdown text={'<img src="https://private.invalid/a" onerror="alert(1)">\n\n![x](https://private.invalid/a) [危险](javascript:alert) [本地](file:///C:/secret) [查看](https://example.org)\n\n$\\href{https://private.invalid}{x}$\n\n```js\nconst x = "<svg onload=alert(1)>"\n```'} />)
  expect(container.querySelector('img, a, iframe, svg[onload], [href], [src]')).toBeNull()
  expect(screen.getByText('查看').getAttribute('title')).toBe('https://example.org/')
  expect(container.querySelector('.code-block pre')?.textContent).toContain('<svg onload=alert(1)>')
})
