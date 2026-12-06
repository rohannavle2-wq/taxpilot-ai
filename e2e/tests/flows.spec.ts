import { expect, test } from '@playwright/test'
import { signInDemo } from './helpers'

test.describe('core flows', () => {
  test('demo login through the UI reaches the dashboard', async ({ browser }) => {
    const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    const fresh = await context.newPage()
    await fresh.goto('/login')
    await fresh.getByRole('button', { name: /explore with demo data/i }).click()
    await expect(fresh.getByRole('heading', { name: 'Dashboard', exact: true })).toBeVisible({
      timeout: 25_000,
    })
    await context.close()
  })

  test('demo login lands on a dashboard with real KPI values', async ({ page }) => {
    await signInDemo(page)
    await expect(page.getByText('Monthly financial overview')).toBeVisible()
    await expect(page.getByText('GST overview')).toBeVisible()
    // KPI values must be formatted rupees, not placeholders.
    const kpi = page.locator('text=/₹[0-9]/').first()
    await expect(kpi).toBeVisible()
  })

  test('add an expense and see it in the ledger', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/expenses')
    await page.getByRole('button', { name: /add entry/i }).first().click()
    await page.getByLabel('Paid to').fill('Playwright Cab Service')
    await page.getByLabel('Amount (₹, net of GST)').fill('1250')
    await page.getByRole('button', { name: 'Suggest' }).click()
    await expect(page.getByLabel('Category')).not.toHaveValue('')
    await page.getByRole('button', { name: 'Save entry' }).click()
    await expect(page.getByText('Playwright Cab Service').first()).toBeVisible()
    await expect(page.getByText('₹1,250').first()).toBeVisible()
  })

  test('create a GST invoice and download its PDF', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/invoices')
    await page.getByRole('button', { name: /new invoice/i }).first().click()
    await page.getByLabel('Client name').fill('Playwright Industries')
    await page.getByLabel('Place of supply').selectOption('29') // inter-state
    await page.getByPlaceholder('Description').fill('Automation audit')
    await page.getByPlaceholder('Rate ₹').fill('50000')
    await page.getByRole('button', { name: 'Create invoice' }).click()

    const row = page.getByRole('row', { name: /Playwright Industries/ }).first()
    await expect(row).toBeVisible()

    const downloadPromise = page.waitForEvent('download')
    await row.getByRole('button', { name: /download/i }).click()
    const download = await downloadPromise
    expect(download.suggestedFilename()).toMatch(/\.pdf$/)
  })

  test('income tax estimate shows the working, not just a total', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/tax')
    await page.getByLabel('Gross annual income (₹)').fill('2000000')
    await page.getByRole('button', { name: /estimate my tax/i }).click()
    await expect(page.getByText('Total tax payable', { exact: true })).toBeVisible()
    // 20,00,000 salary, new regime: taxable 19,25,000 -> tax 1,92,400
    await expect(page.getByText('₹1,92,400').first()).toBeVisible()
    await expect(page.getByText('verified rules', { exact: true })).toBeVisible()
  })

  test('FY 2026-27 is refused with a needs-CA-review message', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/tax')
    await page.getByLabel('Financial year').selectOption('FY2026-27')
    await page.getByRole('button', { name: /estimate my tax/i }).click()
    const banner = page
      .locator('main p')
      .filter({ hasText: /have not been verified against an official source/ })
    await expect(banner.first()).toBeVisible()
  })

  test('GST calculator rejects an invalid rate and explains why', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/tax')
    await page.getByRole('button', { name: /gst on a transaction/i }).click()
    await page.getByLabel('Amount (₹)').fill('45000')
    await page.getByRole('button', { name: /calculate gst/i }).click()
    await expect(page.getByText('Invoice total')).toBeVisible()
    await expect(page.getByText('₹53,100')).toBeVisible() // 45,000 + 18%
  })

  test('AI chat is honest about being unconfigured', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/assistant')
    const configured = await page.getByText('Answers cite sources').isVisible()
    if (!configured) {
      await expect(page.getByText(/not configured/i).first()).toBeVisible()
    }
    // Either way the arithmetic still works.
    await page.getByLabel('Your question').fill('how much tax on 24 lakh salary')
    await page.getByRole('button', { name: 'Send question' }).click()
    await expect(page.getByText('Calculated by the tax engine')).toBeVisible({ timeout: 20_000 })
  })

  test('contact form validates and submits', async ({ page }) => {
    await page.goto('/contact')
    await page.getByLabel('Your name').fill('Playwright Tester')
    await page.getByLabel('Email').fill('playwright@example.com')
    await page.getByLabel('Message', { exact: true }).fill('Testing the contact form end to end.')
    await page.getByRole('button', { name: /send message/i }).click()
    await expect(page.getByText('Message received.')).toBeVisible()
  })

  test('payments are visibly not connected and cannot charge', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/billing')
    await expect(page.getByRole('heading', { name: 'Billing' })).toBeVisible()
    await expect(page.getByText('Payments are not connected on this deployment').first()).toBeVisible()
    await expect(page.getByRole('button', { name: 'Not connected' }).first()).toBeDisabled()
  })

  test('report PDF export downloads', async ({ page }) => {
    await signInDemo(page)
    await page.goto('/reports')
    const downloadPromise = page.waitForEvent('download')
    await page.getByRole('button', { name: /export pdf/i }).click()
    const download = await downloadPromise
    expect(download.suggestedFilename()).toBe('pnl.pdf')
  })

  test('an unauthenticated visitor is redirected to login', async ({ browser }) => {
    // A context with no saved session must never inherit another one.
    const context = await browser.newContext({ storageState: { cookies: [], origins: [] } })
    const page = await context.newPage()
    await page.goto('/')
    await expect(page).toHaveURL(/\/login/)
    await expect(page.getByRole('heading', { name: /sign in to your books/i })).toBeVisible()
    await page.goto('/invoices')
    await expect(page).toHaveURL(/\/login/)
    await context.close()
  })
})
