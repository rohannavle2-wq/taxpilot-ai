import { expect, test } from '@playwright/test'
import { expectNoHorizontalOverflow, expectTapTargets, signInDemo } from './helpers'

const WIDTHS = [375, 390, 768, 1280]

test.describe('responsive layout', () => {
  for (const width of WIDTHS) {
    test(`dashboard fits ${width}px with no overflow`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await signInDemo(page)
      await expectNoHorizontalOverflow(page)
      await expect(page.getByText('Total income', { exact: false }).first()).toBeVisible()
      await expect(page.getByText('Estimated tax', { exact: false }).first()).toBeVisible()
    })
  }

  for (const width of [375, 1280]) {
    test(`reports page fits ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await signInDemo(page)
      await page.goto('/reports')
      await expect(page.getByRole('heading', { name: 'Financial reports' })).toBeVisible()
      await expectNoHorizontalOverflow(page)
    })
  }

  test('invoice table scrolls inside its container on mobile', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 900 })
    await signInDemo(page)
    await page.goto('/invoices')
    await expect(page.getByRole('heading', { name: 'Invoices' })).toBeVisible()
    // The page itself must not overflow; tables scroll within .table-wrap.
    await expectNoHorizontalOverflow(page)
  })

  test('mobile navigation drawer opens and closes', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await signInDemo(page)
    await page.getByRole('button', { name: 'Open menu' }).click()
    await expect(page.getByRole('navigation', { name: 'Main' }).first()).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('button', { name: 'Open menu' })).toBeVisible()
  })

  test('tap targets are at least 40px on desktop', async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 })
    await signInDemo(page)
    await expectTapTargets(page, 40)
  })
})

test.describe('pages render every route', () => {
  const routes: [string, string][] = [
    ['/', 'Dashboard'],
    ['/assistant', 'AI Accountant'],
    ['/tax', 'Tax Assistant'],
    ['/invoices', 'Invoices'],
    ['/expenses', 'Expenses'],
    ['/reports', 'Financial reports'],
    ['/documents', 'Document analyzer'],
    ['/planning', 'Tax planning'],
    ['/settings', 'Settings'],
    ['/billing', 'Billing'],
    ['/contact', 'Contact us'],
  ]

  for (const [path, heading] of routes) {
    test(`${path} renders "${heading}"`, async ({ page }) => {
      await signInDemo(page)
      await page.goto(path)
      await expect(page.getByRole('heading', { name: heading, exact: false }).first()).toBeVisible()
      await expectNoHorizontalOverflow(page)
    })
  }

  test('unknown route shows the 404 page', async ({ page }) => {
    await page.goto('/this-route-does-not-exist')
    await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
    await expect(page.getByText('Error 404')).toBeVisible()
  })

  test('legal pages render', async ({ page }) => {
    await page.goto('/privacy')
    await expect(page.getByRole('heading', { name: 'Privacy notice' })).toBeVisible()
    await page.goto('/terms')
    await expect(page.getByRole('heading', { name: 'Terms of use' })).toBeVisible()
  })
})

test.describe('head metadata and link previews', () => {
  test('home page carries lang, canonical, OG and Twitter tags', async ({ page }) => {
    await page.goto('/login')
    const head = page.locator('head')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en-IN')
    await expect(head.locator('link[rel="canonical"]')).toHaveAttribute('href', /taxpilot/)
    await expect(head.locator('meta[property="og:title"]')).toHaveAttribute('content', /TaxPilot/)
    await expect(head.locator('meta[property="og:image"]')).toHaveAttribute('content', /og-image\.png/)
    await expect(head.locator('meta[property="og:image:width"]')).toHaveAttribute('content', '1200')
    await expect(head.locator('meta[property="og:image:height"]')).toHaveAttribute('content', '630')
    await expect(head.locator('meta[name="twitter:card"]')).toHaveAttribute('content', 'summary_large_image')
    await expect(head.locator('meta[name="description"]')).toHaveAttribute('content', /.+/)
  })

  test('OG image is served at 1200x630', async ({ request }) => {
    const response = await request.get('/og-image.png')
    expect(response.status()).toBe(200)
    expect(response.headers()['content-type']).toContain('image/png')
    const body = await response.body()
    // PNG IHDR: width and height are big-endian uint32 at offsets 16 and 20.
    expect(body.readUInt32BE(16)).toBe(1200)
    expect(body.readUInt32BE(20)).toBe(630)
  })

  test('robots.txt and sitemap.xml are served', async ({ request }) => {
    const robots = await request.get('/robots.txt')
    expect(robots.status()).toBe(200)
    expect(await robots.text()).toContain('Sitemap:')
    const sitemap = await request.get('/sitemap.xml')
    expect(sitemap.status()).toBe(200)
    expect(await sitemap.text()).toContain('<urlset')
  })
})

test.describe('links', () => {
  test('no in-app link on the signed-in shell returns 404', async ({ page }) => {
    await signInDemo(page)
    const hrefs = new Set<string>()
    for (const path of ['/', '/invoices', '/reports', '/settings', '/contact']) {
      await page.goto(path)
      const links = await page.locator('a[href^="/"]').evaluateAll((nodes) =>
        nodes.map((n) => (n as HTMLAnchorElement).getAttribute('href') || ''),
      )
      links.forEach((href) => {
        if (href && !href.startsWith('/api') && href !== '#') hrefs.add(href.split('#')[0])
      })
    }
    const failures: { href: string; status: number }[] = []
    for (const href of hrefs) {
      const response = await page.request.get(href)
      if (response.status() >= 400) failures.push({ href, status: response.status() })
    }
    expect(failures).toEqual([])
  })
})
