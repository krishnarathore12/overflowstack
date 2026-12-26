type PageHeaderProps = {
  title: React.ReactNode
  description?: React.ReactNode
  actions?: React.ReactNode
}

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <div
      data-slot="page-header"
      className="flex w-full flex-wrap items-start justify-between gap-4"
    >
      <div className="flex min-w-0 flex-col gap-2 wrap-anywhere">
        <h1>{title}</h1>
        {description !== undefined && (
          <p className="text-muted-foreground">{description}</p>
        )}
      </div>
      {actions !== undefined && (
        <div className="flex flex-wrap gap-2">{actions}</div>
      )}
    </div>
  )
}
