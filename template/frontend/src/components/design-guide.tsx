import { useId, useState } from 'react'

import {
  CircleAlert,
  CircleCheck,
  Clock,
  Copy,
  Download,
  Inbox,
  Paperclip,
  Pencil,
  Plus,
  Search,
  Settings,
  Trash2,
  X,
} from '@/components/icons'
import { AppHeader, AppHeaderLink } from '@/components/patterns/app-header'
import { Hint } from '@/components/patterns/hint'
import { OpenLink } from '@/components/patterns/open-link'
import { PageHeader } from '@/components/patterns/page-header'
import {
  RemovedRow,
  Row,
  RowList,
  RowListLoading,
} from '@/components/patterns/row-list'
import { ScrollBox } from '@/components/patterns/scroll-box'
import { Stat } from '@/components/patterns/stat'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from '@/components/ui/empty'
import {
  Field,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
  InputGroupText,
  InputGroupTextarea,
} from '@/components/ui/input-group'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { Skeleton } from '@/components/ui/skeleton'
import { Textarea } from '@/components/ui/textarea'
import { cn } from '@/lib/utils'

const colours = [
  { name: 'Background', swatch: 'h-12 bg-background' },
  { name: 'Foreground', swatch: 'h-12 bg-foreground' },
  { name: 'Card', swatch: 'h-12 bg-card' },
  { name: 'Popover', swatch: 'h-12 bg-popover' },
  { name: 'Primary', swatch: 'h-12 bg-primary' },
  { name: 'Primary foreground', swatch: 'h-12 bg-primary-foreground' },
  { name: 'Secondary', swatch: 'h-12 bg-secondary' },
  { name: 'Muted', swatch: 'h-12 bg-muted' },
  { name: 'Muted foreground', swatch: 'h-12 bg-muted-foreground' },
  { name: 'Accent', swatch: 'h-12 bg-accent' },
  { name: 'Destructive', swatch: 'h-12 bg-destructive' },
  { name: 'Success', swatch: 'h-12 bg-success' },
  { name: 'Warning', swatch: 'h-12 bg-warning' },
  { name: 'Border', swatch: 'h-12 bg-border' },
  { name: 'Input', swatch: 'h-12 bg-input' },
  { name: 'Ring', swatch: 'h-12 bg-ring' },
]

const statuses = [
  {
    name: 'Paid',
    icon: <CircleCheck className="size-4" />,
    text: 'text-success',
    tint: 'flex items-center gap-1.5 rounded-md bg-success/10 px-2 py-1 text-success dark:bg-success/20',
  },
  {
    name: 'Due soon',
    icon: <Clock className="size-4" />,
    text: 'text-warning',
    tint: 'flex items-center gap-1.5 rounded-md bg-warning/10 px-2 py-1 text-warning dark:bg-warning/20',
  },
  {
    name: 'Overdue',
    icon: <CircleAlert className="size-4" />,
    text: 'text-destructive',
    tint: 'flex items-center gap-1.5 rounded-md bg-destructive/10 px-2 py-1 text-destructive dark:bg-destructive/20',
  },
]

const radii = [
  { name: 'Small', shape: 'size-12 rounded-sm border bg-muted' },
  { name: 'Medium', shape: 'size-12 rounded-md border bg-muted' },
  { name: 'Large', shape: 'size-12 rounded-lg border bg-muted' },
  { name: 'Extra large', shape: 'size-12 rounded-xl border bg-muted' },
]

const levels = [
  {
    name: 'Field, sunk in',
    shape: 'h-20 rounded-lg border border-input bg-field inset-shadow-xs',
  },
  { name: 'Page', shape: 'h-20 rounded-lg border bg-background' },
  {
    name: 'Panel, raised',
    shape: 'h-20 rounded-lg bg-card shadow-sm ring-1 ring-foreground/10',
  },
  {
    name: 'Menu, floating',
    shape: 'h-20 rounded-lg bg-popover shadow-lg ring-1 ring-foreground/10',
  },
]

