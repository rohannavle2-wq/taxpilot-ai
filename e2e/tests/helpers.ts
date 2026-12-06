import { expect, type Page } from '@playwright/test'

/** Open the dashboard using the session saved by auth.setup.ts. */
export async function signInDemo(page: Page) {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Dashboard', exact: true })).toBeVisible({
    timeout: 25_000,
  })
}

/** Fail if the document is wider than the viewport (horizontal overflow). */
export async function expectNoHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => {
    const doc = document.documentElement
    const body = document.body
    return Math.max(doc.scrollWidth, body.scrollWidth) - doc.clientWidth
  })
  expect(overflow, 'horizontal overflow in px').toBeLessThanOrEqual(1)
}

/** Every non-inline interactive control should be at least `min` px. */
export async function expectTapTargets(page: Page, min = 40) {
  const tooSmall = await page.evaluate((minimum) => {
    const selector = 'a, button, [role="button"], select'
    const offenders: string[] = []
    document.querySelectorAll<HTMLElement>(selector).forEach((el) => {
      const style = window.getComputedStyle(el)
      if (style.display === 'none' || style.visibility === 'hidden') return
      const rect = el.getBoundingClientRect()
      if (rect.width === 0 || rect.height === 0) return
      if (el.tagName === 'A' && style.display === 'inline') return
      if (Math.min(rect.width, rect.height) < minimum) {
        offenders.push(
          `${el.tagName}:${(el.textContent || '').trim().slice(0, 24)} ${Math.round(rect.width)}x${Math.round(rect.height)}`,
        )
      }
    })
    return offenders
  }, min)
  expect(tooSmall, `controls below ${min}px`).toEqual([])
}
