// Records the real product for the demo video: a scripted browser drives the actual running app
// (real API, real Foundry agents, real data). One video file per scene; waiting periods are logged so
// the assembler can speed them up (and label them) instead of cutting anything.
//
//   node scripts/video/record.mjs <output-dir> <base-url> <zip> <log> <sandbox-incident-id>
import { chromium } from '@playwright/test'
import { mkdirSync, renameSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

const [out, base, zip, log, sandboxId] = process.argv.slice(2)
mkdirSync(out, { recursive: true })
const marks = {}

const browser = await chromium.launch({ headless: true })
const context = await browser.newContext({
  viewport: { width: 1600, height: 900 },
  deviceScaleFactor: 1,
  recordVideo: { dir: out, size: { width: 1600, height: 900 } },   // native size: framed later, no padding
})
// A visible mouse pointer and click ripple (headless recordings have no cursor).
await context.addInitScript(() => {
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
})

const pause = (ms) => new Promise((done) => setTimeout(done, ms))

async function scene(id, body) {
  const page = await context.newPage()
  const started = Date.now()
  marks[id] = { waits: [], focus: [] }
  const wait = async (fn) => {           // a slow, real wait: logged to be sped up later
    const from = (Date.now() - started) / 1000
    await fn()
    marks[id].waits.push([from, (Date.now() - started) / 1000])
  }
  const focus = async (locator) => {    // where the element being discussed is, for a gentle zoom in the edit
    const box = await locator.boundingBox().catch(() => null)
    if (box) marks[id].focus.push({ t: (Date.now() - started) / 1000, x: box.x, y: box.y, w: box.width, h: box.height })
  }
  const point = async (locator, click = true) => {
    await locator.scrollIntoViewIfNeeded()
    const box = await locator.boundingBox()
    if (box) await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 18 })
    await pause(250)
    if (click) await locator.click()
  }
  try {
    await body(page, { wait, point, focus })
  } finally {
    marks[id].length = (Date.now() - started) / 1000
    const video = page.video()
    await page.close()
    renameSync(await video.path(), join(out, `${id}.webm`))
    writeFileSync(join(out, 'marks.json'), JSON.stringify(marks, null, 2))   // after every scene, so a later failure keeps it
    console.log(id, 'recorded', marks[id].length.toFixed(1), 's, waits', marks[id].waits.map(([a, b]) => (b - a).toFixed(1)).join(', '))
  }
}

async function signIn(page, role) {
  await page.evaluate(async (role) => {
    await fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role }) })
  }, role)
}

async function switchRole(page, point, role) {
  await point(page.locator('button[aria-label^="Profile:"]'))
  await pause(500)
  await point(page.getByRole('menuitem', { name: role, exact: true }))
  await pause(1500)
}

// -- Scene 3: hand over a project and its crash log; errors grouped and located -------------------
await scene('s3', async (page, { wait, point, focus }) => {
  await page.goto(base + '/incidents', { waitUntil: 'networkidle' })
  await signIn(page, 'Incident Manager')
  await page.reload({ waitUntil: 'networkidle' })
  await pause(1200)
  await point(page.getByRole('button', { name: 'Create incident' }).first())
  await pause(700)
  const modal = page.locator('.modal')
  await point(modal.locator('.input-method', { hasText: 'Project ZIP' }))
  await pause(500)
  const title = modal.getByPlaceholder('e.g. Checkout requests failing after release')
  await point(title)
  await title.pressSequentially('Blog crashes when someone opens a wrong post link', { delay: 18 })
  await modal.locator('select[aria-label="Affected service"]').selectOption('__new__')
  await modal.getByPlaceholder('e.g. hr-portal').fill('team-blog')
  await modal.getByPlaceholder('Observed symptoms, affected requests and relevant context')
    .fill('The blog process exits and the site is down for a couple of minutes whenever a visitor opens a post link with a mistyped ID.')
  await modal.getByPlaceholder('Customer impact, affected transactions or blocked delivery').fill('The whole blog is unavailable for every reader after one bad link.')
  await modal.locator('input[aria-label="Choose source code"]').setInputFiles(zip)
  await pause(600)
  await modal.locator('input[aria-label="Choose evidence file"]').setInputFiles(log)
  await pause(900)
  await wait(async () => {
    await point(modal.getByRole('button', { name: 'Create incident' }))
    await page.waitForURL(/\/incidents\/INC-/, { timeout: 60_000 })
  })
  await pause(3500)  // the readiness message (toast) and the new incident
  await point(page.locator('a[href="/errors"]'))
  await page.waitForSelector('tbody tr')
  await pause(1500)
  await point(page.locator('tbody tr', { hasText: 'CastError' }).first())
  await page.waitForSelector('.error-source .is-hit', { timeout: 30_000 })
  const hit = page.locator('.error-source .is-hit').first()
  await hit.scrollIntoViewIfNeeded()
  await focus(page.locator('.error-source').first())
  await page.mouse.move(1150, (await hit.boundingBox()).y + 8, { steps: 15 })
  await pause(5000)
})

// -- Scene 4: the Orchestrator forms the team; agents investigate; a person approves the root cause --
await scene('s4', async (page, { wait, point, focus }) => {
  await page.goto(base + '/war-room', { waitUntil: 'networkidle' })
  await pause(1500)
  await point(page.getByRole('button', { name: 'Start agent mission' }))
  const gate = page.locator('.mission-gate')
  await wait(() => gate.filter({ hasText: 'Approve the team' }).waitFor({ timeout: 180_000 }))
  await gate.scrollIntoViewIfNeeded()
  await focus(gate)
  await pause(4500)  // the proposed team and the reasons
  await point(gate.getByRole('button', { name: 'Approve team' }))
  await wait(() => page.locator('.mission-gate.gate-root-cause').waitFor({ timeout: 400_000 }))
  const rc = page.locator('.mission-gate.gate-root-cause')
  await rc.scrollIntoViewIfNeeded()
  await focus(rc)
  await pause(5000)  // the root cause, its evidence and confidence
  const approve = rc.getByRole('button', { name: /Approve root cause|Approve anyway/ })
  await point(approve)
  await pause(1500)
})

