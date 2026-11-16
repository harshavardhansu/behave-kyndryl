// Records the incident-report scene for the demo video: open the report preview from the War Room, scroll through the
// real PDF, download it. Uses full headless Chromium, which (unlike the default headless shell) can render PDFs.
//
//   node scripts/video/record_report.mjs <output-dir> <base-url> <incident-id>
import { chromium } from '@playwright/test'
import { mkdirSync, readFileSync, renameSync, writeFileSync, existsSync } from 'node:fs'
import { join } from 'node:path'

const [out, base, incidentId] = process.argv.slice(2)
mkdirSync(out, { recursive: true })
const marksFile = join(out, 'marks.json')
const marks = existsSync(marksFile) ? JSON.parse(readFileSync(marksFile, 'utf8')) : {}

const browser = await chromium.launch({ headless: true, channel: 'chromium' })
const context = await browser.newContext({
  viewport: { width: 1600, height: 900 }, deviceScaleFactor: 1, acceptDownloads: true,
  recordVideo: { dir: out, size: { width: 1600, height: 900 } },
})
await context.addInitScript(() => {   // the same visible pointer and accent click ring as record.mjs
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
      setTimeout(() => ring.remove(), 400)
    }, true)
  })
})
const pause = (ms) => new Promise((done) => setTimeout(done, ms))

const page = await context.newPage()
const started = Date.now()
const id = 's7r'
marks[id] = { waits: [], focus: [] }
const now = () => (Date.now() - started) / 1000
const point = async (locator, click = true) => {
  const box = await locator.boundingBox()
  if (box) await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 18 })
  await pause(250)
  if (click) await locator.click()
}
try {
  await page.goto(base + '/', { waitUntil: 'networkidle' })
  await page.evaluate(async (incident) => {
    await fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: 'Incident Manager' }) })
    localStorage.setItem('agentica-incident', incident)
  }, incidentId)
  await page.goto(base + '/war-room', { waitUntil: 'networkidle' })
  await pause(1500)
  await point(page.getByRole('button', { name: 'Incident report' }).first())
  const from = now()
  await page.locator('.report-preview iframe').waitFor({ timeout: 60_000 })
  await pause(2200)                                   // the PDF renders in the preview
  marks[id].waits.push([from, now()])
  const frame = page.locator('.report-preview')
  const box = await frame.boundingBox()
  marks[id].focus.push({ t: now(), x: box.x, y: box.y, w: box.width, h: box.height })
  await page.mouse.move(box.x + box.width * 0.62, box.y + box.height * 0.5, { steps: 16 })
  await pause(1200)
  for (let i = 0; i < 6; i++) { await page.mouse.wheel(0, 260); await pause(380) }   // through the report
  await pause(900)
  const downloading = page.waitForEvent('download')
  await point(page.getByRole('button', { name: 'Download PDF' }))
  const download = await downloading
  await download.saveAs(join(out, `${incidentId}-incident-report.pdf`))
  await pause(2200)                                   // "Incident report (PDF) downloaded."
} finally {
  marks[id].length = now()
  const video = page.video()
  await page.close()
  renameSync(await video.path(), join(out, `${id}.webm`))
  writeFileSync(marksFile, JSON.stringify(marks, null, 2))
  await context.close()
  await browser.close()
  console.log(id, 'recorded', marks[id].length.toFixed(1), 's')
}
