import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const [browser, output] = process.argv.slice(2)
assert(browser && output)
const profile = await mkdtemp(join(tmpdir(), 'naiwa-m0-browser-'))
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
  const click = name => run(`Array.from(document.querySelectorAll('button')).find(x=>x.textContent.trim()===${JSON.stringify(name)}).click()`)
  const size = (width, height, deviceScaleFactor=1) => cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false })
  async function capture(name) {
    await run('document.fonts.ready.then(() => true)')
    await run(`new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() =>
      Promise.allSettled(document.getAnimations().map(animation => animation.finished)).then(() => resolve(true)))))`)
    const { data } = await cdp('Page.captureScreenshot', { format: 'png' })
    await writeFile(join(output, name), Buffer.from(data, 'base64'))
  }
  await size(1000, 700)
  await cdp('Page.navigate', { url:'http://127.0.0.1:1425/?theme=light' })
  await wait(() => run('!!document.querySelector(".assistant h3")'), 'Markdown heading')
  assert.equal(await run('document.querySelectorAll(".assistant li").length'),2)
  await capture('chat-light-100.png')
  console.log('PASS branded chat and Markdown heading/list')
  await click('设置')
  await wait(() => run('!!document.querySelector(".setting")'), 'settings')
  await run('document.querySelector("input[value=dark]").click()')
  assert.equal(await run('document.documentElement.dataset.theme'),'dark')
  await size(1000,700,2)
  await capture('settings-dark-200.png')
  await run('document.querySelector("input[value=system]").click()')
  for (const mode of ['dark','light']) {
    await cdp('Emulation.setEmulatedMedia',{features:[{name:'prefers-color-scheme',value:mode}]})
    await wait(() => run(`document.documentElement.dataset.theme === '${mode}'`),'system theme')
  }
  await run('document.querySelector("input[value=dark]").click(); document.querySelector("input[type=checkbox]").click()')
  assert.equal(await run('document.documentElement.dataset.reduceMotion'),'yes')
  console.log('PASS settings, light/dark/system theme and reduced motion')
  await click('线程与进程')
  await wait(() => run('!!document.querySelector("textarea")'), 'chat')
  await capture('chat-dark-200.png')
  for (const scale of [1,1.25,1.5,2]) {
    await size(scale===1 ? 470 : 1000,680,scale)
    assert.equal(await run('devicePixelRatio'),scale)
    assert.ok(await run('document.documentElement.scrollWidth === innerWidth && document.querySelector("textarea").getBoundingClientRect().right < innerWidth'))
  }
  await size(470,680); await capture('chat-dark-narrow.png')
  console.log('PASS 100/125/150/200 percent device ratios and narrow layout')
  await run(`(() => {const input=document.querySelector('textarea');
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(input,'合成问题');
    input.dispatchEvent(new Event('input',{bubbles:true}));
    input.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true})); input.focus()})()`)
  assert.equal(await run('document.querySelectorAll("article").length'),2)
  for (const type of ['keyDown','keyUp']) await cdp('Input.dispatchKeyEvent',{type,key:'Enter',code:'Enter',windowsVirtualKeyCode:13})
  await wait(() => run('!!document.querySelector("button[aria-label=停止生成]")'), 'start stream')
  await wait(() => run('document.querySelector(".assistant:last-child").textContent.includes("示例回答")'), 'streamed reply')
  const before = await run('document.querySelector("button[aria-label=停止生成]").click(); document.querySelector(".assistant:last-child").textContent')
  await delay(850)
  assert.equal(await run('document.querySelector(".assistant:last-child").textContent'),before)
  await click('新建对话'); assert.equal(await run('document.querySelectorAll("article").length'),0)
  console.log('PASS synthetic IME composition guard, Enter, stop and new chat')
  await click('设置'); await wait(()=>run('!!document.querySelector("input[type=checkbox]")'),'settings checkbox')
  await run('document.querySelector("input[type=checkbox]").click()')
  await size(1000,700)
  const times = await run(`new Promise(resolve=>{ const values=[]; let previous;
    document.querySelectorAll('aside button')[1].click();
    function step(now) {if(previous!==undefined) values.push(now-previous); previous=now;
      if(values.length===45) resolve(values); else requestAnimationFrame(step)} requestAnimationFrame(step) })`)
  const sorted = times.toSorted((a,b)=>a-b)
  console.log(JSON.stringify({check:'headless_browser_raf',platform:process.platform,frames:45,median_ms:sorted[22],p95_ms:sorted[42],max_ms:sorted.at(-1)}))
} finally {
  ws?.close()
  if (child.exitCode === null) { const close = new Promise(resolve=>child.once('close',resolve)); child.kill('SIGTERM'); await close }
  await rm(profile,{recursive:true,force:true})
}