// -- Scene 5: the exact change; separation of duties; a second person approves; hand over ----------
await scene('s5', async (page, { wait, point, focus }) => {
  await page.goto(base + '/war-room', { waitUntil: 'networkidle' })
  await wait(() => page.locator('.mission-gate.gate-fix').waitFor({ timeout: 400_000 }))
  const fix = page.locator('.mission-gate.gate-fix')
  const patch = fix.locator('.mission-patch')
  if (await patch.count()) {
    await patch.scrollIntoViewIfNeeded()
    await focus(patch)
    await page.mouse.move(900, 500, { steps: 12 })
    await pause(5000)  // the coloured diff
  }
  const blocked = fix.locator('.mission-gate-blocked')
  if (await blocked.count()) {
    await blocked.scrollIntoViewIfNeeded()
    await pause(3500)  // "a different person must approve"
  }
  await switchRole(page, point, 'Change Approver')
  await page.locator('.mission-gate.gate-fix').scrollIntoViewIfNeeded()
  await point(page.locator('.mission-gate.gate-fix').getByRole('button', { name: 'Approve fix' }))
  await wait(() => page.locator('.mission-gate.gate-resolution').waitFor({ timeout: 400_000 }))
  await switchRole(page, point, 'Incident Manager')
  const res = page.locator('.mission-gate.gate-resolution')
  await res.scrollIntoViewIfNeeded()
  await pause(2500)
  await point(res.getByRole('button', { name: /Hand over the solution|Confirm resolved/ }))
  await pause(3500)
})

// -- Scene 6: measured result through the Tool Gateway (payment sandbox run) -------------------------
await scene('s6', async (page, { point, focus }) => {
  await page.goto(base + '/', { waitUntil: 'networkidle' })
  await page.evaluate((id) => localStorage.setItem('agentica-incident', id), sandboxId)
  await page.goto(base + '/testing', { waitUntil: 'networkidle' })
  await pause(2500)
  await page.locator('tbody').scrollIntoViewIfNeeded()
  await focus(page.locator('tbody').first())
  await page.mouse.move(700, 600, { steps: 15 })
  await pause(5500)  // failed run before, passed run after
  await point(page.locator('a[href="/changes"]'))
  await pause(1500)
  await point(page.getByRole('tab', { name: 'Deployment history' }))
  await pause(1200)
  const table = page.locator('.dependency-table').first()
  await table.scrollIntoViewIfNeeded()
  await focus(table)
  await page.mouse.move(900, (await table.boundingBox()).y + 60, { steps: 15 })
  await pause(6000)  // the gateway log
})

// -- Scene 7: memory: approve the resolution record; the same error again is recognised --------------
await scene('s7', async (page, { point, focus }) => {
  await page.goto(base + '/knowledge', { waitUntil: 'networkidle' })
  await signIn(page, 'Administrator')
  await page.reload({ waitUntil: 'networkidle' })
  await pause(1500)
  await point(page.locator('button', { hasText: 'Resolution: Blog crashes' }).filter({ hasText: /draft/i }).first())
  await pause(2500)
  await point(page.getByRole('button', { name: 'Review knowledge draft' }))
  await pause(600)
  await page.locator('.modal textarea').fill('Matches the code: findById is called without validating the id.')
  await point(page.locator('.modal').getByRole('button', { name: 'Record review' }))
  await pause(2500)
  // A new incident with the same error (created through the API, as an alert would), then its mission start.
  const second = await page.evaluate(async (logText) => {
    const csrf = (await (await fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: 'Incident Manager' }) })).json()).csrf
    const headers = { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }
    const incident = await (await fetch('/api/v1/incidents', { method: 'POST', headers, body: JSON.stringify({
      title: 'Blog went down again after a bad post URL', severity: 'High', environment: 'Production', service: 'team-blog',
      description: 'The blog stopped responding again; the hosting log shows the process exited right after a request for a post that does not exist.',
      impact: 'Readers could not open the blog for several minutes.', detectedAt: new Date().toISOString() }) })).json()
    const form = new FormData()
    form.append('file', new Blob([logText], { type: 'text/plain' }), 'hosting.log')
    await fetch(`/api/v1/incidents/${incident.id}/evidence/upload`, { method: 'POST', headers: { 'X-CSRF-Token': csrf }, body: form })
    localStorage.setItem('agentica-incident', incident.id)
    return incident.id
  }, (await import('node:fs')).readFileSync(log, 'utf8'))
  await page.goto(base + '/war-room', { waitUntil: 'networkidle' })
  await pause(1200)
  await point(page.getByRole('button', { name: 'Start agent mission' }))
  const memory = page.locator('text=Organizational memory').first()
  await memory.waitFor({ timeout: 60_000 })
  await memory.scrollIntoViewIfNeeded()
  await focus(memory)
  await page.mouse.move(1000, (await memory.boundingBox()).y + 10, { steps: 15 })
  await pause(6000)
  marks.s7.secondIncident = second
})

writeFileSync(join(out, 'marks.json'), JSON.stringify(marks, null, 2))
await context.close()
await browser.close()
console.log('done')
