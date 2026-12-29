import { CopyButton } from '@/components/copy-button'
import { Drawing } from '@/components/drawing'
import art from '@/data/hero-art.json'
import { agentPrompt } from '@/data/site'

export function Hero() {
  return (
    <main className="hero">
      <h1 className="sr-only">It’s done, bro.</h1>
      <p className="sr-only">
        One prompt for your coding agent. Start a new project, or strengthen the one you have.
      </p>
      <Drawing art={art.wide} className="drawing wide" />
      <Drawing art={art.tall} className="drawing tall" />
      <CopyButton text={agentPrompt} label="Copy prompt" className="copy-prompt" />
    </main>
  )
}
