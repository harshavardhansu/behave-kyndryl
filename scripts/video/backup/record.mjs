// Records one backup video flow on the running site: a scripted browser drives the real app (real API,
// real Foundry agents). Each narrated step is marked with its start time, and slow waits are logged so the
// assembler can speed them up (and label them) instead of cutting anything.
//
//   node scripts/video/backup/record.mjs <flow> <output-dir> [base-url]
//   flows: main, logs, file, zip, github, tickets
import { chromium } from '@playwright/test'
import { mkdirSync, renameSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const [flow, out, baseArg] = process.argv.slice(2)
const RESUME = process.env.RESUME   // continue a mission already running on this incident
const PART = RESUME ? `-${process.env.PART ?? 2}` : ''
const base = baseArg ?? 'https://behave-kyndryl.happyglacier-e926a380.westus3.azurecontainerapps.io'
const inputs = join(dirname(fileURLToPath(import.meta.url)), 'inputs')
const input = (name) => join(inputs, name)
mkdirSync(out, { recursive: true })

const browser = await chromium.launch({ headless: true })
const context = await browser.newContext({
  viewport: { width: 1600, height: 900 },
  deviceScaleFactor: 1,
  recordVideo: { dir: out, size: { width: 1600, height: 900 } },
})
// A visible pointer and click ripple (headless recordings have no cursor).
await context.addInitScript(() => {
  window.addEventListener('DOMContentLoaded', () => {
    const dot = document.createElement('div')
    dot.style.cssText = 'position:fixed;z-index:2147483647;width:22px;height:22px;margin:-4px 0 0 -4px;pointer-events:none;left:-50px;top:-50px'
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
})

const page = await context.newPage()
const started = Date.now()
const now = () => (Date.now() - started) / 1000
const marks = { flow, steps: [], waits: [], notes: {} }
const save = () => writeFileSync(join(out, `marks${PART}.json`), JSON.stringify(marks, null, 2))
const pause = (ms) => page.waitForTimeout(ms)
const step = (id) => { marks.steps.push({ id, t: now() }); save(); console.log(`[${now().toFixed(1)}s] step ${id}`) }
const wait = async (fn) => { const from = now(); try { return await fn() } finally { marks.waits.push([from, now()]); save() } }

async function point(locator, click = true) {
  await locator.scrollIntoViewIfNeeded()
  const box = await locator.boundingBox()
  if (box) await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 16 })
  await pause(250)
  if (click) await locator.click()
}
async function hover(locator, ms) {
  await locator.scrollIntoViewIfNeeded().catch(() => {})
  const box = await locator.boundingBox().catch(() => null)
  if (box) await page.mouse.move(box.x + Math.min(box.width / 2, 500), box.y + Math.min(box.height / 2, 60), { steps: 14 })
  await pause(ms)
}
async function nav(name) {
  const pattern = new RegExp('^' + name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  await point(page.locator('aside, nav').getByRole('link', { name: pattern }).first())
  await pause(1500)
}

// -- sign-in and the first (slow) workspace load ---------------------------------------------------------
async function signIn(role) {
  await page.evaluate(async (role) => {
    await fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role }) })
  }, role)
}
async function open(path) {
  await page.goto(base + '/api/v1/health')
  await signIn('Incident Manager')
  await page.goto(base + path)
  await wait(() => page.locator('aside, nav').getByRole('link', { name: 'AI War Room', exact: true }).first().waitFor({ timeout: 180_000 }))
  await pause(2000)
}
async function switchRole(role) {
  const profile = page.locator('button[aria-label^="Profile"]').first()
  if (await profile.count()) {
    await point(profile)
    await pause(600)
    const item = page.getByRole('menuitem', { name: role, exact: true })
    if (await item.count()) {
      await wait(() => page.waitForFunction((role) => [...document.querySelectorAll('[role=menuitem]')].some((el) => el.textContent.trim() === role && !el.hasAttribute('data-disabled')), role, { timeout: 240_000 })).catch(() => {})
      await point(item); await pause(2500); return
    }
    await page.keyboard.press('Escape')
  }
  await signIn(role)  // fallback: same persona switch through the API, then the page refreshes its session
  await page.reload()
  await wait(() => page.locator('aside, nav').getByRole('link', { name: 'AI War Room', exact: true }).first().waitFor({ timeout: 180_000 }))
  await pause(2000)
}

