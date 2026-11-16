// Records the platform tour, the API reference and the two-device scene for the demo video, timed to the narration:
// each step starts when the voice reaches its cue (audio/cues.json), and the step start times are logged so the
// assembler can line every page up with the sentence that names it.
//
//   node scripts/video/record_tour.mjs <work-dir> <base-url> <sandbox-incident-id> [scene ...]
import { chromium } from '@playwright/test'
import { mkdirSync, readFileSync, renameSync, writeFileSync, existsSync } from 'node:fs'
import { join } from 'node:path'

const [work, base, sandboxId, ...only] = process.argv.slice(2)
const out = join(work, 'raw')
mkdirSync(out, { recursive: true })
const cues = JSON.parse(readFileSync(join(work, 'audio', 'cues.json'), 'utf8'))
const durations = JSON.parse(readFileSync(join(work, 'audio', 'durations.json'), 'utf8'))
const marksFile = join(out, 'tour-marks.json')
const marks = existsSync(marksFile) ? JSON.parse(readFileSync(marksFile, 'utf8')) : {}
const pause = (ms) => new Promise((done) => setTimeout(done, ms))
const want = (id) => !only.length || only.includes(id) || (['mobd', 'mobp'].includes(id) && only.includes('mob'))

const cursor = () => {
  window.addEventListener('DOMContentLoaded', () => {
    const dot = document.createElement('div')
    dot.style.cssText = 'position:fixed;z-index:2147483647;width:22px;height:22px;margin:-4px 0 0 -4px;pointer-events:none;left:-50px;top:-50px;transition:left .02s,top .02s'
    dot.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24"><path d="M3 2l7 19 2.5-7.5L20 11z" fill="#111" stroke="#fff" stroke-width="1.5"/></svg>'
    document.body.appendChild(dot)
    document.addEventListener('mousemove', (e) => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px' }, true)
    document.addEventListener('mousedown', (e) => {
      const ring = document.createElement('div')
      ring.style.cssText = `position:fixed;z-index:2147483646;left:${e.clientX - 18}px;top:${e.clientY - 18}px;width:36px;height:36px;border-radius:50%;border:2px solid #ff462d;pointer-events:none;transition:transform .3s ease-out,opacity .3s ease-out`
      document.body.appendChild(ring)
      requestAnimationFrame(() => { ring.style.transform = 'scale(1.5)'; ring.style.opacity = '0' })
      setTimeout(() => ring.remove(), 500)
    }, true)
  })
}
// a touch ripple for the phone (no pointer on a phone)
const touch = () => {
  window.addEventListener('DOMContentLoaded', () => {
    document.addEventListener('pointerdown', (e) => {
      const ring = document.createElement('div')
      ring.style.cssText = `position:fixed;z-index:2147483646;left:${e.clientX - 22}px;top:${e.clientY - 22}px;width:44px;height:44px;border-radius:50%;background:rgba(255,70,45,.28);border:2px solid rgba(255,70,45,.8);pointer-events:none;transition:transform .35s ease-out,opacity .35s ease-out`
      document.body.appendChild(ring)
      requestAnimationFrame(() => { ring.style.transform = 'scale(1.6)'; ring.style.opacity = '0' })
      setTimeout(() => ring.remove(), 600)
    }, true)
  })
}

// PageSpeed Insights renders blank in a headless browser, so that scene is filmed in a visible window
const browser = await chromium.launch({ headless: !(only.length === 1 && only[0] === 'psi') })

async function api(page, method, path, body) {
  return page.evaluate(async ({ method, path, body }) => {
    const csrf = (await (await fetch('/api/v1/auth/session')).json()).csrf
    const r = await fetch('/api/v1' + path, { method, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: body ? JSON.stringify(body) : undefined })
    return r.json()
  }, { method, path, body })
}

async function signIn(page, role) {
  await page.evaluate(async (role) => {
    await fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role }) })
  }, role)
}

// -- setup (not recorded): find the incidents, make sure the blog project has been scanned, take the opening stills --
const setup = await browser.newPage({ viewport: { width: 1600, height: 900 }, deviceScaleFactor: 2 })
await setup.goto(base + '/', { waitUntil: 'networkidle' })
await signIn(setup, 'Incident Manager')
const ws = await (await setup.evaluate(() => fetch('/api/v1/workspace').then((r) => r.text()))).toString()
const state = JSON.parse(ws)
const byTitle = (re) => state.incidents.filter((i) => re.test(i.title)).sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0]?.id
const blog = byTitle(/^Blog crashes when someone opens a wrong post link/)
const blogAgain = byTitle(/^Blog went down again/)
console.log('incidents: blog', blog, 'again', blogAgain, 'sandbox', sandboxId)
if (!(state.analyses || []).some((a) => a.incidentId === blog)) {
  const scan = await api(setup, 'POST', '/repositories/analyses', { source: 'incident', incidentId: blog, scope: ['Security', 'Configuration', 'Code paths'], environment: 'Staging', permissionConfirmed: true })
  console.log('repository scan', scan.id || JSON.stringify(scan).slice(0, 200))
}
const still = async (path, incident, file, scroll = 0) => {
  if (incident) await setup.evaluate((id) => localStorage.setItem('agentica-incident', id), incident)
  await setup.goto(base + path, { waitUntil: 'networkidle' })
  await pause(2500)
  if (scroll) { await setup.mouse.wheel(0, scroll); await pause(800) }
  await setup.screenshot({ path: join(work, 'assets', file) })
}
if (want('stills')) {
  await still('/', null, 'open_overview.png')
  await still('/war-room', blog, 'open_warroom.png')
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true })
  await phone.goto(base + '/', { waitUntil: 'networkidle' })
  await pause(2500)
  await phone.screenshot({ path: join(work, 'assets', 'open_phone.png') })
  await phone.close()
}
await setup.close()

