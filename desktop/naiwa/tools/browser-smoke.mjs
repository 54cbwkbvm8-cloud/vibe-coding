import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const [browser, output] = process.argv.slice(2)
assert(browser && output)
const profile = await mkdtemp(join(tmpdir(), 'naiwa-m1-browser-'))
await mkdir(output, { recursive: true })
const child = spawn(browser, ['--headless=new', '--disable-background-networking', '--no-first-run', '--remote-debugging-port=0', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' })
async function wait(check, message) {
  for (let i = 0; i < 180; i++) {
    const value = await check().catch(error => { if (error.code !== 'ENOENT') throw error })
    if (value) return value
    await delay(30)
  }
  throw new Error(message)
}
let ws
try {
  const port = (await wait(() => readFile(join(profile, 'DevToolsActivePort'), 'utf8'), 'browser debug port')).split('\n')[0]
  const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
  const page = targets.find(entry => entry.type === 'page' && entry.url === 'about:blank')
  assert(page)
  ws = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    ws.addEventListener('open', resolve, { once: true }); ws.addEventListener('error', reject, { once: true })
  })
  let id = 0
  const cdp = (method, params={}) => new Promise((resolve, reject) => {
    const key = ++id
    function receive({ data }) {
      const response = JSON.parse(data)
      if (response.id !== key) return
      ws.removeEventListener('message', receive)
      if (response.error) reject(new Error(response.error.message)); else resolve(response.result)
    }
    ws.addEventListener('message', receive)
    ws.send(JSON.stringify({ id: key, method, params }))
  })
  const run = async expression => {
    const response = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception.description)
    return response.result.value
  }
  const click = async name => {
    const position = await run(`(() => {
      const node = Array.from(document.querySelectorAll('button')).find(button =>
        button.textContent.trim() === ${JSON.stringify(name)} || button.getAttribute('aria-label') === ${JSON.stringify(name)});
      if (!node) return null;
      node.scrollIntoView({ block: 'nearest' });
      const bounds = node.getBoundingClientRect();
      return { x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2 };
    })()`)
    assert(position, name)
    await cdp('Input.dispatchMouseEvent', { type: 'mousePressed', ...position, button: 'left', clickCount: 1 })
    await cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', ...position, button: 'left', clickCount: 1 })
  }
  const size = (width, height, deviceScaleFactor=1) => cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false })
  async function capture(name) {
    await run('document.fonts.ready.then(() => true)')
    await run(`new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() =>
      Promise.allSettled(document.getAnimations().map(animation => animation.finished)).then(() => resolve(true)))))`)
    const { data } = await cdp('Page.captureScreenshot', { format: 'png' })
    await writeFile(join(output, name), Buffer.from(data, 'base64'))
  }
  await size(1000, 700)
  await cdp('Page.navigate', { url: 'http://127.0.0.1:1420/?theme=light' })
  await wait(() => run('!!document.querySelector(".assistant h3")'), 'Markdown heading')
  assert.equal(await run('document.querySelectorAll(".assistant li").length'), 2)
  await capture('browser-chat-light.png')
  console.log('PASS chat and Markdown in browser')

  await click('设置')
  await wait(() => run('!!document.querySelector("[role=tab]")'), 'settings')
  await click('深色')
  await wait(() => run('document.documentElement.dataset.theme==="dark"'), 'explicit dark')
  await click('跟随系统')
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] })
  await wait(() => run('document.documentElement.dataset.theme==="light"'), 'system light')
  await run('document.querySelector("[role=switch]").click()')
  await wait(() => run('document.documentElement.dataset.reduceMotion==="yes"'), 'reduced motion')
  await click('深色')
  await capture('browser-settings-dark.png')
  console.log('PASS themes and reduced motion in browser')

  await click('基础组件')
  await wait(() => run('!!document.querySelector(".gallery-row")'), 'component gallery')
  await click('打开对话框')
  await wait(() => run('!!document.querySelector("[role=dialog]")'), 'modal')
  await cdp('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 })
  await wait(() => run('!document.querySelector("[role=dialog]")'), 'modal keyboard close')
  await capture('browser-gallery-dark.png')
  console.log('PASS gallery and dialog keyboard interaction in browser')

  await click('当前对话')
  await wait(() => run('!!document.querySelector("textarea")'), 'chat editor')
  for (const scale of [1, 1.25, 1.5, 2]) {
    await size(scale === 1 ? 470 : 1000, 680, scale)
    assert.equal(await run('devicePixelRatio'), scale)
    assert.ok(await run('document.documentElement.scrollWidth === innerWidth && document.querySelector("textarea").getBoundingClientRect().right < innerWidth'))
  }
  await size(470, 680)
  assert.ok(await run(`[...document.querySelectorAll('aside .nav')].every(node =>
    getComputedStyle(node).whiteSpace === 'nowrap' && node.scrollWidth <= node.clientWidth)`))
  await capture('browser-chat-narrow.png')
  console.log('PASS four browser DPR values and responsive width')

  await run(`(() => {const input=document.querySelector('textarea');
    input.focus();
    input.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}));})()`)
  assert.equal(await run('document.querySelectorAll("article").length'), 2)
  await cdp('Input.insertText', { text: '合成问题🐸' })
  for (const type of ['keyDown', 'keyUp']) await cdp('Input.dispatchKeyEvent', { type, key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13 })
  await wait(() => run('!!document.querySelector("button[aria-label=停止生成]")'), 'start stream')
  await wait(() => run('document.querySelector(".assistant:last-child").textContent.includes("浏览器离线演示")'), 'streamed reply')
  const before = await run('document.querySelector("button[aria-label=停止生成]").click(); document.querySelector(".assistant:last-child").textContent')
  await delay(500)
  assert.equal(await run('document.querySelector(".assistant:last-child").textContent'), before)
  await click('新建对话')
  assert.equal(await run('document.querySelectorAll("article").length'), 0)
  console.log('PASS IME composition guard, Enter, streaming, stop and new chat in browser')
} finally {
  ws?.close()
  if (child.exitCode === null) { const close = new Promise(resolve => child.once('close', resolve)); child.kill('SIGTERM'); await close }
  await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 })
}
