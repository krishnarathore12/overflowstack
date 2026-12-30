import { useRef } from 'react'

import { Button } from '@/components/ui/button'
import { useCopy } from '@/lib/use-copy'

type Face = { icon: string; label: string }

export type ButtonArt = { box: number[]; shape: string; ready: Face; copied: Face }

type CopyButtonProps = { text: string; label: string; wide: ButtonArt; tall: ButtonArt }

export function CopyButton({ text, label, wide, tall }: CopyButtonProps) {
  const [copied, copy] = useCopy(text)
  const fallback = useRef<HTMLDialogElement>(null)

  async function handleCopy() {
    try {
      await copy()
    } catch {
      fallback.current?.showModal()
      fallback.current?.querySelector('textarea')?.select()
    }
  }

  return (
    <>
      <button type="button" onClick={handleCopy} className="copy-prompt" aria-live="polite">
        <span className="sr-only">{copied ? 'Copied' : label}</span>
        <BentButton art={wide} copied={copied} className="wide" />
        <BentButton art={tall} copied={copied} className="tall" />
      </button>
      <dialog
        ref={fallback}
        aria-label={label}
        className="m-auto w-[min(32rem,90vw)] rounded-xl border bg-card p-5 text-left font-sans text-foreground backdrop:bg-black/75"
      >
        <p className="text-base">Clipboard access is blocked. Copy the selected text manually.</p>
        <textarea
          aria-label={label}
          className="my-5 w-full rounded-lg border bg-background p-3 font-mono text-sm"
          readOnly
          rows={7}
          value={text}
        />
        <form method="dialog" className="text-right">
          <Button type="submit">Close</Button>
        </form>
      </dialog>
    </>
  )
}

function BentButton({ art, copied, className }: { art: ButtonArt; copied: boolean; className: string }) {
  const face = copied ? art.copied : art.ready

  return (
    <svg className={className} viewBox={art.box.join(' ')} aria-hidden="true">
      <g className="focus-ring" strokeLinejoin="round">
        <path d={art.shape} stroke="#fff" strokeWidth="12" />
        <path d={art.shape} stroke="var(--background)" strokeWidth="8" />
      </g>
      <path className="shape" d={art.shape} />
      <path
        d={face.icon}
        fill="none"
        stroke="var(--background)"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d={face.label} fill="var(--background)" />
    </svg>
  )
}