const spaces = [
  { step: '1', bar: 'h-3 w-1 bg-primary' },
  { step: '2', bar: 'h-3 w-2 bg-primary' },
  { step: '3', bar: 'h-3 w-3 bg-primary' },
  { step: '4', bar: 'h-3 w-4 bg-primary' },
  { step: '6', bar: 'h-3 w-6 bg-primary' },
  { step: '8', bar: 'h-3 w-8 bg-primary' },
  { step: '10', bar: 'h-3 w-10 bg-primary' },
]

const textStyles = [
  { use: 'Page, section and part titles', parts: ['h1', 'h2', 'h3'] },
  { use: 'Sentences and rows', parts: ['p', 'Row'] },
  { use: 'Names of fields', parts: ['FieldLabel'] },
  { use: 'Small grey text', parts: ['Hint'] },
  { use: 'A total, with its name', parts: ['Stat'] },
]

const tried = ['Pay the rent', 'Book a table for Friday']

const buttonVariants = [
  { variant: 'default', name: 'Default' },
  { variant: 'secondary', name: 'Secondary' },
  { variant: 'outline', name: 'Outline' },
  { variant: 'ghost', name: 'Ghost' },
  { variant: 'destructive', name: 'Destructive' },
  { variant: 'link', name: 'Link' },
] as const

function Section({
  title,
  children,
}: {
  title: string
  children: React.ReactNode
}) {
  const id = useId()
  return (
    <section aria-labelledby={id} className="flex flex-col gap-4">
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  )
}

function Example({
  label,
  children,
}: {
  label: string
  children: React.ReactNode
}) {
  return (
    <div className="flex flex-col gap-2">
      <Hint>{label}</Hint>
      <div className="flex flex-wrap items-center gap-3">{children}</div>
    </div>
  )
}

function InCard({ children }: { children: React.ReactNode }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>In a card</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">{children}</CardContent>
    </Card>
  )
}

function PageWide({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-4">
      <Hint>As wide as the page, so it is never in a card.</Hint>
      {children}
    </div>
  )
}

function Colours() {
  return (
    <Section title="Colours">
      <ul className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {colours.map((colour) => (
          <li key={colour.name} className="flex flex-col gap-2">
            <div className="overflow-hidden rounded-lg border">
              <div className={colour.swatch} />
            </div>
            <Hint>{colour.name}</Hint>
          </li>
        ))}
      </ul>
      <Example label="Status text">
        {statuses.map(({ name, text }) => (
          <span key={name} className={text}>
            {name}
          </span>
        ))}
      </Example>
      <Example label="Status text on its own tint">
        {statuses.map(({ name, icon, tint }) => (
          <span key={name} className={tint}>
            {icon}
            {name}
          </span>
        ))}
      </Example>
    </Section>
  )
}

function Type() {
  return (
    <Section title="Type">
      <Hint>
        The page title uses the level one heading and each section title uses
        level two.
      </Hint>
      <h3>Level three heading</h3>
      <p>
        Body text is the default size. It is used for sentences, list rows and
        messages.
      </p>
      <Hint>A hint is small and muted, for a page count or a request ID.</Hint>
      <p>
        Code such as <code>make verify</code> uses the monospace font.
      </p>
      <Example label="Which to use">
        <dl className="grid max-w-prose grid-cols-[auto_1fr] gap-x-6 gap-y-2">
          {textStyles.map(({ use, parts }) => (
            <div key={use} className="contents">
              <dt>{use}</dt>
              <dd className="flex flex-wrap gap-2">
                {parts.map((part) => (
                  <code key={part}>{part}</code>
                ))}
              </dd>
            </div>
          ))}
        </dl>
      </Example>
    </Section>
  )
}

