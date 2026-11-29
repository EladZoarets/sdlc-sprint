import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { PageHeader } from '@/components/page-header'

afterEach(cleanup)

describe('PageHeader', () => {
  it('test_page_header_renders_title_as_level_one_heading_with_description_and_actions', () => {
    render(
      <PageHeader
        title="Team HQ"
        description="Your agents at a glance."
        actions={<button type="button">New agent</button>}
      />,
    )
    expect(screen.getByRole('heading', { level: 1, name: 'Team HQ' })).toBeTruthy()
    expect(screen.getByText('Your agents at a glance.')).toBeTruthy()
    expect(screen.getByRole('button', { name: 'New agent' })).toBeTruthy()
  })

  it('test_page_header_renders_title_only_when_optional_slots_are_omitted', () => {
    const { container } = render(<PageHeader title="Tasks" />)
    expect(screen.getByRole('heading', { level: 1, name: 'Tasks' })).toBeTruthy()
    expect(container.textContent).toBe('Tasks')
    expect(container.querySelector('p, button, a')).toBeNull()
  })
})
