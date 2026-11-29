import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { AgentAvatar } from '@/components/agent-avatar'
import { avatarOptions } from '@/fixtures/agents'

afterEach(cleanup)

describe('AgentAvatar', () => {
  it('test_agent_avatar_renders_for_every_avatar_option', () => {
    expect(avatarOptions.length).toBeGreaterThan(0)
    for (const { value } of avatarOptions) {
      for (const element of [
        <AgentAvatar key="option" avatar={value} />,
        <AgentAvatar key="agent" agent={{ name: 'Maya Chen', avatar: value }} size="lg" />,
      ]) {
        const { container, unmount } = render(element)
        if (value === 'initials') expect(container.textContent).toMatch(/^[A-Z]{1,2}$/)
        else expect(container.querySelector('svg')).toBeTruthy()
        unmount()
      }
    }
  })
})