function SpacingAndRadius() {
  return (
    <Section title="Spacing and radius">
      <Example label="Spacing steps, 4 px each">
        {spaces.map((space) => (
          <div key={space.step} className="flex flex-col items-center gap-1">
            <div className={space.bar} />
            <Hint>{space.step}</Hint>
          </div>
        ))}
      </Example>
      <Example label="Corner radius">
        {radii.map((radius) => (
          <div key={radius.name} className="flex flex-col items-center gap-1">
            <div className={radius.shape} />
            <Hint>{radius.name}</Hint>
          </div>
        ))}
      </Example>
    </Section>
  )
}

function Depth() {
  return (
    <Section title="Depth">
      <ul className="grid grid-cols-2 gap-6 sm:grid-cols-4">
        {levels.map((level) => (
          <li key={level.name} className="flex flex-col gap-3">
            <div className={level.shape} />
            <Hint>{level.name}</Hint>
          </li>
        ))}
      </ul>
    </Section>
  )
}

const speeds = [
  {
    name: 'Menu, 150 ms: menus, tooltips and fades. They stay when less motion is asked for.',
    label: 'Fade a menu in and out',
    text: 'A menu fades in and out, and never moves.',
    shape:
      'rounded-lg bg-popover px-3 py-2 shadow-lg ring-1 ring-foreground/10 transition-[opacity,visibility] duration-(--motion-menu) ease-(--ease-enter) data-[state=closed]:invisible data-[state=closed]:opacity-0',
  },
  {
    name: 'Panel: dialogs, side panels and a row that opens. 250 ms when calm, 400 ms when lively, and none when still or when less motion is asked for.',
    label: 'Open and close a panel',
    text: 'A panel opens as far as it must, and then it is still.',
    shape:
      'grid basis-full transition-[grid-template-rows,visibility] duration-(--motion-panel) ease-(--ease-move) data-[state=closed]:invisible data-[state=closed]:grid-rows-[0fr] data-[state=open]:grid-rows-[1fr]',
  },
]

function Speed({ speed }: { speed: (typeof speeds)[number] }) {
  const [shown, setShown] = useState(false)
  return (
    <Example label={speed.name}>
      <Button
        variant="outline"
        aria-expanded={shown}
        onClick={() => {
          setShown(!shown)
        }}
      >
        {speed.label}
      </Button>
      <div data-state={shown ? 'open' : 'closed'} className={speed.shape}>
        <div className="overflow-hidden">
          <p>{speed.text}</p>
        </div>
      </div>
    </Example>
  )
}

function Mover() {
  const [moved, setMoved] = useState(false)
  return (
    <Example label="What changes place, at the speed of a panel">
      <Button
        variant="outline"
        aria-pressed={moved}
        onClick={() => {
          setMoved(!moved)
        }}
      >
        Move it
      </Button>
      <div className="w-40">
        <div
          className={cn(
            'h-10 w-20 rounded-lg bg-card shadow-sm ring-1 ring-foreground/10 transition-[translate] duration-(--motion-panel) ease-(--ease-move)',
            moved && 'translate-x-20',
          )}
        />
      </div>
    </Example>
  )
}

function Motion() {
  return (
    <Section title="Motion">
      <Hint>
        Motion shows what changed. It is short, never decoration, and never for
        what the keyboard starts.
      </Hint>
      <Example label="Quick, 100 ms: hover and press, and anything that leaves. Hold it: it sinks, shrinks a little, or stays.">
        <Button variant="outline">Press and hold</Button>
      </Example>
      {speeds.map((speed) => (
        <Speed key={speed.name} speed={speed} />
      ))}
      <Mover />
    </Section>
  )
}

function Controls() {
  return (
    <Section title="Controls side by side">
      <Hint>
        A button, an input and a select of the default size share their height,
        corners and text size. A browser test measures them.
      </Hint>
      <div className="flex max-w-prose gap-2">
        <Input aria-label="Side by side input" placeholder="Search" />
        <Button>Save</Button>
        <Button variant="outline">Cancel</Button>
      </div>
    </Section>
  )
}

