import { writeFile } from 'node:fs/promises'

import { test as base } from '@playwright/test'

export const test = base.extend<{ requestIds: string[] }>({
  requestIds: [
    async ({ page }, use, testInfo) => {
      const ids: string[] = []
      page.on('response', (response) => {
        const id = response.headers()['x-request-id']
        if (id !== undefined) {
          ids.push(id)
        }
      })
      await use(ids)
      if (testInfo.status !== testInfo.expectedStatus) {
        await writeFile(
          testInfo.outputPath('requests.json'),
          JSON.stringify({ title: testInfo.title, ids }),
        )
      }
    },
    { auto: true },
  ],
})
