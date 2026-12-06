import { test as setup, expect } from '@playwright/test'

const STATE = '.auth/demo.json'

/**
 * Sign in once per run and reuse the session. Keeps the demo-login rate limit
 * meaningful (it protects the real endpoint) instead of tripping it in tests.
 */
setup('authenticate as the demo workspace', async ({ page, request }) => {
  const response = await request.post('/api/auth/demo')
  expect(response.ok()).toBeTruthy()
  const tokens = await response.json()

  await page.goto('/login')
  await page.evaluate(
    ([access, refresh]) => {
      localStorage.setItem('taxpilot.access', access)
      localStorage.setItem('taxpilot.refresh', refresh)
      localStorage.setItem('taxpilot.analytics-consent', 'denied')
    },
    [tokens.access_token, tokens.refresh_token],
  )
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Dashboard', exact: true })).toBeVisible()
  await page.context().storageState({ path: STATE })
})
