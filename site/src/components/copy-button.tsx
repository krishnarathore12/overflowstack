import { Check, Copy } from 'lucide-react'
import { useRef } from 'react'

import { Button } from '@/components/ui/button'
import { useCopy } from '@/lib/use-copy'

type CopyButtonProps = {
  text: string
  label: string
  showIcon?: boolean
  variant?: 'default' | 'ghost'
  className?: string
}

export function CopyButton({ text, label, showIcon = true, variant, className }: CopyButtonProps) {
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
      <Button onClick={handleCopy} variant={variant} className={className} aria-live="polite">
        {showIcon && (copied ? <Check /> : <Copy />)}
        {copied ? 'Copied' : label}
      </Button>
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