function Buttons() {
  return (
    <Section title="Button">
      <Example label="Variants">
        {buttonVariants.map(({ variant, name }) => (
          <Button key={variant} variant={variant}>
            {name}
          </Button>
        ))}
      </Example>
      <Example label="Disabled">
        {buttonVariants.map(({ variant, name }) => (
          <Button key={variant} variant={variant} disabled>
            {name}
          </Button>
        ))}
      </Example>
      <Example label="Invalid">
        <Button variant="outline" aria-invalid>
          <Paperclip data-icon="inline-start" />
          Pick a file
        </Button>
      </Example>
      <Example label="Sizes">
        <Button size="xs">Extra small</Button>
        <Button size="sm">Small</Button>
        <Button>Default</Button>
        <Button size="lg">Large</Button>
      </Example>
      <Example label="With an icon">
        <Button>
          <Plus data-icon="inline-start" />
          Add
        </Button>
        <Button variant="secondary">
          <Copy data-icon="inline-start" />
          Copy
        </Button>
        <Button variant="outline">
          <Download data-icon="inline-start" />
          Export
        </Button>
        <Button variant="ghost">
          <Settings data-icon="inline-start" />
          Settings
        </Button>
        <Button variant="destructive">
          <Trash2 data-icon="inline-start" />
          Delete
        </Button>
      </Example>
      <Example label="Busy, while it saves: it keeps its width and the focus">
        <Button busy>
          <Plus data-icon="inline-start" />
          Add note
        </Button>
        <Button variant="outline" busy>
          Save
        </Button>
      </Example>
      <Example label="Done, until something changes">
        <Button variant="outline" done>
          <Download data-icon="inline-start" />
          Export
        </Button>
        <Button variant="secondary" done>
          Save
        </Button>
      </Example>
      <Example label="Icon only, with a name for screen readers">
        <Button variant="outline" size="icon-xs" aria-label="Edit, extra small">
          <Pencil />
        </Button>
        <Button variant="outline" size="icon-sm" aria-label="Edit, small">
          <Pencil />
        </Button>
        <Button variant="outline" size="icon" aria-label="Edit">
          <Pencil />
        </Button>
        <Button variant="outline" size="icon-lg" aria-label="Edit, large">
          <Pencil />
        </Button>
      </Example>
    </Section>
  )
}

function Inputs() {
  return (
    <Section title="Input">
      <div className="grid max-w-prose gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-input">Default</Label>
          <Input id="guide-input" placeholder="Placeholder" />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-input-filled">Filled</Label>
          <Input id="guide-input-filled" defaultValue="Buy milk" />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-input-disabled">Disabled</Label>
          <Input id="guide-input-disabled" defaultValue="Buy milk" disabled />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-input-invalid">Invalid</Label>
          <Input id="guide-input-invalid" defaultValue="   " aria-invalid />
        </div>
      </div>
    </Section>
  )
}

function InputGroups() {
  return (
    <Section title="Input group">
      <div className="grid max-w-prose gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-group-search">Search</Label>
          <InputGroup>
            <InputGroupInput id="guide-group-search" placeholder="Name" />
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
          </InputGroup>
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-group-clear">With a button</Label>
          <InputGroup>
            <InputGroupInput id="guide-group-clear" defaultValue="Milk" />
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
            <InputGroupAddon align="inline-end">
              <InputGroupButton size="icon-xs" aria-label="Clear">
                <X />
              </InputGroupButton>
            </InputGroupAddon>
          </InputGroup>
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-group-disabled">Disabled</Label>
          <InputGroup>
            <InputGroupInput
              id="guide-group-disabled"
              defaultValue="Milk"
              disabled
            />
            <InputGroupAddon>
              <Search />
            </InputGroupAddon>
          </InputGroup>
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-group-invalid">Invalid, with text</Label>
          <InputGroup>
            <InputGroupInput
              id="guide-group-invalid"
              defaultValue="-5"
              aria-invalid
            />
            <InputGroupAddon align="inline-end">
              <InputGroupText>USD</InputGroupText>
            </InputGroupAddon>
          </InputGroup>
        </div>
      </div>
      <div className="flex max-w-prose flex-col gap-2">
        <Label htmlFor="guide-group-message">Message</Label>
        <InputGroup>
          <InputGroupTextarea id="guide-group-message" />
          <InputGroupAddon align="block-end">
            <InputGroupButton>
              <Paperclip />
              Attach
            </InputGroupButton>
          </InputGroupAddon>
        </InputGroup>
      </div>
    </Section>
  )
}

