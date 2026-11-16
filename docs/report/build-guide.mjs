// Builds the team guide PDF from team-guide.html (the project report plus demo, deck, glossary and judge Q&A).
//
//   python3 docs/report/diagrams.py         (only when a diagram changes)
//   node docs/report/build.mjs [output.pdf]
//
// Replaces [[BK]] / [[HK]] with the two-colour names, inlines diagrams/<name>.svg for [[SVG:name]], and prints A4 with page numbers.
import { chromium } from '@playwright/test'
import { readFileSync, writeFileSync, rmSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const out = resolve(process.argv[2] ?? join(here, '..', '..', 'video-output', 'Behave-Kyndryl-Team-Guide.pdf'))
const html = readFileSync(join(here, 'team-guide.html'), 'utf8')
  .replaceAll('[[BK]]', '<span class="bk"><span class="b">Behave</span> <span class="k">Kyndryl</span></span>')
  .replaceAll('[[HK]]', '<span class="hk"><span class="b">Hac</span><span class="k">Kyn</span></span>')
  .replace(/\[\[SVG:([a-z_]+)\]\]/g, (_, name) => readFileSync(join(here, 'diagrams', `${name}.svg`), 'utf8').replace('About $70 a month', 'About $80 a month').replace('198 tests', '206 tests'))
const built = join(here, '.build.html')
writeFileSync(built, html)

const browser = await chromium.launch()
const page = await browser.newPage()
await page.goto('file://' + built, { waitUntil: 'networkidle' })
await page.evaluate(() => document.fonts.ready)
await page.pdf({
  path: out, format: 'A4', printBackground: true, preferCSSPageSize: true, displayHeaderFooter: true,
  headerTemplate: '<div></div>',
  footerTemplate: `<div style="width:100%;font-size:7.5px;color:#111;font-family:Inter,Helvetica,Arial;padding:0 16mm;display:flex;justify-content:space-between">
    <span><span style="color:#29707a">Behave</span> <span style="color:#ff462d">Kyndryl</span> · Team <span style="color:#29707a">Hac</span><span style="color:#ff462d">Kyn</span> · Agentic AI Kyndryl U.S. Hackathon</span>
    <span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`,
})
await browser.close()
rmSync(built)
console.log('report written:', out)
