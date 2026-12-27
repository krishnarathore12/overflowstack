export function Facts({ facts }: { facts: { title: string; detail: string }[] }) {
  return (
    <ul className="mt-10 grid gap-8 md:grid-cols-3 md:gap-10">
      {facts.map(({ title, detail }) => (
        <li key={title}>
          <h3 className="font-semibold tracking-[-0.01em]">{title}</h3>
          <p className="mt-2 max-w-sm text-sm text-muted-foreground">{detail}</p>
        </li>
      ))}
    </ul>
  )
}