function Textareas() {
  return (
    <Section title="Textarea">
      <div className="grid max-w-prose gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-textarea">Default</Label>
          <Textarea id="guide-textarea" placeholder="Placeholder" />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-textarea-disabled">Disabled</Label>
          <Textarea id="guide-textarea-disabled" disabled />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="guide-textarea-invalid">Invalid</Label>
          <Textarea id="guide-textarea-invalid" aria-invalid />
        </div>
      </div>
    </Section>
  )
}

function Labels() {
  return (
    <Section title="Label">
      <div className="flex max-w-prose flex-col gap-2">
        <Label htmlFor="guide-label">A label names a control</Label>
        <Input id="guide-label" />
      </div>
    </Section>
  )
}

function Fields() {
  return (
    <Section title="Field">
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="guide-field">Title</FieldLabel>
          <Input id="guide-field" />
          <FieldDescription>Up to 200 characters.</FieldDescription>
        </Field>
        <Field data-invalid>
          <FieldLabel htmlFor="guide-field-invalid">Title</FieldLabel>
          <Input
            id="guide-field-invalid"
            aria-invalid
            aria-describedby="guide-field-error"
          />
          <FieldError id="guide-field-error">Title is required</FieldError>
        </Field>
        <Field data-disabled>
          <FieldLabel htmlFor="guide-field-disabled">Title</FieldLabel>
          <Input id="guide-field-disabled" disabled />
          <FieldDescription>Saving is turned off.</FieldDescription>
        </Field>
        <FieldSet>
          <FieldLegend>Address</FieldLegend>
          <FieldDescription>Where the order goes.</FieldDescription>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="guide-street">Street</FieldLabel>
              <Input id="guide-street" />
            </Field>
            <Field>
              <FieldLabel htmlFor="guide-city">City</FieldLabel>
              <Input id="guide-city" />
            </Field>
          </FieldGroup>
        </FieldSet>
      </FieldGroup>
    </Section>
  )
}

function Cards() {
  return (
    <Section title="Card">
      <Card>
        <CardHeader>
          <CardTitle>Monthly plan</CardTitle>
          <CardDescription>Billed on the first of each month.</CardDescription>
          <CardAction>
            <Button variant="outline" size="sm">
              <Pencil data-icon="inline-start" />
              Change
            </Button>
          </CardAction>
        </CardHeader>
        <CardContent>
          <p>Three people can use this plan.</p>
        </CardContent>
        <CardFooter>
          <Button>Upgrade</Button>
        </CardFooter>
      </Card>
      <Card size="sm">
        <CardHeader>
          <CardTitle>Small card</CardTitle>
          <CardDescription>Less space inside.</CardDescription>
        </CardHeader>
      </Card>
    </Section>
  )
}

function Separators() {
  return (
    <Section title="Separator">
      <Example label="Horizontal">
        <Separator />
      </Example>
      <Example label="Vertical">
        <div className="flex h-5 items-center gap-3">
          <p>Profile</p>
          <Separator orientation="vertical" />
          <p>Settings</p>
        </div>
      </Example>
    </Section>
  )
}

function Skeletons() {
  return (
    <Section title="Skeleton">
      <Example label="Loading">
        <div className="flex w-full flex-col gap-3">
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-4 w-3/5" />
        </div>
      </Example>
    </Section>
  )
}

function Empties() {
  return (
    <Section title="Empty">
      <Empty>
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <Inbox />
          </EmptyMedia>
          <EmptyTitle>Nothing here yet</EmptyTitle>
          <EmptyDescription>
            Add the first item to get started.
          </EmptyDescription>
        </EmptyHeader>
        <EmptyContent>
          <Button variant="outline">
            <Plus data-icon="inline-start" />
            Add an item
          </Button>
        </EmptyContent>
      </Empty>
    </Section>
  )
}

