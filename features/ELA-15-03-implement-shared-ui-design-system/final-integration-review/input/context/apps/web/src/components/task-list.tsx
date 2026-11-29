import { Link } from 'react-router-dom'
import { StatusBadge } from '@/components/status-badge'
import { getAgent } from '@/fixtures/agents'
import type { Task } from '@/fixtures/tasks'

export function TaskList({
  tasks,
  emptyMessage,
  showAgent = false,
}: {
  tasks: Task[]
  emptyMessage: string
  showAgent?: boolean
}) {
  if (tasks.length === 0) return <p className="text-muted-foreground">{emptyMessage}</p>

  return (
    <ul className="divide-y rounded-xl border">
      {tasks.map((task) => {
        const agent = showAgent ? getAgent(task.agentId) : undefined
        return (
          <li key={task.id} className="flex items-center justify-between gap-3 p-3">
            <div className="min-w-0">
              <div className="text-sm font-medium">{task.title}</div>
              {agent && (
                <Link to={`/agents/${agent.id}`} className="text-sm text-primary underline">
                  {agent.name}
                </Link>
              )}
            </div>
            <StatusBadge status={task.status} />
          </li>
        )
      })}
    </ul>
  )
}
