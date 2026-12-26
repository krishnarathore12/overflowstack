import { createFileRoute } from '@tanstack/react-router'

import { DesignGuide } from '@/components/design-guide'

export const Route = createFileRoute('/design')({
  component: DesignGuide,
})
