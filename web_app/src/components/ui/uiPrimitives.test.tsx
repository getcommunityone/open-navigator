import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import {
  Popover,
  PopoverTrigger,
  PopoverContent,
  Dialog,
  DialogTrigger,
  DialogContent,
  DialogTitle,
  DialogDescription,
  Tabs,
  TabsList,
  TabsTrigger,
  TabsContent,
  Accordion,
  AccordionItem,
  AccordionTrigger,
  AccordionContent,
} from './index'

describe('Muse Wonder Radix UI primitives', () => {
  it('renders Dialog trigger with dialog ARIA attributes', () => {
    const html = renderToStaticMarkup(
      <Dialog>
        <DialogTrigger>Open modal</DialogTrigger>
        <DialogContent>
          <DialogTitle>Get Our Town Weekly</DialogTitle>
          <DialogDescription>Weekly Monday council summary.</DialogDescription>
        </DialogContent>
      </Dialog>,
    )
    expect(html).toContain('aria-haspopup="dialog"')
    expect(html).toContain('aria-expanded="false"')
    expect(html).toContain('Open modal')
  })

  it('renders Popover trigger with accessible popup attributes', () => {
    const html = renderToStaticMarkup(
      <Popover>
        <PopoverTrigger>Browse topics</PopoverTrigger>
        <PopoverContent>Top topics menu</PopoverContent>
      </Popover>,
    )
    expect(html).toContain('aria-haspopup="dialog"')
    expect(html).toContain('aria-expanded="false"')
    expect(html).toContain('Browse topics')
  })

  it('renders Tabs with tablist, role="tab", aria-selected, and active panel', () => {
    const html = renderToStaticMarkup(
      <Tabs defaultValue="front">
        <TabsList>
          <TabsTrigger value="front">Front Page</TabsTrigger>
          <TabsTrigger value="meetings">Meetings</TabsTrigger>
        </TabsList>
        <TabsContent value="front">Front panel</TabsContent>
        <TabsContent value="meetings">Meetings panel</TabsContent>
      </Tabs>,
    )
    expect(html).toContain('role="tablist"')
    expect(html).toContain('role="tab"')
    expect(html).toContain('aria-selected="true"')
    expect(html).toContain('aria-selected="false"')
    expect(html).toContain('Front panel')
    expect(html).toContain('border-primary-600')
  })

  it('renders Accordion with aria-expanded="false" and closed state by default', () => {
    const html = renderToStaticMarkup(
      <Accordion type="single" collapsible>
        <AccordionItem value="item-1">
          <AccordionTrigger>ZBA-113-26</AccordionTrigger>
          <AccordionContent>Approved 5–0.</AccordionContent>
        </AccordionItem>
      </Accordion>,
    )
    expect(html).toContain('aria-expanded="false"')
    expect(html).toContain('ZBA-113-26')
    expect(html).toContain('data-state="closed"')
  })
})
