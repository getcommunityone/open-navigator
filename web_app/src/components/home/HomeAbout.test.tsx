import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { expect, it } from 'vitest'
import { DATA_EXPLORER_ENTRY } from '../../utils/dataExplorerPaths'
import HomeAbout from './HomeAbout'

function Path() {
  return <output data-testid="path">{useLocation().pathname}</output>
}

it('opens the Data Maps Explorer from Start Exploring', () => {
  render(
    <MemoryRouter>
      <HomeAbout neutralLine={null} />
      <Path />
    </MemoryRouter>,
  )
  fireEvent.click(screen.getByRole('button', { name: /Start Exploring/ }))
  expect(screen.getByTestId('path').textContent).toBe(DATA_EXPLORER_ENTRY)
})
