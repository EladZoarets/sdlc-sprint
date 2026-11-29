import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it } from 'vitest'
import { TaskList } from '@/components/task-list'
import type { Task } from '@/fixtures/tasks'

const rows: Task[] = [
  { id: 'a', agentId: 'x', title: 'Draft the release notes', status: 'queued' },
  { id: 'b', agentId: 'x', title: 'Review the open pull request', status: 'done' },
]

function renderList(tasks: Task[]) {
  render(
    <MemoryRouter>
      <TaskList tasks={tasks} emptyMessage="Nothing to do yet." />
    </MemoryRouter>,
  )
}

afterEach(cleanup)

describe('TaskList', () => {
  it('test_task_list_renders_one_row_per_task_with_status', () => {
    renderList(rows)
    expect(screen.getAllByRole('listitem').map((row) => row.textContent)).toEqual([
      'Draft the release notesQueued',
      'Review the open pull requestDone',
    ])
    expect(screen.queryByText('Nothing to do yet.')).toBeNull()
  })

  it('test_task_list_shows_empty_message_for_no_tasks', () => {
    renderList([])
    expect(screen.getByText('Nothing to do yet.')).toBeTruthy()
    expect(screen.queryAllByRole('listitem')).toHaveLength(0)
  })
})
