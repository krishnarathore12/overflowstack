import { useCallback, useEffect, useRef, useState } from 'react'

export function useCopy(text: string): [boolean, () => Promise<void>] {
  const [copied, setCopied] = useState(false)
  const reset = useRef<number | undefined>(undefined)

  useEffect(() => () => window.clearTimeout(reset.current), [])

  const copy = useCallback(async () => {
    await navigator.clipboard.writeText(text)
    window.clearTimeout(reset.current)
    setCopied(true)
    reset.current = window.setTimeout(() => setCopied(false), 2000)
  }, [text])

  return [copied, copy]
}