function AppHeaders() {
  return (
    <Section title="App header">
      <PageWide>
        <AppHeader name="App name">
          <AppHeaderLink to="/design">Current page</AppHeaderLink>
          <AppHeaderLink to="/">Other page</AppHeaderLink>
        </AppHeader>
      </PageWide>
    </Section>
  )
}

function TryRows() {
  const [rows, setRows] = useState(() =>
    tried.map((title, index) => ({ id: index, title, removed: false })),
  )
  const [added, setAdded] = useState<number>()
  const mark = (id: number, removed: boolean) => {
    setRows((now) =>
      now.map((row) => (row.id === id ? { ...row, removed } : row)),
    )
  }
  return (
    <Example label="Try it: a new row opens with a tint that fades, and a removed one keeps its place with Undo">
      <div className="flex w-full flex-col gap-3">
        <div>
          <Button
            variant="outline"
            onClick={() => {
              const id = rows.length
              setRows((now) => [
                { id, title: `Row ${id + 1}`, removed: false },
                ...now,
              ])
              setAdded(id)
            }}
          >
            <Plus data-icon="inline-start" />
            Add a row
          </Button>
        </div>
        <RowList>
          {rows.map(({ id, title, removed }) => (
            <Row
              key={id}
              fresh={id === added}
              actions={
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    mark(id, true)
                  }}
                >
                  Remove
                </Button>
              }
              removed={
                removed && (
                  <RemovedRow
                    name={title}
                    onUndo={() => {
                      mark(id, false)
                    }}
                  />
                )
              }
            >
              {title}
            </Row>
          ))}
        </RowList>
      </div>
    </Example>
  )
}

function RowLists() {
  return (
    <Section title="Row list">
      <RowList>
        <Row>Buy milk</Row>
        <Row>Call the plumber about the kitchen sink</Row>
        <Row>{'a'.repeat(120)}</Row>
      </RowList>
      <TryRows />
      <Example label="Removed, with a long name, and when Undo failed">
        <div className="w-full">
          <RowList>
            <Row
              removed={
                <RemovedRow name={'a'.repeat(120)} onUndo={() => undefined} />
              }
            >
              {'a'.repeat(120)}
            </Row>
            <Row
              removed={
                <RemovedRow
                  name="Buy milk"
                  problem="Could not bring it back."
                  onUndo={() => undefined}
                />
              }
            >
              Buy milk
            </Row>
          </RowList>
        </div>
      </Example>
      <Example label="Numbers line up">
        <div className="w-full">
          <RowList>
            <Row>1,111.10</Row>
            <Row>8,808.00</Row>
          </RowList>
        </div>
      </Example>
      <Example label="Loading, the same shape as the list. It shows after a second">
        <div className="w-full">
          <RowListLoading rows={3} label="Loading rows…" />
        </div>
      </Example>
      <InCard>
        <RowList>
          <Row>Buy milk</Row>
          <Row>{'a'.repeat(120)}</Row>
          <Row
            removed={<RemovedRow name="Buy milk" onUndo={() => undefined} />}
          >
            Buy milk
          </Row>
        </RowList>
      </InCard>
    </Section>
  )
}