// -- creating an incident ---------------------------------------------------------------------------------
async function createIncident({ method, title, service, newService, description, impact, sourceFile, logFile, repo }) {
  await nav('Issues & incidents')
  await point(page.getByRole('button', { name: 'Create incident' }).first())
  await pause(800)
  const modal = page.locator('.modal')
  await point(modal.locator('.input-method', { hasText: method }))
  await pause(700)
  const titleBox = modal.getByPlaceholder('e.g. Checkout requests failing after release')
  await point(titleBox)
  await titleBox.pressSequentially(title, { delay: 16 })
  const services = modal.locator('select[aria-label="Affected service"]')
  if (newService) {
    await services.selectOption('__new__')
    await modal.getByPlaceholder('e.g. hr-portal').fill(newService)
  } else if (service) {
    await services.selectOption({ label: service }).catch(async () => services.selectOption(service))
  }
  await modal.getByPlaceholder('Observed symptoms, affected requests and relevant context').fill(description)
  await modal.getByPlaceholder('Customer impact, affected transactions or blocked delivery').fill(impact)
  await pause(600)
  if (repo) {
    const search = modal.getByLabel('GitHub owner or repository')
    await point(search)
    const option = modal.getByRole('option').filter({ hasText: repo })
    if (!(await option.count())) {
      await search.pressSequentially(repo, { delay: 20 })
      await point(modal.getByRole('button', { name: 'Find' }))
    }
    await wait(() => option.first().waitFor({ timeout: 60_000 }))
    await point(option.first())
    await pause(2500)
  }
  if (sourceFile) {
    const picker = modal.locator('input[aria-label="Choose source code"]')
    await hover(picker.locator('xpath=ancestor::div[contains(@class,"file-drop-zone")]'), 300)
    // a single source file goes in as plain text (the server accepts text/plain for every code extension)
    await picker.setInputFiles(sourceFile.endsWith('.zip') ? sourceFile
      : { name: sourceFile.split('/').pop(), mimeType: 'text/plain', buffer: (await import('node:fs')).readFileSync(sourceFile) })
    await pause(900)
  }
  if (logFile) {
    const picker = modal.locator('input[aria-label="Choose evidence file"]')
    await hover(picker.locator('xpath=ancestor::div[contains(@class,"file-drop-zone")]'), 300)
    await picker.setInputFiles(logFile)
    await pause(1500)
  }
  await wait(async () => {
    await point(modal.getByRole('button', { name: 'Create incident' }).last())
    await page.waitForURL(/\/incidents\/INC-/, { timeout: 120_000 })
  })
  const id = page.url().match(/INC-[A-Z0-9]+/)[0]
  marks.notes.incident = id
  save()
  await pause(3500)
  return id
}

async function toWarRoom(id) {
  await page.evaluate((id) => localStorage.setItem('agentica-incident', id), id)
  await nav('AI War Room')
  const select = page.locator('main select').first()
  if (await select.count()) {
    const value = await select.inputValue().catch(() => '')
    if (!value.includes(id)) {
      const option = await select.locator('option', { hasText: id }).first().getAttribute('value').catch(() => null)
      if (option) { await select.selectOption(option); await pause(1500) }
    }
  }
  await page.locator('.mission-gate, button:has-text("Start agent mission"), .agent-command, main h1').first().waitFor({ timeout: 120_000 })
  await pause(1500)
}

