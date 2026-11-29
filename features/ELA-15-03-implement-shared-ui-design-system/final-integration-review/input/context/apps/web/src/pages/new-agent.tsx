import { AgentAvatar } from '@/components/agent-avatar'
import { PageHeader } from '@/components/page-header'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { avatarOptions, permissionOptions, roleOptions } from '@/fixtures/agents'

export function NewAgentPage() {
  return (
    <section className="space-y-6">
      <PageHeader title="Create agent" description="Describe the agent you want on your team." />
      <form
        aria-label="Create agent"
        className="max-w-xl space-y-6"
        onSubmit={(event) => event.preventDefault()}
      >
        <div className="space-y-2">
          <Label htmlFor="agent-role">Role</Label>
          <select
            id="agent-role"
            name="role"
            className="h-8 w-full rounded-lg border border-input bg-background px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {roleOptions.map((role) => (
              <option key={role}>{role}</option>
            ))}
          </select>
        </div>

        <div className="space-y-2">
          <Label htmlFor="agent-personality">Personality</Label>
          <Textarea id="agent-personality" name="personality" />
        </div>

        <fieldset className="space-y-2">
          <legend className="mb-2 text-sm font-medium">Permissions</legend>
          {permissionOptions.map((permission) => (
            <Label key={permission} className="font-normal">
              <input
                type="checkbox"
                name="permissions"
                value={permission}
                className="size-4 accent-primary"
              />
              {permission}
            </Label>
          ))}
        </fieldset>

        <fieldset>
          <legend className="mb-2 text-sm font-medium">Avatar</legend>
          <div className="flex flex-wrap gap-4">
            {avatarOptions.map(({ value, label }, index) => (
              <Label key={value} className="font-normal">
                <input
                  type="radio"
                  name="avatar"
                  value={value}
                  defaultChecked={index === 0}
                  className="size-4 accent-primary"
                />
                <AgentAvatar avatar={value} />
                {label}
              </Label>
            ))}
          </div>
        </fieldset>

        <div className="space-y-2">
          <Button type="submit" disabled>
            Create agent
          </Button>
          <p className="text-sm text-muted-foreground">Saving agents is not available yet.</p>
        </div>
      </form>
    </section>
  )
}
