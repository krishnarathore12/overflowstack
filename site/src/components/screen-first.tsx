import { useState } from 'react'

import { Facts } from '@/components/facts'
import { Button } from '@/components/ui/button'
import { corners, fonts, looks, refunds, screenFacts, states } from '@/data/screen'

function Choice({ label, options, value, onPick }: {
  label: string
  options: string[]
  value: string
  onPick: (value: string) => void
}) {
  return (
    <select aria-label={label} value={value} onChange={(event) => onPick(event.target.value)}>
      {options.map((option) => <option key={option}>{option}</option>)}
    </select>
  )
}

function Refunds({ state }: { state: string }) {
  if (state === '#empty') {
    return (
      <div className="refunds-message">
        <p className="font-medium">No refunds to decide</p>
        <p className="text-muted-foreground">New requests appear here.</p>
      </div>
    )
  }
  if (state === '#error') {
    return (
      <div className="refunds-message">
        <p className="font-medium">Could not load the refunds</p>
        <Button size="lg" variant="outline">Try again</Button>
      </div>
    )
  }
  return (
    <ul>
      {refunds.map(({ customer, reason, amount }) => (
        <li key={customer}>
          <div className="min-w-0 flex-1">
            <p className="font-medium wrap-anywhere">{customer}</p>
            <p className="text-muted-foreground">{reason}</p>
          </div>
          <span className="tabular-nums">{amount}</span>
          <span className="flex gap-2">
            <Button size="lg">Refund</Button>
            <Button size="lg" variant="outline">Refuse</Button>
          </span>
        </li>
      ))}
    </ul>
  )
}

export function ScreenFirst() {
  const [state, setState] = useState('')
  const [look, setLook] = useState('Cobalt')
  const [font, setFont] = useState('Geist')
  const [corner, setCorner] = useState('Soft')
  const [mode, setMode] = useState('Light')
  const colours = looks[look][mode === 'Dark' ? 'dark' : 'light']
  const style = {
    ...Object.fromEntries(Object.entries(colours).map(([name, value]) => [`--${name}`, value])),
    '--radius': corners[corner],
    fontFamily: fonts[font],
    colorScheme: mode.toLowerCase(),
  }

  return (
    <section id="screen" className="shell block-section">
      <h2>See the screen first.</h2>
      <p className="description">
        Your agent builds the real page with made-up data. The database and API wait until you approve it.
      </p>
      <div className="demo mt-10">
        <div className="demo-address" role="group" aria-label="State of the page">
          {states.map(({ hash, name }) => (
            <button key={name} type="button" aria-pressed={state === hash} aria-label={name} onClick={() => setState(hash)}>
              /refunds{hash}
            </button>
          ))}
        </div>
        <div className="demo-page" style={style}>
          <h3>Refunds</h3>
          <Refunds state={state} />
          <div className="demo-bar" role="group" aria-label="Choose a look">
            <Choice label="Colour" options={Object.keys(looks)} value={look} onPick={setLook} />
            <Choice label="Font" options={Object.keys(fonts)} value={font} onPick={setFont} />
            <Choice label="Corners" options={Object.keys(corners)} value={corner} onPick={setCorner} />
            <Choice label="Light or dark" options={['Light', 'Dark']} value={mode} onPick={setMode} />
          </div>
        </div>
      </div>
      <Facts facts={screenFacts} />
    </section>
  )
}
