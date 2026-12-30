import { spawn } from 'node:child_process'
import { relative } from 'node:path'
import { fileURLToPath } from 'node:url'

import { z } from 'zod'

const FOUND_PROBLEMS_EXIT_CODE = 2
const DECIDED_WHEN_THE_DESIGN_SYSTEM_IS_APPROVED = new Set([
  'ai-color-palette',
  'cream-palette',
  'overused-font',
])
const frontend = fileURLToPath(new URL('.', import.meta.url))
const program = fileURLToPath(
  new URL('node_modules/.bin/impeccable', import.meta.url),
)

const findingsSchema = z.array(
  z.object({
    antipattern: z.string(),
    description: z.string().default(''),
    file: z.string().default(''),
    line: z.number().default(0),
    selector: z.string().default(''),
    snippet: z.string().default(''),
  }),
)

export type Finding = z.infer<typeof findingsSchema>[number]

export function detect(targets: string[]): Promise<Finding[]> {
  const options = ['--json', '--no-config', '--no-advisory']
  return new Promise((resolve, reject) => {
    const scan = spawn(program, ['detect', ...options, ...targets])
    let found = ''
    let trouble = ''
    scan.stdout.on('data', (part: Buffer) => {
      found += part.toString()
    })
    scan.stderr.on('data', (part: Buffer) => {
      trouble += part.toString()
    })
    scan.on('error', reject)
    scan.on('close', (code) => {
      if (code !== 0 && code !== FOUND_PROBLEMS_EXIT_CODE) {
        reject(new Error(`The design scan did not run: ${trouble}`))
        return
      }
      resolve(
        findingsSchema
          .parse(JSON.parse(found))
          .filter(
            ({ antipattern }) =>
              !DECIDED_WHEN_THE_DESIGN_SYSTEM_IS_APPROVED.has(antipattern),
          ),
      )
    })
  })
}

if (import.meta.main) {
  const given = process.argv.slice(2)
  const findings = await detect(given.filter((word) => word !== '--json'))
  if (given.includes('--json')) {
    process.stdout.write(
      JSON.stringify(
        findings.map(({ antipattern, description, file, line, snippet }) => ({
          rule: antipattern,
          path: relative(frontend, file),
          line,
          message: `${snippet} ${description}`,
        })),
      ),
    )
  } else {
    for (const { antipattern, description, file, line, snippet } of findings) {
      process.stdout.write(
        `${relative(frontend, file)}:${line} [${antipattern}] ${snippet}\n  ${description}\n`,
      )
    }
  }
  process.exitCode = findings.length === 0 ? 0 : 1
}
