// Optional Playwright smoke test. Starts a fresh fixture-only server on loopback.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { spawn, execFileSync } = require('node:child_process')
const { chromium, webkit } = require('playwright')
const source = path.resolve(__dirname, '..')
const python = process.env.PYTHON || 'python3'
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'panda-ui-'))
const port = Number(process.env.TEST_PORT || 8877)
const origin = 'http://127.0.0.1:' + port
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('PANDA_')))
env.PANDA_HOME = dir
const flags = { cwd: source, env }
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function smoke(browser, mobile) {
  const page = await browser.newPage({
    viewport: mobile ? { width: 390, height: 844 } : { width: 1440, height: 818 },
  })
  page.setDefaultTimeout(7000)
  const problems = []
  page.on('pageerror', (e) => problems.push(e.message))
  page.on('request', (r) => {
    if (!r.url().startsWith(origin) && !r.url().startsWith('blob:') && !r.url().startsWith('data:'))
      problems.push(r.url())
  })
  page.on('response', (r) => {
    if (r.status() >= 400) problems.push(r.status() + ' ' + r.url())
  })
  const loc = (s) => page.locator(s)
  const click = async (s) => {
    if (process.env.DEBUG_UI) console.log('click', s)
    await loc(s).first().click()
  }
  async function fits() {
    assert.ok(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
      'page overflow',
    )
  }
  await page.goto(origin)
  await loc('.role').first().waitFor()
  await fits()
  await click('.role:nth-child(2)')
  await click('#plan')
  const inputs = loc('.planning-field input')
  await inputs.first().fill('Amber Bay')
  await inputs.last().fill('2 days')
  await click('[data-format=ideas]')
  await loc('.idea').first().waitFor()
  const dateInput = loc('.selection input[type=date]')
  const content = loc('.ideas')
  assert.match(await content.textContent(), /Confirm the entry slot/)
  await dateInput.fill('2099-01-01')
  assert.doesNotMatch(await content.textContent(), /Confirm the entry slot/)
  await dateInput.fill('')
  assert.match(await content.textContent(), /Confirm the entry slot/)
  assert.equal(await loc('.idea').count(), 4)
  await click('.idea summary')
  assert.ok(await loc('.idea details[open]').count())
  await click('.idea summary')
  await click('.select-place')
  await fits()
  await click('.selection .primary')
  await loc('.trip-tools').waitFor()
  assert.equal(await loc('.stop').count(), 3)
  assert.equal(await loc('.day-box').count(), 2)
  const last = '.turn:last-child '
  const bar = last + '.trip-tools button'
  await click(last + '.result-bar button')
  await loc('.map-row').first().waitFor()
  assert.equal(await loc('.map-row').count(), 3)
  assert.equal(await loc('.stop-marker').count(), 2)
  await click('.day-pill:nth-child(2)')
  assert.equal(await loc('.map-row').count(), 2)
  await click('#close')
  await loc(bar).nth(2).click()
  assert.equal(await loc('.stop-index').first().textContent(), '01')
  await loc(bar).nth(2).click()
  await loc(bar).nth(1).click()
  await loc('.edit-day input[type=text]').first().fill('Meet at the platform')
  await click('.edit-stop button:last-child')
  await click('.fixed-actions .primary')
  assert.equal(await loc('.trip-tools').count(), 2)
  assert.equal(await loc(last + '.stop').count(), 2)
  assert.equal(
    await loc(last + '.my-note')
      .first()
      .textContent(),
    'Meet at the platform',
  )
  await click(last + '.result-bar button')
  assert.equal(await loc('.map-row').count(), 2)
  await click('#close')
  await click(bar)
  await click(last + '.trip-tools .primary')
  await loc('.export-preview canvas').waitFor()
  assert.ok((await loc('.export-preview canvas').getAttribute('aria-label')).includes('Meet at the platform'))
  const buttons = loc('.export-actions button')
  assert.ok(await buttons.count())
  if (!mobile) {
    for (let i = 0; i < (await buttons.count()); i++) {
      const b = buttons.nth(i)
      if ((await b.innerText()).includes('Print')) continue
      const event = page.waitForEvent('download')
      await b.click()
      const download = await event
      assert.match(download.suggestedFilename(), /^PandaBuddy\.(png|pdf|docx)$/)
      if (process.env.DEBUG_UI) console.log('download', download.suggestedFilename())
      const file = await download.path()
      assert.ok(file && fs.statSync(file).size > 1500)
    }
  }
  await click('#close')
  await click('#home')
  await click('#language')
  await page.reload()
  await loc('.role').first().waitFor()
  await click('#saved')
  await click('.history-jump')
  await loc(last + '.trip-tools').waitFor()
  assert.equal(
    await loc(last + '.my-note')
      .first()
      .textContent(),
    'Meet at the platform',
  )
  assert.equal(await loc(last + '.result-bar button').innerText(), '查看地图')
  await fits()
  await click('#history')
  page.once('dialog', async (d) => {
    await d.accept()
  })
  await click('.history-row .icon-btn')
  await loc('#content .blank').waitFor()
  await click('#close')
  await page.reload()
  await click('#saved')
  await loc('#content .blank').waitFor()
  await click('#close')
  await loc('#question').fill('“Hidden Planetarium” in Amber Bay')
  await click('#send')
  await loc('.turn .answer').last().waitFor()
  assert.match(await loc('.turn .answer').last().innerText(), /没找到匹配|find a match/)
  assert.equal(await loc('.turn').last().locator('.idea,.stop').count(), 0)
  await loc('.turn').last().locator('button', { hasText: /查看资料库|Browse the guide/ }).click()
  await loc('.area-choice').first().waitFor()
  await fits()
  assert.deepEqual(problems, [])
  await page.close()
}

async function run() {
  execFileSync(
    python,
    [
      '-B',
      '-c',
      'from tests.examples import fictional\nfrom guide.catalog import HOME,encode\n(HOME/"library.json").write_bytes(encode(fictional()))',
    ],
    flags,
  )
  const server = spawn(python, ['-B', 'server.py', '--port', String(port)], { ...flags, stdio: 'ignore' })
  try {
    let ready = false
    for (let n = 0; n < 100; n++) {
      if (server.exitCode !== null) throw Error('Test server failed. Choose a free TEST_PORT.')
      try {
        const res = await fetch(origin + '/healthz')
        if ((await res.json()).records === 6) {
          ready = true
          break
        }
      } catch {}
      await sleep(100)
    }
    assert.ok(ready)
    for (const [engine, mobile] of [
      [chromium, false],
      [webkit, true],
    ]) {
      const opts =
        engine === chromium && process.env.CHROME_CHANNEL ? { channel: process.env.CHROME_CHANNEL } : {}
      const browser = await engine.launch(opts)
      try {
        await smoke(browser, mobile)
      } finally {
        await browser.close()
      }
      console.log(engine.name(), mobile ? 'mobile width' : 'desktop', 'passed')
    }
  } finally {
    if (server.exitCode === null) {
      const done = new Promise((r) => server.once('exit', r))
      server.kill()
      await done
    }
  }
}
run()
  .catch((e) => {
    console.error(e.message)
    process.exitCode = 1
  })
  .finally(() => fs.rmSync(dir, { recursive: true, force: true }))
