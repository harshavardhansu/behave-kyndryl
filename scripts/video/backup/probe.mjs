import { chromium } from '@playwright/test'
const base = 'https://behave-kyndryl.happyglacier-e926a380.westus3.azurecontainerapps.io'
const S = process.argv[2]
const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 900 } }); const page = await ctx.newPage()
await page.goto(base + '/api/v1/health')
await page.evaluate(async () => fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: 'Incident Manager' }) }))
const t0 = Date.now()
await page.goto(base + '/incidents')
await page.getByRole('button', { name: 'Create incident' }).first().waitFor({ timeout: 120000 })
console.log('loaded in', (Date.now() - t0) / 1000)
await page.waitForTimeout(1500); await page.screenshot({ path: S + '/p_incidents.png' })
await page.getByRole('button', { name: 'Create incident' }).first().click(); await page.waitForTimeout(1200)
await page.screenshot({ path: S + '/p_modal.png' })
console.log(JSON.stringify(await page.locator('.modal [role=tab]').allInnerTexts()))
for (const m of ['Error logs', 'Source file', 'GitHub repository']) {
  await page.locator('.modal .input-method', { hasText: m }).click(); await page.waitForTimeout(2500)
  await page.screenshot({ path: S + `/p_m_${m.split(' ')[0]}.png`, fullPage: false })
}
const tab = page.locator('.modal [role=tab]', { hasText: /import/i })
if (await tab.count()) { await tab.first().click(); await page.waitForTimeout(1200); await page.screenshot({ path: S + '/p_import.png' }) }
await b.close()
