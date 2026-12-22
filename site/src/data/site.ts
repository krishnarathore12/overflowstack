export type Check = {
  name: string
  stops: string
  seconds: number
  quick: boolean
}

export const checks: Check[] = [
  { name: 'structure', stops: 'Files in the wrong folder, half-built features', seconds: 0.1, quick: true },
  { name: 'no-comments-python', stops: 'Comments that hide a workaround in Python', seconds: 0.1, quick: true },
  { name: 'no-comments-typescript', stops: 'Comments that hide a workaround in TypeScript', seconds: 0.0, quick: true },
  { name: 'ratchet', stops: 'Skipped tests, deleted tests, silenced warnings', seconds: 0.2, quick: true },
  { name: 'backend-format', stops: 'Unformatted Python', seconds: 0.1, quick: true },
  { name: 'backend-lint', stops: 'Bug-prone Python', seconds: 0.1, quick: true },
  { name: 'backend-types', stops: 'Type errors in Python', seconds: 1.2, quick: true },
  { name: 'backend-imports', stops: 'One feature reaching into another', seconds: 0.5, quick: true },
  { name: 'api-contract', stops: 'API changes missing from the frontend types', seconds: 1.4, quick: true },
  { name: 'frontend-routes', stops: 'A new page missing from the generated route list', seconds: 1.1, quick: true },
  { name: 'frontend-format', stops: 'Unformatted TypeScript', seconds: 0.6, quick: true },
  { name: 'frontend-lint', stops: 'Unhandled promises, untyped values', seconds: 0.8, quick: true },
  { name: 'frontend-design', stops: 'Hard-coded colors, one-off sizes, and nested cards', seconds: 0.2, quick: true },
  { name: 'frontend-types', stops: 'Type errors in TypeScript', seconds: 0.7, quick: true },
  { name: 'frontend-tests', stops: 'Broken behaviour on screen', seconds: 2.8, quick: true },
  { name: 'database', stops: 'A database that is not running', seconds: 0.9, quick: false },
  { name: 'backend-tests', stops: 'Broken behaviour, table changes with no migration', seconds: 7.5, quick: false },
  { name: 'backend-unused-packages', stops: 'Packages used but not declared', seconds: 1.9, quick: false },
  { name: 'frontend-unused', stops: 'Files, exports and packages nobody uses', seconds: 1.3, quick: false },
  { name: 'frontend-build', stops: 'A production build that fails', seconds: 1.4, quick: false },
  { name: 'browser-tests', stops: 'Broken user flows or unreadable text in a browser', seconds: 18.1, quick: false },
]

export type Moment = {
  when: string
  what: string
  runs: string
}

export const moments: Moment[] = [
  {
    when: 'After each edit',
    what: 'The formatter, linter, comment and design checks run on the edited file.',
    runs: 'Claude Code hook',
  },
  {
    when: 'End of a turn',
    what: 'The quick checks run. A failure sends the agent back to fix it, up to four times.',
    runs: 'make verify-fast',
  },
  {
    when: 'Commit',
    what: 'A scan for credentials, then the quick checks. A failing commit is refused.',
    runs: 'git pre-commit',
  },
  {
    when: 'Push',
    what: `All ${checks.length} checks run, including database tests, API fuzzing and browser tests.`,
    runs: 'make verify',
  },
  {
    when: 'Pull request',
    what: 'Everything again in CI, plus a list of anything that lowered the bar. A person merges.',
    runs: 'GitHub Actions',
  },
]

export const failure = {
  command: 'make check name=browser-tests',
  lines: [
    { text: '1 failed  a note added through the form is listed first', tone: 'bad' },
    { text: 'What the backend logged during that test:', tone: 'quiet' },
    { text: '[d95ce780cc96a863]', tone: 'plain' },
    { text: '  error unhandled_error', tone: 'plain' },
    { text: '    File "notes/service.py", line 18, in create_note', tone: 'good' },
    { text: '      raise RuntimeError("planted crash")', tone: 'plain' },
    { text: '  500 POST /api/notes 40.2ms queries=0', tone: 'plain' },
  ],
} as const

export const talkId = 'O_zcc6Xl12g'
export const talkUrl = `https://youtu.be/${talkId}`
export const talkEmbed = `https://www.youtube-nocookie.com/embed/${talkId}?autoplay=1&rel=0`
export const repoUrl = 'https://github.com/krishnarathore12/overflowstack'
export const startCommands = ['uvx copier copy gh:krishnarathore12/overflowstack my-app', 'cd my-app && make setup && make doctor && make verify']
export const agentPrompt = {
  ask: 'Start a new project from the overflowstack template. Ask me what to call it first.',
  command: 'uvx copier copy --defaults -d project_name="<name>" gh:krishnarathore12/overflowstack <folder>',
  then: 'Then, inside the new folder, run make setup, make doctor and make verify. Fix whatever they report until all three pass. If a tool is missing, tell me before you install anything. Read AGENTS.md before you write any code. From then on, a task is finished only when make verify passes.',
}