// -- a timed scene: steps[k] runs when the voice reaches cue k; the page is filmed from a short pre-roll --
async function timed(id, options, prepare, steps) {
  if (!want(id)) return
  const context = await browser.newContext({ ...options, recordVideo: { dir: out, size: options.videoSize || options.viewport } })
  await context.addInitScript(options.isMobile ? touch : cursor)
  const page = await context.newPage()
  const started = Date.now()
  const now = () => (Date.now() - started) / 1000
  await prepare(page)
  const c = cues[id], total = durations[id]
  const starts = []
  const point = async (locator, click = true) => {
    await locator.scrollIntoViewIfNeeded().catch(() => {})
    const box = await locator.boundingBox()
    if (box && !options.isMobile) await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 16 })
    await pause(180)
    if (click) await (options.isMobile ? locator.tap() : locator.click())
  }
  const choose = async (incident) => {   // the incident selector on pages that have one
    await page.evaluate((id) => {
      for (const s of document.querySelectorAll('select')) {
        if ([...s.options].some((o) => o.value === id)) {
          const set = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set
          set.call(s, id); s.dispatchEvent(new Event('change', { bubbles: true })); return
        }
      }
    }, incident)
    await pause(500)
  }
  const nav = async (href) => { await point(page.locator(`nav a[href="${href}"]`).first()); await page.waitForLoadState('networkidle'); await pause(400) }
  const tools = { page, point, choose, nav, blog, blogAgain, sandbox: sandboxId }
  await pause(900)
  for (let k = 0; k < steps.length; k++) {
    starts.push(now())
    const until = (k + 1 < c.length ? c[k + 1] - c[k] : total - c[k] + 0.9) * 1000
    const t0 = Date.now()
    try { await steps[k](tools) } catch (error) { console.log(id, 'step', k, 'failed:', String(error).split('\n')[0]) }
    const rest = until - (Date.now() - t0)
    if (rest > 0) await pause(rest)
    else console.log(id, 'step', k, 'ran over by', (-rest / 1000).toFixed(1), 's')
  }
  const length = now()
  const video = page.video()
  await context.close()
  renameSync(await video.path(), join(out, `${id}.webm`))
  marks[id] = { starts, length }
  writeFileSync(marksFile, JSON.stringify(marks, null, 2))
  console.log(id, 'recorded', length.toFixed(1), 's, steps at', starts.map((s) => s.toFixed(1)).join(', '))
}

const desktop = { viewport: { width: 1600, height: 900 } }
const open = (path, incident) => async (page) => {
  await page.goto(base + '/', { waitUntil: 'networkidle' })
  await signIn(page, 'Incident Manager')
  if (incident) await page.evaluate((id) => localStorage.setItem('agentica-incident', id), incident)
  await page.goto(base + path, { waitUntil: 'networkidle' })
  await pause(1500)
}
const glide = async ({ page }, x, y) => page.mouse.move(x, y, { steps: 25 })

await timed('t1', desktop, open('/', blog), [
  async (t) => { await glide(t, 700, 280) },
  async (t) => { await t.page.mouse.wheel(0, 330); await pause(500); await t.point(t.page.locator('.metric-card, .kpi-card, [class*="metric"]').nth(1), false) },
  async (t) => { await t.nav('/incidents'); await t.point(t.page.locator('tbody tr').first(), false) },
  async (t) => { await t.nav('/investigations'); await t.choose(t.sandbox); await glide(t, 1200, 560) },
  async (t) => { await t.nav('/errors'); await pause(600); await t.point(t.page.locator('tbody tr', { hasText: 'CastError' }).first()); await pause(1500); await t.page.locator('.error-source .is-hit').first().scrollIntoViewIfNeeded({ timeout: 2500 }).catch(() => {}) },
])

