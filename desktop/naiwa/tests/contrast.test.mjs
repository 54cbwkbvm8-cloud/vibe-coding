import { expect, it } from 'vitest'
import { readFileSync } from 'node:fs'

const css = readFileSync(new URL('../src/design/tokens.css', import.meta.url), 'utf8')

function luminance(value) {
  const hex = value.length === 4 ? '#' + [...value.slice(1)].map(digit => digit.repeat(2)).join('') : value
  const [r, g, b] = [1, 3, 5].map(i => {
    const channel = Number.parseInt(hex.slice(i, i + 2), 16) / 255
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  return .2126 * r + .7152 * g + .0722 * b
}

function contrast(first, second) {
  const values = [luminance(first), luminance(second)].sort((a, b) => b - a)
  return (values[0] + .05) / (values[1] + .05)
}

it.each(['light', 'dark'])('meets foreground contrast in the %s theme', theme => {
  const block = css.split(':root[data-theme=dark]')[theme === 'dark' ? 1 : 0]
  const tokens = new Map(Array.from(block.matchAll(/--app-([\w-]+): (#[a-f\d]{3,6});/g), ([, name, value]) => [name, value]))
  for (const [text, surface, threshold] of [
    ['text', 'canvas', 4.5], ['muted', 'panel', 4.5], ['muted-more', 'rail', 4.5],
    ['focus', 'panel', 3], ['text', 'active', 7], ['on-primary', 'primary', 4.5], ['danger', 'danger-bg', 4.5],
  ]) {
    expect(contrast(tokens.get(text), tokens.get(surface)), `${text} on ${surface}`).toBeGreaterThanOrEqual(threshold)
  }
})
