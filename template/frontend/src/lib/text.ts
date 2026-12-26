const BLANK = /^\p{White_Space}$/u
const BLANK_START = /^\p{White_Space}+/u

export function trimmed(text: string): string {
  let end = text.length
  while (end > 0 && BLANK.test(text.charAt(end - 1))) {
    end -= 1
  }
  return text.slice(0, end).replace(BLANK_START, '')
}

export function hasNoNul(text: string): boolean {
  return !text.includes('\0')
}
