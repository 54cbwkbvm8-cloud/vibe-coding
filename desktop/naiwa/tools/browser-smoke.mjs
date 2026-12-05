import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as delay } from 'node:timers/promises'

const [browser, output, mode] = process.argv.slice(2)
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
  const errors = []
  ws.addEventListener('message', ({ data }) => {
    const event = JSON.parse(data)
    if (event.method === 'Runtime.exceptionThrown') errors.push(event.params.exceptionDetails.text)
  })
  let id = 0
  const cdp = (method, params={}) => new Promise((resolve, reject) => {
    const key = ++id
    const timeout = setTimeout(() => {
      ws.removeEventListener('message', receive)
      reject(new Error(`Chromium did not respond to ${method}`))
    }, 15_000)
    function receive({ data }) {
      const response = JSON.parse(data)
      if (response.id !== key) return
      clearTimeout(timeout)
      ws.removeEventListener('message', receive)
      if (response.error) reject(new Error(response.error.message)); else resolve(response.result)
    }
    ws.addEventListener('message', receive)
    ws.send(JSON.stringify({ id: key, method, params }))
  })
  await cdp('Runtime.enable')
  const run = async expression => {
    const response = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.exception.description)
    return response.result.value
  }
  const click = async name => {
    const position = await wait(() => run(`(() => {
      const node = Array.from(document.querySelectorAll('button')).find(button =>
        button.textContent.trim() === ${JSON.stringify(name)} || button.getAttribute('aria-label') === ${JSON.stringify(name)});
      if (!node || node.disabled) return null;
      node.scrollIntoView({ block: 'nearest' });
      const bounds = node.getBoundingClientRect();
      const x = bounds.x + bounds.width / 2;
      const y = bounds.y + bounds.height / 2;
      return node.contains(document.elementFromPoint(x, y)) ? { x, y } : null;
    })()`), `clickable control: ${name}`)
    await cdp('Input.dispatchMouseEvent', { type: 'mousePressed', ...position, button: 'left', clickCount: 1 })
    await cdp('Input.dispatchMouseEvent', { type: 'mouseReleased', ...position, button: 'left', clickCount: 1 })
  }
  const size = (width, height, deviceScaleFactor=1) => cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile: false })
  async function capture(name) {
    await run('document.fonts.ready.then(() => true)')
    await run(`new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() =>
      Promise.allSettled(document.getAnimations().filter(a => Number.isFinite(a.effect.getTiming().iterations)).map(animation => animation.finished)).then(() => resolve(true)))))`)
    const { data } = await cdp('Page.captureScreenshot', { format: 'png' })
    await writeFile(join(output, name), Buffer.from(data, 'base64'))
  }
  const target = 'http://127.0.0.1:1420/'
  async function navigate(query) {
    await cdp('Page.navigate', { url: target + query })
    await wait(() => run(`location.href===${JSON.stringify(target + query)} && !!document.querySelector(".shell")`), 'app identity')
  }
  const key = async (key, code, keyCode, modifiers=0) => {
    for (const type of ['keyDown', 'keyUp']) {
      const text = type === 'keyDown' && code === 'Enter' && modifiers === 8 ? String.fromCharCode(13) : undefined
      await cdp('Input.dispatchKeyEvent', { type, key, code, windowsVirtualKeyCode: keyCode, modifiers, text })
    }
  }
  async function captureMotion(name, action) {
    const frames = []
    const start = performance.now()
    const readFrame = async () => {
      const { data } = await cdp('Page.captureScreenshot', { format: 'png' })
      const index = frames.length + 1
      const file = `${name}-${String(index).padStart(2, '0')}.png`
      frames.push({ file, elapsed_ms: Math.round(performance.now()-start) })
      await writeFile(join(output, file), Buffer.from(data, 'base64'))
    }
    await readFrame()
    const frameSampling = (async () => {
      while (performance.now()-start < 690 && frames.length < 18) await readFrame()
    })()
    await action()
    await frameSampling
    await writeFile(join(output, `${name}-times.json`), JSON.stringify(frames, null, 2))
  }

  if (mode === '--motion-preview') {
    await size(900, 670)
    await navigate('?theme=light&messages=0')
    await captureMotion('page', () => click('设置'))
    await wait(() => run('!!document.querySelector(".settings-nav")'), 'settings')
    await captureMotion('theme', () => click('深色'))
    await wait(() => run('document.documentElement.dataset.theme==="dark"'), 'dark theme')
    await click('当前对话')
    await wait(() => run('!!document.querySelector(".chat-pane textarea")'), 'chat editor')
    await captureMotion('composer', async () => {
      await run('document.querySelector("textarea").focus()')
      await cdp('Input.insertText', { text: ['合成输入第一行', '第二行内容', '第三行内容', '第四行内容'].join(String.fromCharCode(10)) })
    })
    await captureMotion('sidebar', () => click('切换侧栏'))
    assert.deepEqual(errors, [])
    console.log('PASS actual Chromium frame captures for page, theme, editor and sidebar')
  } else if (mode === '--settings-matrix') {
    const categories = ['通用', '外观', 'AI 模型', '工作模式', '快捷键', '语音', '桌宠', '个性化', '隐私与安全', '关于']
    for (const [width, layout] of [[1120, 'wide'], [490, 'narrow']]) {
      await size(width, 700)
      for (const [theme, option] of [['light', '浅色'], ['dark', '深色']]) {
        await navigate(`?theme=${theme}&messages=0`)
        if (layout === 'narrow') {
          await wait(() => run('!document.querySelector(".sidebar-slot")'), 'narrow layout')
          await click('切换侧栏')
          await wait(() => run('!!document.querySelector(".ui-drawer")'), 'narrow session drawer')
        }
        await click('设置')
        await wait(() => run('!!document.querySelector(".settings-nav")'), 'settings navigation')
        await click(option)
        for (const category of categories) {
          await click(category)
          await wait(() => run(`document.querySelector('.settings-heading h1')?.textContent===${JSON.stringify(category)}`), category)
          assert.ok(await run('document.documentElement.scrollWidth===innerWidth && document.querySelector(".settings-main").scrollWidth<=document.querySelector(".settings-main").clientWidth'), `${layout} ${theme} ${category}`)
          await capture(`${layout}-${theme}-${category}.png`)
        }
      }
    }
    assert.deepEqual(errors, [])
    console.log('PASS 40 browser setting views across both widths and themes')
  } else {
    await size(1120, 780)
    await navigate('?theme=light')
    assert.equal(await run('document.title'), '超级奶蛙助手')
    await wait(() => run('!!document.querySelector(".assistant table math, .assistant math")'), 'formula')
    assert.equal(await run('document.querySelectorAll(".assistant table tr").length'), 3)
    assert.ok(await run('!!document.querySelector(".hljs-keyword")'))
    await run('document.querySelector(".conversation").scrollTop=0')
    await capture('browser-chat-light.png')
    await run('document.querySelector(".conversation").scrollTop=document.querySelector(".conversation").scrollHeight')
    await capture('browser-code-math.png')
    console.log('PASS chat, GFM table, highlighted code and MathML')

    await click('设置')
    await wait(() => run('!!document.querySelector("[role=radio]")'), 'settings')
    await click('深色')
    await wait(() => run('document.documentElement.dataset.theme==="dark"'), 'explicit dark')
    await capture('browser-appearance-dark.png')
    await click('跟随系统')
    await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] })
    await wait(() => run('document.documentElement.dataset.theme==="dark"'), 'system dark')
    await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] })
    await wait(() => run('document.documentElement.dataset.theme==="light"'), 'system light')
    await run('document.querySelector("[role=switch]").click()')
    await wait(() => run('document.documentElement.dataset.reduceMotion==="yes"'), 'reduced motion')
    await click('深色')
    await navigate('')
    await wait(() => run('document.documentElement.dataset.theme==="dark" && document.documentElement.dataset.reduceMotion==="yes"'), 'saved appearance')
    console.log('PASS themes, live OS preference, persistence and reduced motion')

    await click('设置')
    await wait(() => run('!!document.querySelector(".settings-nav")'), 'settings category navigation')
    for (const category of ['通用', '外观', 'AI 模型', '工作模式', '快捷键', '语音', '桌宠', '个性化', '隐私与安全', '关于']) {
      await click(category)
      await wait(() => run(`document.querySelector('.settings-heading h1')?.textContent===${JSON.stringify(category)}`), category)
      await capture(`browser-settings-${category}.png`)
    }
    await click('基础组件')
    await wait(() => run('!!document.querySelector(".gallery-row")'), 'component gallery')
    await click('打开对话框')
    await wait(() => run('!!document.querySelector("[role=dialog]")'), 'modal')
    await capture('browser-dialog-dark.png')
    await key('Escape','Escape',27)
    await wait(() => run('!document.querySelector("[role=dialog]") && document.activeElement.textContent==="打开对话框"'), 'modal keyboard close and focus restore')
    await click('打开菜单')
    await wait(() => run('!!document.querySelector("[role=menuitem]")'), 'dropdown')
    await capture('browser-menu-dark.png')
    await key('Escape','Escape',27)
    await run(`document.querySelector('[aria-label="图标按钮示例"]').focus()`)
    await wait(() => run('!!document.querySelector("[role=tooltip]")'), 'keyboard tooltip')
    await capture('browser-tooltip-dark.png')
    await run('document.querySelector(".gallery").scrollTop=document.querySelector(".gallery").scrollHeight')
    await capture('browser-gallery-attachments.png')
    assert.ok(await run('!!document.querySelector(".attachment-chip")'))
    console.log('PASS 10 settings categories, gallery, modal focus, menu, tooltip and attachments')

    await click('当前对话')
    await wait(() => run('!!document.querySelector(".chat-pane textarea")'), 'chat editor')
    await capture('browser-chat-dark.png')
    for (const scale of [1, 1.25, 1.5, 2]) {
      await size(scale === 1 ? 470 : 1000, 680, scale)
      assert.equal(await run('devicePixelRatio'), scale)
      assert.ok(await run('document.documentElement.scrollWidth === innerWidth && document.querySelector("textarea").getBoundingClientRect().right < innerWidth'))
    }
    await size(470, 460)
    await wait(() => run('innerWidth === 470 && !document.querySelector(".sidebar-slot")'), 'compact layout ready')
    await run('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))))')
    await click('切换侧栏')
    await wait(() => run('!!document.querySelector("[role=dialog] .app-sidebar")'), 'narrow drawer')
    await capture('browser-drawer-narrow.png')
    await key('Escape','Escape',27)
    await wait(() => run('!document.querySelector("[role=dialog]") && document.activeElement.getAttribute("aria-label")==="切换侧栏"'), 'narrow drawer focus')
    await capture('browser-chat-narrow.png')
    console.log('PASS 100/125/150/200 browser DPR simulation, measured width and narrow navigation')

    await run(`(() => {const input=document.querySelector('textarea');input.focus();
      input.dispatchEvent(new CompositionEvent('compositionstart',{bubbles:true}));
      input.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',isComposing:true,bubbles:true}));
      input.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));})()`)
    assert.equal(await run('document.querySelectorAll("article").length'), 2)
    await run('document.querySelector("textarea").focus()')
    await cdp('Input.insertText', { text: '合成问题🐸' })
    await wait(() => run('document.querySelector("textarea").value==="合成问题🐸"'), 'draft contains Unicode')
    await key('Enter','Enter',13,8)
    assert.equal(await run('document.querySelector("textarea").value.charCodeAt(document.querySelector("textarea").value.length-1)===10'), true)
    await key('Enter','Enter',13)
    await wait(() => run('!!document.querySelector("button[aria-label=停止生成]")'), 'start stream')
    await wait(() => run('document.querySelector(".assistant:last-child").textContent.includes("浏览器离线演示")'), 'streamed reply')
    await click('停止生成')
    await wait(() => run('!document.querySelector("button[aria-label=停止生成]")'), 'restored composer')
    const before = await run('document.querySelector(".assistant:last-child .bubble")?.textContent ?? ""')
    await delay(500)
    assert.equal(await run('document.querySelector(".assistant:last-child .bubble")?.textContent ?? ""'), before)
    await click('切换侧栏')
    await wait(() => run('Boolean(document.querySelector("[role=dialog] .app-sidebar"))'), 'drawer available for new conversation')
    await click('新建对话')
    await wait(() => run('document.querySelectorAll("article").length===0 && Boolean(document.querySelector(".welcome-prompts"))'),
      'new conversation replaced the previous thread')
    assert.equal(await run('document.querySelectorAll("article").length'), 0)
    await capture('browser-welcome-narrow.png')
    console.log('PASS IME composition, Shift+Enter, stop, no late fragments and new chat')

    await size(1120, 780)
    await wait(() => run('Boolean(document.querySelector(".sidebar-slot")) && document.querySelectorAll(".conversation-nav").length===2'), 'two conversation list entries')
    await click('会话操作 新对话')
    await wait(() => run('Boolean(document.querySelector("[role=menuitem]"))'), 'conversation menu opened')
    await run('Array.from(document.querySelectorAll("[role=menuitem]")).find(el=>el.textContent==="重命名会话").click()')
    await wait(() => run('Boolean(document.querySelector("input[aria-label=会话标题]"))'), 'rename field opened')
    await run('document.querySelector("input[aria-label=会话标题]").select()')
    await cdp('Input.insertText', { text: '合成改名' })
    await click('保存标题')
    await wait(() => run('document.querySelector(".chat-header h1")?.textContent==="合成改名"'), 'renamed current conversation')
    await run('document.querySelector("input[aria-label=搜索会话]").focus()')
    await cdp('Input.insertText', { text: '合成改名' })
    await wait(() => run('document.querySelectorAll(".conversation-nav").length===1'), 'search filters other session')
    await capture('browser-session-search.png')
    console.log('PASS create, rename and search multiple browser conversations')

    const sendQuestion = async (question, count) => {
      await run('document.querySelector(".composer textarea").focus()')
      await cdp('Input.insertText', { text: question })
      await click('发送')
      await wait(() => run(`document.querySelectorAll('article.message').length===${count} &&
        !document.querySelector('button[aria-label="停止生成"]')`), 'question finished')
    }
    await sendQuestion('合成首问', 2)
    await sendQuestion('合成追问', 4)
    await click('编辑消息')
    await wait(() => run('!!document.querySelector("textarea[aria-label=修改问题]")'), 'edit form opened')
    await run('document.querySelector("textarea[aria-label=修改问题]").select()')
    await cdp('Input.insertText', { text: '合成修订' })
    await capture('browser-edit-message.png')
    await click('发送修改')
    await wait(() => run('document.querySelectorAll("article.message").length===2 && document.querySelector(".message.user").textContent.includes("合成修订") && !document.querySelector("button[aria-label=停止生成]")'), 'edited turn replaced later messages')
    await click('重新生成或重试')
    await wait(() => run('!!document.querySelector("[role=dialog]")'), 'regenerate confirmation')
    await click('确认')
    await wait(() => run('!!document.querySelector("button[aria-label=停止生成]")'), 'regeneration started')
    await wait(() => run('!document.querySelector("button[aria-label=停止生成]") && document.querySelectorAll("article.message").length===2'), 'regeneration completed without a duplicate turn')
    await click('删除消息')
    await wait(() => run('!!document.querySelector("[role=dialog]")'), 'delete message confirmation')
    await click('确认')
    await wait(() => run('document.querySelectorAll("article.message").length===0'), 'removed turn')
    await run('document.querySelector(".composer textarea").focus()')
    await cdp('Input.insertText', { text: '即将删除会话的草稿' })
    await click('会话操作 合成改名')
    await wait(() => run('!!document.querySelector("[role=menuitem]")'), 'delete conversation menu')
    await run('Array.from(document.querySelectorAll("[role=menuitem]")).find(el=>el.textContent==="删除会话").click()')
    await wait(() => run('!!document.querySelector("[role=dialog]")'), 'delete conversation confirmation')
    await capture('browser-delete-conversation.png')
    await click('确认')
    await wait(() => run('!document.querySelector("[role=dialog]") && document.querySelectorAll(".conversation-nav").length===0'), 'deleted conversation absent from search')
    assert.equal(await run('document.querySelector(".composer textarea").value'), '')
    console.log('PASS edit a prior turn, truncate later context, regenerate, delete a turn and delete a conversation')
    if (mode === '--m4-functional') {
      assert.deepEqual(errors, [])
      await writeFile(join(output, 'functional-result.json'), JSON.stringify({ classification: 'PASS', groups: 7, browser: 'Chromium' }) + '\n')
    } else {

      const measurements = []
      for (const count of [10, 50, 100, 300]) {
        const trials = []
        for (let trial = 0; trial < 3; trial++) {
          await navigate(`?messages=${count}&trial=${trial}`)
          await wait(() => run(`document.querySelectorAll('article').length===${count} && document.querySelectorAll('math').length===${count}`), 'fully rendered conversation')
          await run('document.querySelector(".conversation").scrollTop=0')
          await wait(() => run('!!document.querySelector("button[aria-label=回到底部]")'), 'reading-away state')
          const sample = await run(`new Promise(resolve => {
            const scroller=document.querySelector('.conversation'); const intervals=[]; let previous;
            function frame(now) {
              if(previous!==undefined) intervals.push(now-previous);
              previous=now; scroller.scrollTop+=24;
              if(intervals.length<50)requestAnimationFrame(frame); else resolve({
                count:${count}, paint:performance.getEntriesByName('first-contentful-paint')[0]?.startTime ?? null,
                frame_median:intervals.sort((a,b)=>a-b)[25], frame_p95:intervals[47]
              });
            }
            requestAnimationFrame(frame);
          })`)
          trials.push(sample)
        }
        measurements.push({ count, trials })
        await click('回到底部')
        await wait(() => run('!document.querySelector("button[aria-label=回到底部]")'), 'latest reply')
      }
      await navigate('?messages=0')
      await click('设置')
      await wait(() => run('!!document.querySelector("[role=switch]")'), 'appearance for motion')
      await run('document.querySelector("[role=switch]").click()')
      await wait(() => run('document.documentElement.dataset.reduceMotion==="no"'), 'motion restored')
      const times = []
      for (const [name, check] of [['浅色', 'document.documentElement.dataset.theme==="light"'],
        ['深色', 'document.documentElement.dataset.theme==="dark"'], ['当前对话', '!!document.querySelector(".chat-pane")']]) {
        const started = performance.now()
        await click(name)
        await wait(() => run(check), name)
        times.push({ action: name, observation_upper_ms: Number((performance.now()-started).toFixed(1)) })
      }
      // Interrupt the live sidebar transition twice and measure its final position.
      await run(`(() => {const button=document.querySelector('[aria-label="切换侧栏"]');
        button.click(); setTimeout(() => button.click(),32); setTimeout(() => button.click(),65);})()`)
      await wait(() => run('document.querySelector(".sidebar-slot").dataset.open==="false" && document.querySelector(".sidebar-slot").getBoundingClientRect().width===0'), 'interrupted sidebar asserted closed')
      await click('切换侧栏')
      await wait(() => run('document.querySelector(".sidebar-slot").getBoundingClientRect().width>=223'), 'sidebar restored')
      await writeFile(join(output, 'browser-transition-observations.json'), JSON.stringify(times, null, 2))
      console.log('PASS sidebar transition interruption and timed visible page/theme changes')
      await writeFile(join(output, 'browser-performance.json'), JSON.stringify(measurements, null, 2))
      assert.deepEqual(errors, [])
      console.log('PASS 10/50/100/300 message renders, scrolling and no browser exceptions')
    }
  }
} finally {
  ws?.close()
  if (child.exitCode === null) { const close = new Promise(resolve => child.once('close', resolve)); child.kill('SIGTERM'); await close }
  await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 })
}
