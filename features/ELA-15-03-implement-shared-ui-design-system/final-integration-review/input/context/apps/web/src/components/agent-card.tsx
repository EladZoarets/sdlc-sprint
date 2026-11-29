import { Link } from 'react-router-dom'
import { AgentAvatar } from '@/components/agent-avatar'
import { StatusBadge } from '@/components/status-badge'
import { Card, CardContent } from '@/components/ui/card'
import type { Agent } from '@/fixtures/agents'

export function AgentCard({ agent }: { agent: Agent }) {
  return (
    <Link
      to={`/agents/${agent.id}`}
      className="block rounded-xl outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <Card className="h-full transition-colors hover:bg-accent">
        <CardContent className="flex items-center gap-3">
          <AgentAvatar agent={agent} />
          <div className="min-w-0 flex-1">
            <div className="font-medium">{agent.name}</div>
            <div className="text-muted-foreground">{agent.role}</div>
          </div>
          <StatusBadge status={agent.status} />
        </CardContent>
      </Card>
    </Link>
  )
}
