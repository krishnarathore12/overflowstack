export const repoUrl = 'https://github.com/krishnarathore12/overflowstack'

export const agentPrompt = [
  'Inspect this folder. If it’s empty, set up overflowstack. If there’s code, test its behavior before changing it.',

  'Read the project instructions and README if present. Preserve uncommitted work. If the target is unclear, ask me before editing. Ask before installing missing tools. Use only local or test data.',

  `For a new project, ask what I’m building and its display name. Check the prerequisites at ${repoUrl}. Choose a new, unused folder based on the name. Substitute the answers in this command.`,

  'uvx copier copy --defaults -d project_name="<display name>" gh:krishnarathore12/overflowstack <new-folder>',

  'Enter the new folder and read AGENTS.md. In Claude Code, wait for me to type /cd with the full project path or reopen the session there so hooks run. Run make setup, make doctor and make verify in order. Resolve setup issues. Then run make dev and show me the starting look at /design. Ask whether to keep it or choose our own colors, font, corners, motion and row height, and follow the design-system skill either way. Let me approve the look before building the first feature.',

  'If .copier-answers.yml names overflowstack, the project already uses it. Ask whether I want the newest release or help with a feature. To update, start from a clean git status, run uvx copier update --defaults and follow what it prints. Then run make template-news and make verify. A newer release can bring new checks that fail on old code: tell me what they found, then fix it. Keep the app’s current look unless I ask for the new one.',

  `For any other existing project, ask whether I want to move it into overflowstack or only refactor one feature. To move it, follow ${repoUrl}/blob/main/skills/adopt/SKILL.md exactly.`,

  'To refactor one feature, keep the project’s stack and conventions, and never scaffold over it or update its template. Ask which feature if unspecified. Run its checks, record existing failures and add tests for any uncovered behavior you’ll touch. Refactor only that feature in small steps. Preserve the UI, public APIs and data.',

  'Verify the result with the project’s tests, lint, type checks and build, including make verify if defined. Compare against the baseline when available. Fix regressions without weakening checks. No check can tell if a screen is good, so show me each page that changed. Report the changes, commands, passes, failures and anything you couldn’t verify.',
].join('\n\n')
