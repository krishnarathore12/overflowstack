import { Button } from '@/components/ui/button'
import { agentPrompt } from '@/data/site'
import { useCopy } from '@/lib/use-copy'

export function AgentPrompt() {
  const prompt = [agentPrompt.ask, agentPrompt.command, agentPrompt.then].join('\n\n')
  const [copied, copy] = useCopy(prompt)

  return (
    <div className="flex max-w-full items-center gap-2 rounded-2xl border bg-card py-2 pr-2 pl-4 text-left max-[359px]:pl-3 sm:gap-3 sm:pl-6">
      <p className="min-w-0 flex-1 truncate text-[0.9375rem] max-[359px]:text-[0.8125rem] sm:text-[1.0625rem]">
        Start <span className="hidden sm:inline">a new project </span>from{' '}
        <span className="hidden sm:inline">the </span>
        overflowstack
        <span className="hidden sm:inline"> template</span>…
      </p>
      <Button onClick={copy} className="grid h-11 shrink-0 place-items-center rounded-xl px-4 text-sm font-semibold max-[359px]:px-3 sm:h-10 sm:px-5">
        <span aria-hidden="true" className="invisible col-start-1 row-start-1">
          Copied
        </span>
        <span aria-live="polite" className="col-start-1 row-start-1">
          {copied ? 'Copied' : 'Copy'}
        </span>
      </Button>
    </div>
  )
}
