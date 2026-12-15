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
  { name: 'ratchet', stops: 'Skipped tests, deleted tests, silenced warnings', seconds: 0.1, quick: true },
  { name: 'backend-format', stops: 'Unformatted Python', seconds: 0.0, quick: true },
  { name: 'backend-lint', stops: 'Bug-prone Python', seconds: 0.1, quick: true },
  { name: 'backend-types', stops: 'Type errors in Python', seconds: 1.2, quick: true },
  { name: 'backend-imports', stops: 'One feature reaching into another', seconds: 0.6, quick: true },
  { name: 'api-contract', stops: 'A server change the screens never heard about', seconds: 1.5, quick: true },
  { name: 'frontend-format', stops: 'Unformatted TypeScript', seconds: 0.6, quick: true },
  { name: 'frontend-lint', stops: 'Unhandled promises, untyped values', seconds: 0.8, quick: true },
  { name: 'frontend-design', stops: 'Raw colours, boxes inside boxes, other signs of AI design', seconds: 0.2, quick: true },
  { name: 'frontend-types', stops: 'Type errors in TypeScript', seconds: 0.9, quick: true },
  { name: 'frontend-tests', stops: 'Broken behaviour on screen', seconds: 2.6, quick: true },
  { name: 'database', stops: 'A database that is not running', seconds: 1.3, quick: false },
  { name: 'backend-tests', stops: 'Broken behaviour, table changes with no migration', seconds: 5.1, quick: false },
  { name: 'backend-unused-packages', stops: 'Packages used but not declared', seconds: 0.4, quick: false },
  { name: 'frontend-unused', stops: 'Files, exports and packages nobody uses', seconds: 1.5, quick: false },
  { name: 'frontend-build', stops: 'A production build that fails', seconds: 1.2, quick: false },
  { name: 'browser-tests', stops: 'A user flow that fails, or text nobody can read, in a real browser', seconds: 12.2, quick: false },
]

export type Moment = {
  when: string
  what: string
  runs: string
}

export const moments: Moment[] = [
  {
    when: 'After each edit',
    what: 'The formatter, the linter, the no-comments check and the design check run on the file that changed.',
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
    what: 'All 20 checks, with the database, API fuzzing and a real browser.',
    runs: 'make verify',
  },
  {
    when: 'Pull request',
    what: 'Everything again in CI, plus a list of anything that lowered the bar. A person merges.',
    runs: 'GitHub Actions',
  },
]

export type Layer = {
  place: string
  talk: string
  here: string
}

export const layers: Layer[] = [
  {
    place: 'The codebase',
    talk: 'Shape the code so the wrong thing is hard to write.',
    here: 'One folder per feature, and features cannot import each other.',
  },
  {
    place: 'Static analysis',
    talk: 'Lint rules, types and tests catch a mistake in seconds.',
    here: 'Fifteen quick checks, each with a message that says what to do.',
  },
  {
    place: 'Verification',
    talk: 'The agent runs the real thing and shows that it works.',
    here: 'Tests against a real Postgres, API fuzzing and a real browser.',
  },
  {
    place: 'Written rules',
    talk: 'Instructions are easy to skim past, so keep them short.',
    here: 'A two-line instructions file, and a check that stops it growing.',
  },
  {
    place: 'Human review',
    talk: 'The most expensive place to catch anything.',
    here: 'The pull request lists whatever lowered the bar. A person merges.',
  },
]

export const talkId = 'O_zcc6Xl12g'
export const talkUrl = `https://youtu.be/${talkId}`
export const talkThumbnail = `https://i.ytimg.com/vi/${talkId}/maxresdefault.jpg`
export const talkEmbed = `https://www.youtube-nocookie.com/embed/${talkId}?autoplay=1&rel=0`
export const repoUrl = 'https://github.com/krishnarathore12/overflowstack'
export const startCommands = ['uvx copier copy gh:krishnarathore12/overflowstack my-app', 'cd my-app && make setup && make verify']
export const agentPrompt = {
  ask: 'Start a new project from the overflowstack template. Ask me what to call it first.',
  command: 'uvx copier copy --defaults -d project_name="<name>" gh:krishnarathore12/overflowstack <folder>',
  then: 'Then, inside the new folder, run make setup, make doctor and make verify. Fix whatever they report until all three pass. If a tool is missing, tell me before you install anything. Read AGENTS.md before you write any code. From then on, a task is finished only when make verify passes.',
}
