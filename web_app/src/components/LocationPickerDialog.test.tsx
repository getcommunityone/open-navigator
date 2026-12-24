import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import LocationPickerDialog from './LocationPickerDialog'

vi.mock('../contexts/AuthContext', () => ({
  useAuth: () => ({ isAuthenticated: false, user: null, isLoading: false }),
}))
vi.mock('../lib/favoritePlaces', () => ({
  useFavoritePlaces: () => ({ places: [] }),
}))
vi.mock('./AddressLookup', () => ({
  default: () => <div data-testid="mock-address-lookup" />,
}))
vi.mock('./SaveFavoritePlaceButton', () => ({
  default: () => <div data-testid="mock-save-place" />,
}))

const draw = (current: string | null, currentPlace: { stateCode: string; city: string | null } | null) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <LocationPickerDialog
          open
          onClose={() => {}}
          current={current}
          onPicked={() => {}}
          currentPlace={currentPlace}
        />
      </MemoryRouter>
    </QueryClientProvider>,
  )

describe('LocationPickerDialog state broadening (#5189)', () => {
  it('offers a one-click "Show all of <State>" control when scoped to a city', () => {
    const html = draw('Tuscaloosa, AL', { stateCode: 'AL', city: 'Tuscaloosa' })
    expect(html).toContain('data-testid="broaden-to-state"')
    expect(html).toContain('Show all of Alabama')
  })

  it('omits the state broaden button when already at state or national scope', () => {
    expect(draw('AL', { stateCode: 'AL', city: null })).not.toContain('data-testid="broaden-to-state"')
    expect(draw(null, null)).not.toContain('data-testid="broaden-to-state"')
  })
})