await timed('t2', desktop, open('/agents', blog), [
  async (t) => { await glide(t, 900, 520) },
  async (t) => { await t.nav('/administration'); await t.point(t.page.getByRole('tab', { name: 'Foundry agents' })); await pause(1200); await t.page.mouse.wheel(0, 420) },
  async (t) => { await t.nav('/repositories'); await t.choose(t.blog); await pause(800); await t.page.mouse.wheel(0, 360) },
  async (t) => { await t.nav('/testing'); await t.choose(t.sandbox); await pause(600); await t.page.locator('tbody').first().scrollIntoViewIfNeeded().catch(() => {}); await glide(t, 900, 600) },
  async (t) => { await t.nav('/security'); await pause(600); await t.page.mouse.wheel(0, 380); await glide(t, 900, 640) },
  async (t) => { await t.nav('/changes'); await t.choose(t.sandbox); await pause(500); await t.point(t.page.getByRole('tab', { name: 'Deployment history' })) },
])

await timed('t3', desktop, open('/observability', blog), [
  async (t) => { await t.choose(t.blog); await glide(t, 900, 640) },
  async (t) => { await t.nav('/knowledge'); await pause(500); await t.point(t.page.locator('button', { hasText: 'Resolution: Blog crashes' }).first()) },
  async (t) => { await t.nav('/reports'); await glide(t, 1000, 600) },
  async (t) => { await t.nav('/audit'); await t.point(t.page.locator('tbody tr').first(), false) },
  async (t) => { await t.nav('/administration'); await glide(t, 900, 560) },
])

await timed('api', desktop, open('/', blog), [
  async (t) => { await t.point(t.page.getByRole('button', { name: /^Help/ }).first()); await pause(500); await t.point(t.page.getByRole('button', { name: /API reference/ }).first()); await t.page.waitForLoadState('networkidle') },
  async (t) => { await t.point(t.page.getByRole('button', { name: 'Incidents', exact: true }).first()); await pause(900); await t.point(t.page.getByRole('button', { name: 'All', exact: true }).first()) },
  async (t) => { await t.point(t.page.getByRole('button', { name: 'Test live' }).first()); await pause(1500); await t.page.mouse.wheel(0, 260) },
  async (t) => {
    const search = t.page.getByLabel('Search endpoints')
    await t.point(search); await search.pressSequentially('incidents', { delay: 45 }); await pause(700)
    await t.point(t.page.getByRole('button', { name: 'Test live' }).first()); await pause(1200); await t.page.mouse.wheel(0, 240)
  },
])

// the two devices: the laptop shows the War Room, the phone picks the same mission up (both timed to the 'mob' voice)
cues.mobd = cues.mobp = cues.mob; durations.mobd = durations.mobp = durations.mob
const both = want('mob')
await timed('mobd', desktop, open('/war-room', blogAgain), [
  async (t) => { await glide(t, 900, 420) },
  async (t) => { await t.page.locator('.mission-gate').first().scrollIntoViewIfNeeded().catch(() => {}); await glide(t, 800, 600) },
  async (t) => { await glide(t, 1000, 640) },
  async (t) => { await glide(t, 900, 600) },
])
await timed('mobp', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true, videoSize: { width: 390, height: 844 } }, open('/', blogAgain), [
  async () => {},
  async (t) => { await t.point(t.page.getByRole('button', { name: 'Toggle navigation' })); await pause(700); await t.point(t.page.locator('nav a[href="/war-room"]').first()); await t.page.waitForLoadState('networkidle') },
  async (t) => { await t.page.locator('.mission-gate').first().scrollIntoViewIfNeeded().catch(() => {}) },
  async (t) => { await t.point(t.page.locator('.mission-gate').first().getByRole('button', { name: 'Approve team' })).catch(() => {}) },
])

// Google PageSpeed Insights (Lighthouse) report for the live site: desktop, then mobile, then Agentic Browsing
const PSI = 'https://pagespeed.web.dev/analysis/https-behave-kyndryl-happyglacier-e926a380-westus3-azurecontainerapps-io/91agfs568y'
await timed('psi', desktop, async (page) => {
  await page.goto(PSI + '?form_factor=desktop', { waitUntil: 'domcontentloaded', timeout: 60_000 })
  await page.waitForSelector('#desktop_tab .lh-gauge__percentage', { timeout: 90_000 })
  const ok = page.getByRole('button', { name: /Ok, Got it/i })
  if (await ok.count()) await ok.first().click()
  await pause(2500)
}, [
  async (t) => { await glide(t, 800, 420) },
  async (t) => {
    await t.page.locator('#desktop_tab .lh-gauge__wrapper').first().scrollIntoViewIfNeeded(); await t.page.mouse.wheel(0, 120); await pause(2600)
    await t.point(t.page.getByRole('tab', { name: /Mobile/ })); await pause(900)
    await t.page.locator('#mobile_tab .lh-gauge__wrapper').first().scrollIntoViewIfNeeded(); await t.page.mouse.wheel(0, 120)
  },
  async (t) => { for (const g of await t.page.locator('#mobile_tab .lh-category-header .lh-gauge__wrapper, #mobile_tab a.lh-gauge__wrapper').all()) { if (await g.isVisible()) { await t.point(g, false); await pause(350) } } },
  async (t) => { const a = t.page.locator('#mobile_tab').getByText('Agentic Browsing').first(); await t.point(a); await pause(1200); await t.page.mouse.wheel(0, 300) },
])

await browser.close()
console.log('done')
