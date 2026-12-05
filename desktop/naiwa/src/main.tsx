import { createRoot } from 'react-dom/client'
import { initialAppearance, resolveTheme, setDesignTokens } from './design/theme'
import { App } from './pages/app'
import './style.css'

const root = document.getElementById('root')
if (!root) throw new Error('Missing application root')
const appearance = initialAppearance()
setDesignTokens(resolveTheme(appearance.theme, matchMedia('(prefers-color-scheme: dark)').matches),
  appearance.reduced || matchMedia('(prefers-reduced-motion: reduce)').matches)
createRoot(root).render(<App />)
