import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { Slot } from "radix-ui"

import { Check, LoaderCircle } from "@/components/icons"

const buttonVariants = cva(
  "group/button inline-flex shrink-0 items-center justify-center rounded-lg border border-transparent bg-clip-padding text-sm font-medium whitespace-nowrap transition-[color,background-color,border-color,box-shadow,opacity,translate,scale] select-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring active:not-aria-[haspopup]:translate-y-(--press-move) active:not-aria-[haspopup]:scale-(--press-size) disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-3 aria-invalid:ring-destructive/20 dark:aria-invalid:border-destructive/50 dark:aria-invalid:ring-destructive/40 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default:
          "bg-primary bg-clip-border text-primary-foreground shadow-main hover:bg-[color-mix(in_oklch,var(--primary),var(--card)_18%)]",
        outline:
          "border-input bg-card shadow-xs hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground dark:bg-popover dark:hover:bg-accent dark:aria-expanded:bg-accent",
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-[color-mix(in_oklch,var(--secondary),var(--foreground)_5%)] aria-expanded:bg-secondary aria-expanded:text-secondary-foreground",
        ghost:
          "hover:bg-muted hover:text-foreground aria-expanded:bg-muted aria-expanded:text-foreground dark:hover:bg-muted/50",
        destructive:
          "bg-destructive/10 text-destructive hover:bg-destructive/20 dark:bg-destructive/20 dark:hover:bg-destructive/30",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default:
          "h-8 gap-1.5 px-2.5 text-base has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2 md:text-sm",
        xs: "h-6 gap-1 rounded-[min(var(--radius-md),10px)] px-2 text-xs in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3",
        sm: "h-7 gap-1 rounded-[min(var(--radius-md),12px)] px-2.5 text-[0.8rem] in-data-[slot=button-group]:rounded-lg has-data-[icon=inline-end]:pr-1.5 has-data-[icon=inline-start]:pl-1.5 [&_svg:not([class*='size-'])]:size-3.5",
        lg: "h-9 gap-1.5 px-2.5 text-base has-data-[icon=inline-end]:pr-2 has-data-[icon=inline-start]:pl-2 md:text-sm",
        icon: "size-8",
        "icon-xs":
          "size-6 rounded-[min(var(--radius-md),10px)] in-data-[slot=button-group]:rounded-lg [&_svg:not([class*='size-'])]:size-3",
        "icon-sm":
          "size-7 rounded-[min(var(--radius-md),12px)] in-data-[slot=button-group]:rounded-lg",
        "icon-lg": "size-9",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

function isIcon(child: React.ReactNode): boolean {
  return (
    React.isValidElement<{ "data-icon"?: string }>(child) &&
    child.props["data-icon"] === "inline-start"
  )
}

const LATE = "delay-300 duration-(--motion-quick) fill-mode-both"

function marked(children: React.ReactNode, busy: boolean) {
  const gone = busy ? cn("animate-out fade-out", LATE) : "opacity-0"
  const mark = (
    <span
      className={cn(
        "absolute inset-0 flex items-center justify-center",
        busy && "animate-in fade-in",
        busy && LATE
      )}
    >
      {busy ? <LoaderCircle className="animate-spin" /> : <Check />}
    </span>
  )
  if (React.Children.toArray(children).some(isIcon)) {
    return React.Children.map(children, (child) =>
      isIcon(child) ? (
        <span data-icon="inline-start" className="relative inline-flex">
          <span className={cn("inline-flex", gone)}>{child}</span>
          {mark}
        </span>
      ) : (
        child
      )
    )
  }
  return (
    <>
      <span className={cn("inline-flex items-center gap-[inherit]", gone)}>
        {children}
      </span>
      {mark}
    </>
  )
}

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  busy,
  done,
  busyLabel = "Saving",
  doneLabel = "Saved",
  children,
  onClick,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
    busy?: boolean
    done?: boolean
    busyLabel?: string
    doneLabel?: string
  }) {
  const Comp = asChild ? Slot.Root : "button"
  const showing = busy === true || done === true
  const button = (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      aria-disabled={busy === true || undefined}
      className={cn(
        buttonVariants({ variant, size, className }),
        showing && "relative"
      )}
      onClick={busy === true ? (event) => event.preventDefault() : onClick}
      {...props}
    >
      {showing && !asChild ? marked(children, busy === true) : children}
    </Comp>
  )
  if (busy === undefined && done === undefined) {
    return button
  }
  return (
    <>
      {button}
      <span role="status" className="sr-only">
        {busy === true ? busyLabel : done === true ? doneLabel : ""}
      </span>
    </>
  )
}

export { Button, buttonVariants }
