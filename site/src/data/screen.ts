type Colours = Record<'background' | 'foreground' | 'primary' | 'primary-foreground' | 'muted' | 'muted-foreground' | 'border' | 'input' | 'ring', string>

function shades(hue: number, chroma: number, primary: [string, string]): Record<'light' | 'dark', Colours> {
  const tone = (lightness: number, share = 1) => `oklch(${lightness} ${chroma * share} ${hue})`
  return {
    light: {
      background: tone(0.99, 0.3),
      foreground: tone(0.22, 2),
      primary: primary[0],
      'primary-foreground': tone(0.99, 0.3),
      muted: tone(0.95),
      'muted-foreground': tone(0.47, 2),
      border: tone(0.89),
      input: tone(0.86),
      ring: primary[0],
    },
    dark: {
      background: tone(0.19),
      foreground: tone(0.96, 0.5),
      primary: primary[1],
      'primary-foreground': tone(0.18, 2),
      muted: tone(0.27),
      'muted-foreground': tone(0.75),
      border: tone(0.32),
      input: tone(0.4),
      ring: primary[1],
    },
  }
}

export const looks: Record<string, Record<'light' | 'dark', Colours>> = {
  Cobalt: shades(262, 0.012, ['oklch(0.47 0.19 262)', 'oklch(0.74 0.13 262)']),
  Forest: shades(160, 0.01, ['oklch(0.42 0.09 160)', 'oklch(0.79 0.12 160)']),
  Brick: shades(40, 0.01, ['oklch(0.5 0.15 35)', 'oklch(0.76 0.13 45)']),
}

export const fonts: Record<string, string> = {
  Geist: "'Geist Variable', sans-serif",
  'Mona Sans': "'Mona Sans Variable', sans-serif",
  'Host Grotesk': "'Host Grotesk Variable', sans-serif",
}

export const corners: Record<string, string> = {
  Soft: '0.625rem',
  Square: '0.125rem',
  Round: '1rem',
}

export const states = [
  { hash: '', name: 'With data' },
  { hash: '#empty', name: 'Empty' },
  { hash: '#error', name: 'Failed to load' },
]

export const refunds = [
  { customer: 'Meera Joshi', reason: 'Arrived 9 days late', amount: '$42.80' },
  { customer: 'Bartholomew Featherstonehaugh-Montgomery', reason: 'Wrong size sent', amount: '$18.99' },
  { customer: 'Tom Whitfield', reason: 'Charged twice', amount: '$126.40' },
]

export const screenFacts = [
  { title: 'Choose the look by using it.', detail: 'make looks puts this bar in your running app. It refuses text that is hard to read and fonts that lack your characters.' },
  { title: 'See it full, empty and failed.', detail: 'One file holds the made-up data, with a very long name in it. make verify fails until that file is gone.' },
  { title: 'Keep what you approved.', detail: 'Six pictures are saved in git beside a page on what the screen is for. The finished screen is compared with them.' },
]
