import { chromium } from '@playwright/test'
const base = 'https://behave-kyndryl.happyglacier-e926a380.westus3.azurecontainerapps.io'
const S = process.argv[2]
const b = await chromium.launch(); const ctx = await b.newContext({ viewport: { width: 1600, height: 900 } }); const page = await ctx.newPage()
await page.goto(base + '/api/v1/health')
await page.evaluate(async () => { await fetch('/api/v1/auth/demo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ role: 'Incident Manager' }) }); localStorage.setItem('agentica-incident', 'INC-3E787939') })
await page.goto(base + '/war-room')
await page.getByRole('button', { name: 'Start agent mission' }).waitFor({ timeout: 120000 })
await page.waitForTimeout(2500)
await page.screenshot({ path: S + '/w1.png', fullPage: true })
console.log(JSON.stringify(await page.locator('main button').allInnerTexts()))
console.log((await page.locator('main').innerText()).slice(0, 2500))
await b.close()
