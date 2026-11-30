import { useCallback, useState } from 'react'

export function useCopy(text: string): [boolean, () => Promise<void>] {
  const [copied, setCopied] = useState(false)

  const copy = useCallback(async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 2000)
  }, [text])

  return [copied, copy]
}
