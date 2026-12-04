import { defineConfig } from 'eslint/config'
import tseslint from 'typescript-eslint'
import reactHooks from 'eslint-plugin-react-hooks'

export default defineConfig(
  { ignores: ['dist/**', 'src-tauri/**'] },
  { files: ['src/**/*.{ts,tsx}', 'tests/**/*.{ts,tsx}'], extends: [tseslint.configs.recommended] },
  { files: ['src/**/*.tsx'], plugins: { 'react-hooks': reactHooks }, rules: reactHooks.configs.recommended.rules },
)