// -- the agent mission and its human gates ----------------------------------------------------------------
async function mission({ narrate = true, resume = false } = {}) {
  if (!resume) {
    if (narrate) step('mission')
    await point(page.getByRole('button', { name: 'Start agent mission' }))
  }
  const handled = []
  for (let round = 0; round < 10; round++) {
    const gate = page.locator('.mission-gate').first()
    try {
      await wait(() => gate.waitFor({ timeout: 900_000 }))
    } catch {
      console.log('no further gate'); break
    }
    const type = ((await gate.getAttribute('class')) ?? '').match(/gate-([a-z-]+)/)?.[1]
    console.log('gate', type)
    handled.push(type)
    await gate.scrollIntoViewIfNeeded()
    if (type === 'team') {
      if (narrate) step('team')
      await hover(gate, 5500)
      await point(gate.getByRole('button', { name: 'Approve team' }))
      if (narrate) step('agents')
    } else if (type === 'root-cause') {
      if (narrate) step('rootcause')
      await hover(gate.locator('.mission-gate-detail'), 7000)
      await point(gate.getByRole('button', { name: /^(Approve root cause|Approve anyway)$/ }))
    } else if (type === 'fix') {
      if (narrate) step('fix')
      const patch = gate.locator('.mission-patch')
      if (await patch.count()) await hover(patch, 7500)
      else await hover(gate.locator('.mission-gate-detail'), 6000)
      const blocked = gate.locator('.mission-gate-blocked')
      if (await blocked.count()) {
        if (narrate) step('separation')
        await hover(blocked, 4000)
        await switchRole('Change Approver')
        // the persona switch reloads the workspace (slow on the live site); wait until the fix is no longer locked
        await wait(() => page.locator('.mission-gate.gate-fix .mission-gate-blocked').first().waitFor({ state: 'detached', timeout: 240_000 })).catch(() => {})
        await page.locator('.mission-gate.gate-fix').first().scrollIntoViewIfNeeded().catch(() => {})
      }
      if (narrate) step('approve')
      await point(page.locator('.mission-gate.gate-fix').first().getByRole('button', { name: 'Approve fix' }))
      await pause(1500)
      // the approval is processed before the persona can change back
      await wait(() => page.locator('.mission-gate.gate-fix').first().waitFor({ state: 'detached', timeout: 900_000 })).catch(() => {})
      await switchRole('Incident Manager')
      await wait(() => page.locator('button[aria-label^="Profile:"]').first().waitFor({ timeout: 240_000 })).catch(() => {})
    } else if (type === 'resolution') {
      if (narrate) step('outcome')
      await hover(gate.locator('.mission-gate-detail'), 6500)
      const advice = (await gate.locator('.mission-gate-recommendation').innerText().catch(() => '')).replace(/^.*recommends:\s*/i, '')
      marks.notes.outcome = advice
      // follow the Orchestrator's recommendation; never confirm "resolved" against it. When it asks for another
      // iteration (the input cannot prove a fix), the person escalates to the owning team instead of looping.
      // happy path only: act when the platform recommends handing over or confirming; otherwise leave the gate open
      const label = advice.startsWith('Hand') ? 'Hand over the solution' : advice.startsWith('Confirm') ? 'Confirm resolved' : null
      marks.notes.decision = label ?? 'left open'
      if (label) { await point(gate.getByRole('button', { name: label })); await pause(3500) }
      break
    } else {
      await pause(3000)
      await point(gate.getByRole('button').first())
    }
    // the gate just decided leaves; wait for it to go before looking for the next one
    await wait(() => page.locator(`.mission-gate.gate-${type}`).first().waitFor({ state: 'detached', timeout: 900_000 })).catch(() => {})
  }
  marks.notes.gates = handled
  save()
}

async function report() {
  step('report')
  await page.evaluate(() => window.scrollTo(0, 0))
  await point(page.getByRole('button', { name: 'Incident report' }).first())
  await pause(2500)
  const dialog = page.locator('.modal, [role=dialog]').last()
  await wait(() => page.getByText('Creating the report').first().waitFor({ state: 'detached', timeout: 180_000 })).catch(() => {})
  await pause(1500)
  await hover(dialog, 4000)
  await page.mouse.wheel(0, 700); await pause(2500)
  await page.mouse.wheel(0, 900); await pause(2500)
  await page.keyboard.press('Escape')
  await pause(1200)
}

async function errorsPage(match) {
  step('errors')
  await nav('Error tracking')
  await page.waitForSelector('tbody tr', { timeout: 60_000 }).catch(() => {})
  await pause(1200)
  const row = page.locator('tbody tr', { hasText: match }).first()
  if (await row.count()) {
    await point(row)
    await wait(() => page.waitForSelector('.error-source .is-hit', { timeout: 30_000 })).catch(() => {})
    const hit = page.locator('.error-source .is-hit').first()
    if (await hit.count()) await hover(hit, 6000)
    else {
      const where = page.getByText('Where it happens in the code').first()
      if (await where.count()) await hover(where, 4000)
      const trace = page.getByText('Stack trace from the log').first()
      if (await trace.count()) await hover(trace, 4000)
      else await pause(4000)
    }
  } else await pause(4000)
  // close the error's detail panel before moving on
  await page.keyboard.press('Escape')
  await pause(800)
  const close = page.getByRole('button', { name: /^Close/ }).last()
  if (await page.locator('[role=dialog], .drawer, .side-panel').count() && await close.count()) await close.click().catch(() => {})
  await page.mouse.move(800, 450, { steps: 8 })
  await pause(800)
}

