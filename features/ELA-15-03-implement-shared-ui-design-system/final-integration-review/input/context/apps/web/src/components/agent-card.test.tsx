import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'
import { AgentCard } from '@/components/agent-card'
import type { Agent } from '@/fixtures/agents'

const agent: Agent = {
  id: 'agent-under-test',
  name: 'Robin Vale',
  role: 'Release Manager',
  personality: 'Calm and precise',
  permissions: [],
  avatar: 'bot',
  status: 'working',
  memory: [],
}

function renderCard() {
  render(
    <MemoryRouter>
      <AgentCard agent={agent} />
    </MemoryRouter>,
  )
}

afterEach(cleanup)

describe('AgentCard', () => {
  it('test_agent_card_shows_name_role_and_status', () => {
    renderCard()
    expect(screen.getByText('Robin Vale')).toBeTruthy()
    expect(screen.getByText('Release Manager')).toBeTruthy()
    expect(screen.getByText('Working')).toBeTruthy()
  })

  it('test_agent_card_links_to_the_agent_workspace', () => {
    renderCard()
    expect(screen.getByRole('link', { name: /robin vale/i }).getAttribute('href')).toBe(
      '/agents/agent-under-test',
    )
  })
})
