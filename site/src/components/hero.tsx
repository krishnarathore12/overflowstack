import { CopyButton } from '@/components/copy-button'
import { Drawing } from '@/components/drawing'
import art from '@/data/hero-art.json'
import { agentPrompt } from '@/data/site'

export function Hero() {
  return (
    <main className="hero">
      <h1 className="sr-only">Slop sinks here.</h1>
      <p className="sr-only">Paste one prompt, and your agent cleans up its own mess before you see it.</p>
      <Drawing art={art.wide} className="drawing wide" />
      <Drawing art={art.tall} className="drawing tall" />
      <CopyButton text={agentPrompt} label="Copy prompt" wide={art.wide.button} tall={art.tall.button} />
    </main>
  )
}
