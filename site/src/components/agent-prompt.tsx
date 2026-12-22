import { CopyButton } from '@/components/copy-button'
import { agentPrompt } from '@/data/site'

const prompt = [agentPrompt.ask, agentPrompt.command, agentPrompt.then].join('\n\n')

export function AgentPrompt() {
  return (
    <div className="mx-auto mt-7 max-w-2xl text-left sm:mt-9">
      <p className="flex items-end gap-2 pl-4 text-xs text-primary sm:pl-6">
        <svg
          aria-hidden="true"
          width="20"
          height="23"
          viewBox="0 0 20 23"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
        >
          <path d="M3 23V9a4 4 0 0 1 4-4h12m-4-4 4 4-4 4" />
        </svg>
        <span className="mb-2.5">
          <span className="hidden sm:inline">To get started, paste</span>
          <span className="sm:hidden">Paste</span> this into your coding agent
        </span>
      </p>
      <div className="flex items-center gap-3 rounded-2xl border bg-card py-4 pr-3 pl-4 sm:gap-6 sm:pl-6 sm:pr-4">
        <p className="min-w-0 flex-1 text-sm leading-snug font-medium sm:text-[1.0625rem]">
          {agentPrompt.ask.replace(/\.$/, '...')}
        </p>
        <CopyButton
          text={prompt}
          label="Copy"
          showIcon={false}
          className="h-11 w-20 rounded-full font-semibold sm:h-10 sm:w-[5.625rem]"
        />
      </div>
    </div>
  )
}
