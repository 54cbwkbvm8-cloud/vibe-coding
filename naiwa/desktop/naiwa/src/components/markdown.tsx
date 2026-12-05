import katex from 'katex'
import { createLowlight } from 'lowlight'
import javascript from 'highlight.js/lib/languages/javascript'
import python from 'highlight.js/lib/languages/python'
import rust from 'highlight.js/lib/languages/rust'
import typescript from 'highlight.js/lib/languages/typescript'
import { memo, useState, type ReactNode } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import { Icon } from './icons'
import { Button } from './ui/controls'

const highlighter = createLowlight({ javascript, typescript, python, rust })
highlighter.registerAlias({ javascript: ['js'], typescript: ['ts'], python: ['py'], rust: ['rs'] })
const elements = ['p', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'strong', 'em', 's', 'del', 'pre', 'code', 'blockquote', 'hr', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'a', 'sup']
const plugins = [remarkGfm, remarkMath]

export function CopyAction({ text, label }: { text: string; label: string }) {
  const [feedback, setFeedback] = useState('')
  return <span className="copy-action">
    <Button variant="ghost" aria-label={label} onClick={() => {
      setFeedback('')
      void (async () => {
        try {
          await navigator.clipboard.writeText(text)
          setFeedback('已复制')
        } catch { setFeedback('无法复制，请选中文字后复制') }
      })()
    }}><Icon name={feedback === '已复制' ? 'check' : 'copy'} />{feedback === '已复制' ? feedback : '复制'}</Button>
    <span role="status" className={feedback.startsWith('无法') ? 'copy-error' : 'sr-only'}>{feedback}</span>
  </span>
}

type HighlightNode = ReturnType<typeof highlighter.highlight>['children'][number]
function highlightNode(node: HighlightNode, index: number): ReactNode {
  if (node.type === 'text') return node.value
  if (node.type === 'element') return <span key={index} className={(node.properties.className as string[] | undefined)?.join(' ')}>{node.children.map(highlightNode)}</span>
  return null
}

export const CodeBlock = memo(function CodeBlock({ text, language }: { text: string; language: string }) {
  const safeLanguage = /^[a-z0-9_+-]{1,18}$/i.test(language) ? language.toLowerCase() : ''
  const contents = safeLanguage && text.length <= 16000 && highlighter.registered(safeLanguage)
    ? highlighter.highlight(safeLanguage, text).children.map(highlightNode) : text
  return <div className="code-block"><div className="code-heading"><span>{safeLanguage || '代码'}</span><CopyAction label="复制代码" text={text} /></div>
    <pre tabIndex={0} aria-label={safeLanguage ? `${safeLanguage} 代码` : '代码'}><code>{contents}</code></pre>
  </div>
})

function renderMath(text: string, display: boolean) {
  if (text.length > 1200) return null
  try {
    return katex.renderToString(text, { displayMode: display, output: 'mathml', trust: false, maxExpand: 64, maxSize: 12 })
  } catch { return null }
}

export function MathBlock({ text, display }: { text: string; display: boolean }) {
  const math = renderMath(text, display)
  // KaTeX emits MathML from escaped TeX. Raw message HTML never reaches this boundary.
  return math ? <span className={display ? 'math-block' : 'math-inline'} dangerouslySetInnerHTML={{ __html: math }} /> : <code>{text}</code>
}

function linkUrl(value: string) {
  if (!/^https:\/\//i.test(value) || value.length > 2048) return ''
  try {
    const url = new URL(value)
    return !url.username && !url.password ? url.href : ''
  } catch { return '' }
}

const components: Components = {
  a: ({ href, children }) => href ? <span className="markdown-link" title={href}>{children}</span> : <>{children}</>,
  pre: ({ node, children }) => {
    const code = node?.children.find(child => child.type === 'element' && child.tagName === 'code')
    if (!code || code.type !== 'element') return <pre>{children}</pre>
    const text = code.children.map(child => child.type === 'text' ? child.value : '').join('').replace(/\n$/, '')
    const classes = Array.isArray(code.properties.className) ? code.properties.className.map(String) : []
    if (classes.includes('math-display')) return <MathBlock text={text} display />
    return <CodeBlock text={text} language={classes.find(value => value.startsWith('language-'))?.slice(9) ?? ''} />
  },
  code: ({ className, children }) => className?.split(' ').includes('math-inline')
    ? <MathBlock text={String(children)} display={false} /> : <code>{children}</code>,
  table: ({ children }) => <div className="table-scroll" tabIndex={0} aria-label="表格"><table>{children}</table></div>,
}

export default memo(function MarkdownRenderer({ text }: { text: string }) {
  return <div className="markdown"><ReactMarkdown skipHtml allowedElements={elements} urlTransform={linkUrl}
    remarkPlugins={plugins} components={components}>{text}</ReactMarkdown></div>
})