// -- the six flows ----------------------------------------------------------------------------------------
const flows = {
  async main() {
    step('intro')
    await open('/')
    await hover(page.locator('main'), 4000)
    step('create')
    const id = await createIncident({
      method: 'Error logs', title: 'Payments failing after release 3.8.1', service: 'payment-api',
      description: 'Since release 3.8.1 went out this morning, about one in ten requests to /payments/summary fail with HTTP 500 under normal peak traffic. The service log shows QueuePool timeouts.',
      impact: 'Customers see failed payments and must retry; the payment SLA is at risk.',
      logFile: input('payments-error.log'),
    })
    step('warroom')
    await toWarRoom(id)
    const sandbox = page.locator('section, div').filter({ hasText: 'Live Payment API sandbox' }).last()
    await hover(page.getByText('Live Payment API sandbox').first(), 3000)
    if (!(await page.getByText('Pool size 5').count())) {
      await point(page.getByRole('button', { name: 'Reset to faulty release' })); await pause(4000)
    }
    step('workload')
    await wait(async () => {
      await point(page.getByRole('button', { name: /Run workload/ }))
      await page.waitForTimeout(9000)
    })
    await hover(page.getByText(/requests failed|failed|errors/i).first(), 5000)
    await mission()
    await flows.mainAfterMission()
  },

  async mainAfterMission() {
    step('measured')
    await pause(1500)
    await page.evaluate(() => window.scrollTo(0, 0))
    await hover(page.getByText('Live Payment API sandbox').first(), 5000)
    await report()
    step('rca')
    await nav('Root cause analysis')
    await hover(page.locator('main'), 6000)
    step('gateway')
    await nav('Change & release')
    const tab = page.getByRole('tab', { name: 'Deployment history' })
    if (await tab.count()) { await point(tab); await pause(1200) }
    await hover(page.locator('.dependency-table, table').first(), 6000)
    // part 2: a code crash traced to the line and fixed with a diff
    step('code')
    const blog = await createIncident({
      method: 'Project ZIP', title: 'Blog crashes when someone opens a wrong post link', newService: 'team-blog-demo',
      description: 'The blog process exits and the site is down for a couple of minutes whenever a visitor opens a post link with a mistyped ID.',
      impact: 'The whole blog is unavailable for every reader after one bad link.',
      sourceFile: input('blog_web_app.zip'), logFile: input('blog-error.log'),
    })
    await errorsPage('CastError')
    step('warroom2')
    await toWarRoom(blog)
    await mission({ narrate: false })
    step('close')
    await hover(page.locator('main'), 4000)
  },

  async logs() {
    step('intro'); await open('/incidents'); await pause(2500)
    step('create')
    const id = await createIncident({
      method: 'Error logs', title: 'Orders fail with HTTP 500 for some customers at checkout', newService: 'order-service',
      description: 'Since release 2.14.0 of order-service, some customers get an error page when they place an order. Others can order normally. About 9 of 118 orders failed in the last 10 minutes.',
      impact: 'Affected customers cannot place orders; revenue loss and support calls.',
      logFile: input('order-service.log'),
    })
    await errorsPage('NullPointerException')
    step('warroom'); await toWarRoom(id)
    await mission()
    await report()
    step('close'); await pause(2500)
  },

  async file() {
    step('intro'); await open('/incidents'); await pause(2500)
    step('create')
    const id = await createIncident({
      method: 'Source file', title: 'Invoice batch fails for orders with a shipping fee line', newService: 'billing-worker',
      description: 'The nightly invoice batch failed for 29 of 1,240 customers. Every failed invoice has a flat shipping fee line with quantity 0. The worker log shows decimal.DivisionByZero in invoice.py, unit_price. Expected behaviour, confirmed by finance: a line with quantity 0 is a flat fee, and its unit price is shown as the full line amount. All other lines keep amount divided by quantity, rounded half up to cents.',
      impact: '29 customers did not receive their invoice; finance has to send them by hand.',
      sourceFile: input('invoice.py'), logFile: input('billing-error.log'),
    })
    step('warroom'); await toWarRoom(id)
    await mission()
    await report()
    step('close'); await pause(2500)
  },

  async zip() {
    step('intro'); await open('/incidents'); await pause(2500)
    step('create')
    const id = await createIncident({
      method: 'Project ZIP', title: 'Inventory API returns 500 for unknown product codes', newService: 'inventory-service',
      description: 'Reservations and stock lookups return HTTP 500 instead of a clear error when a product code (SKU) is not in the catalogue, for example SKU-9999. Checkout then shows a generic error.',
      impact: 'Customers who follow an old product link see an error page; checkout retries flood the service.',
      sourceFile: input('inventory-service.zip'), logFile: input('inventory-error.log'),
    })
    await errorsPage('KeyError')
    step('warroom'); await toWarRoom(id)
    await mission()
    await report()
    step('close'); await pause(2500)
  },

  async github() {
    step('intro'); await open('/incidents'); await pause(2500)
    step('create')
    const id = await createIncident({
      method: 'GitHub repository', title: 'New users land on the login page after signing up', service: 'employee-portal',
      description: "Since the last release, people who register on the Employee portal are sent to the login page instead of the employee list, and the extra fields of our custom registration form are no longer saved. Existing users can log in normally. Expected: after registering, the user is signed in and sees the employee list.",
      impact: 'Every new HR user must log in a second time and their profile details are missing; support tickets are rising.',
      repo: 'Employee-Management-Application', logFile: input('signup-access.log'),
    })
    step('warroom'); await toWarRoom(id)
    await mission()
    await report()
    step('close'); await pause(2500)
  },

  async tickets() {
    step('intro'); await open('/incidents'); await pause(2500)
    step('import')
    await point(page.getByRole('button', { name: 'Create incident' }).first())
    await pause(800)
    const modal = page.locator('.modal')
    await point(modal.getByRole('tab', { name: 'Import tickets' }).or(modal.getByText('Import tickets').first()).first())
    await pause(1200)
    await modal.locator('input[type=file]').first().setInputFiles(input('tickets.json'))
    await pause(2500)
    await wait(async () => {
      await point(modal.getByRole('button', { name: 'Import tickets' }).last())
      await modal.waitFor({ state: 'detached', timeout: 300_000 })
    })
    await pause(3000)
    step('list')
    const row = page.locator('tbody tr', { hasText: 'Order confirmation emails delayed' }).first()
    await hover(page.locator('tbody').first(), 4000)
    await point(row.locator('a, button').first().or(row).first())
    await page.waitForURL(/\/incidents\/INC-/, { timeout: 60_000 }).catch(() => {})
    await pause(3000)
    const id = page.url().match(/INC-[A-Z0-9]+/)?.[0]
    marks.notes.incident = id
    step('warroom'); await toWarRoom(id)
    await mission()
    await report()
    step('close'); await pause(2500)
  },
}

try {
  if (RESUME) {
    step('resume')
    await open('/incidents')
    if (process.env.ERRORS) await errorsPage(process.env.ERRORS)   // show the grouped error first
    step('warroom')
    await toWarRoom(RESUME)
    if (!process.env.REPORT_ONLY) await mission({ resume: !process.env.START })   // START: the mission was never started
    if (flow === 'main') await flows.mainAfterMission()
    else { await report(); step('close'); await pause(2500) }
  } else await flows[flow]()
} catch (error) {
  console.error('FAILED', error.message.split('\n')[0])
  marks.notes.error = error.message.split('\n')[0]
  await page.screenshot({ path: join(out, `failure${PART}.png`) }).catch(() => {})
} finally {
  marks.length = now()
  save()
  const video = page.video()
  await page.close()
  await context.close()
  renameSync(await video.path(), join(out, `${flow}${PART}.webm`))
  await browser.close()
  console.log('recorded', flow, marks.length.toFixed(1), 's')
}