function OpenLinks() {
  return (
    <Section title="Open link">
      <Hint>
        The title of a row or a card that opens something. The whole row or card
        can be clicked, and its other buttons still work by themselves.
      </Hint>
      <RowList>
        <Row
          actions={
            <Button variant="ghost" size="sm" onClick={() => undefined}>
              Remove
            </Button>
          }
        >
          <OpenLink to="/design" hash="opened-row">
            Invoice 1041
          </OpenLink>
        </Row>
        <Row>
          <OpenLink to="/design" hash="opened-long-row">
            {'a'.repeat(120)}
          </OpenLink>
        </Row>
      </RowList>
      <Card>
        <CardHeader>
          <CardTitle>
            <OpenLink to="/design" hash="opened-card">
              Monthly plan
            </OpenLink>
          </CardTitle>
          <CardDescription>Billed on the first of each month.</CardDescription>
          <CardAction>
            <Button variant="outline" size="sm" onClick={() => undefined}>
              <Pencil data-icon="inline-start" />
              Change
            </Button>
          </CardAction>
        </CardHeader>
      </Card>
      <InCard>
        <RowList>
          <Row>
            <OpenLink to="/design" hash="opened-row-in-a-card">
              Invoice 1042
            </OpenLink>
          </Row>
        </RowList>
      </InCard>
    </Section>
  )
}

function Stats() {
  return (
    <Section title="Stat">
      <div className="flex flex-wrap gap-x-10 gap-y-4">
        <Stat label="Paid this month">$12,400</Stat>
        <Stat label="Overdue">$1,111</Stat>
        <Stat label="Open invoices">18</Stat>
      </div>
      <InCard>
        <div className="flex flex-wrap gap-x-10 gap-y-4">
          <Stat label="Paid this month">$12,400</Stat>
          <Stat label="Overdue">$1,111</Stat>
        </div>
      </InCard>
    </Section>
  )
}

function PageHeaders() {
  return (
    <Section title="Page header">
      <PageWide>
        <Example label="Title only">
          <PageHeader title="Invoices" />
        </Example>
        <Example label="With a description and actions">
          <PageHeader
            title="Invoices"
            description="Sent in the last 30 days."
            actions={
              <>
                <Button variant="outline">
                  <Download data-icon="inline-start" />
                  Export
                </Button>
                <Button>
                  <Plus data-icon="inline-start" />
                  New invoice
                </Button>
              </>
            }
          />
        </Example>
        <Example label="Long title">
          <PageHeader
            title={'a'.repeat(80)}
            description="The title wraps and the actions move below it."
            actions={
              <Button>
                <Plus data-icon="inline-start" />
                New invoice
              </Button>
            }
          />
        </Example>
      </PageWide>
    </Section>
  )
}

const changes = Array.from(
  { length: 12 },
  (_, index) => `Version ${12 - index}: the notes list is faster`,
)

function ScrollBoxes() {
  return (
    <Section title="Scroll box">
      <Hint>
        The edges fade where there is more to scroll. Keyboard users can reach
        it with Tab and scroll it with the arrow keys.
      </Hint>
      <ScrollBox label="Changes" className="max-h-40">
        {changes.map((change) => (
          <p key={change} className="py-1">
            {change}
          </p>
        ))}
      </ScrollBox>
      <InCard>
        <ScrollBox label="Notes in a card" className="max-h-48">
          <RowList>
            {changes.map((change) => (
              <Row key={change}>{change}</Row>
            ))}
          </RowList>
        </ScrollBox>
      </InCard>
    </Section>
  )
}

function Hints() {
  return (
    <Section title="Hint">
      <Hint>Page 2 of 3</Hint>
      <Hint className="wrap-anywhere">
        Request ID: <code>4b8f0c2e9d6a4f7e8c1b2a3d4e5f6a7b</code>
      </Hint>
      <InCard>
        <Hint>Page 2 of 3</Hint>
      </InCard>
    </Section>
  )
}

export function DesignGuide() {
  return (
    <div className="flex flex-col gap-12">
      <PageHeader
        title="Design system"
        description="Every screen is made from these colours, components and patterns. Change the look here, not in a screen."
      />
      <Colours />
      <Type />
      <SpacingAndRadius />
      <Depth />
      <Motion />
      <Controls />
      <Buttons />
      <Inputs />
      <InputGroups />
      <Textareas />
      <Labels />
      <Fields />
      <Cards />
      <Separators />
      <Skeletons />
      <Empties />
      <AppHeaders />
      <PageHeaders />
      <RowLists />
      <OpenLinks />
      <Stats />
      <ScrollBoxes />
      <Hints />
    </div>
  )
}
