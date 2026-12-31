// The types in the search box's panel (#5817): reached by keyboard, shown in the box once chosen, and taken off again.
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

vi.mock('../hooks/useTopicStories', () => ({ useTopicStories: () => ({ live: [] }) }))
vi.mock('../hooks/useSearchSuggestions', () => ({ townsKey: (t: string) => [t], useSearchSuggestions: () => ({ panel: [], loading: false }) }))

import HeaderSearch from './HeaderSearch'

function Where() {
  const l = useLocation()
  return <output data-testid="where">{l.pathname + l.search}</output>
}
const show = () => {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <HeaderSearch place={{ stateCode: 'AL', city: 'Testville' }} />
        <button type="button">after</button>
        <Where />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  const box = screen.getByRole('combobox')
  fireEvent.focus(box)
  return box
}
afterEach(cleanup)

describe('choosing a type', () => {
  it('shows it in the box as one button, searches it, and the button takes it off', () => {
    const box = show()
    fireEvent.click(screen.getByRole('button', { name: 'Meetings' }))
    const chosen = screen.getByTestId('search-kind')
    expect(chosen.textContent).toBe('Meetings×')
    expect(document.activeElement).toBe(box)
    fireEvent.click(chosen)
    expect(screen.queryByTestId('search-kind')).toBeNull()
  })

  it('goes to the same address the list did', () => {
    const box = show()
    fireEvent.click(screen.getByRole('button', { name: 'Meetings' }))
    fireEvent.submit(box.closest('form')!)
    return vi.waitFor(() => expect(screen.getByTestId('where').textContent).toBe('/search?state=AL&city=Testville&types=meetings'))
  })

  it('stays open while the keyboard moves into the panel, and closes when it leaves the box', () => {
    const box = show()
    const chip = screen.getByRole('button', { name: 'Officials' })
    fireEvent.blur(box, { relatedTarget: chip })
    expect(screen.queryByRole('listbox')).not.toBeNull()
    fireEvent.blur(chip, { relatedTarget: screen.getByRole('button', { name: 'after' }) })
    expect(screen.queryByRole('listbox')).toBeNull()
  })

  it('closes on Escape from inside the panel, and gives the cursor back to the box', () => {
    const box = show()
    fireEvent.keyDown(screen.getByRole('button', { name: 'Officials' }), { key: 'Escape' })
    expect(screen.queryByRole('listbox')).toBeNull()
    expect(document.activeElement).toBe(box)
  })
})
