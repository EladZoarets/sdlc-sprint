import { useState, type FormEvent } from 'react'
import { useOutletContext } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { permissionOptions, roleOptions, type Agent } from '@/fixtures/agents'

type FieldErrors = { personality?: string; permissions?: string }

function AgentSettingsForm({ agent }: { agent: Agent }) {
  const [role, setRole] = useState(agent.role)
  const [personality, setPersonality] = useState(agent.personality)
  const [permissions, setPermissions] = useState<string[]>(agent.permissions)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [saved, setSaved] = useState(false)

  function togglePermission(permission: string, checked: boolean) {
    setPermissions((current) =>
      checked ? [...current, permission] : current.filter((item) => item !== permission),
    )
    setSaved(false)
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const next: FieldErrors = {}
    if (!personality.trim()) next.personality = 'Personality is required.'
    if (permissions.length === 0) next.permissions = 'Select at least one permission.'
    setErrors(next)
    setSaved(Object.keys(next).length === 0)
  }

  function handleReset() {
    setRole(agent.role)
    setPersonality(agent.personality)
    setPermissions(agent.permissions)
    setErrors({})
    setSaved(false)
  }

  return (
    <form aria-label="Agent settings" onSubmit={handleSubmit} noValidate className="max-w-xl space-y-6">
      <div className="space-y-2">
        <Label htmlFor="settings-role">Role</Label>
        <select
          id="settings-role"
          name="role"
          value={role}
          onChange={(event) => {
            setRole(event.target.value)
            setSaved(false)
          }}
          className="h-8 w-full rounded-lg border border-input bg-background px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          {roleOptions.map((option) => (
            <option key={option}>{option}</option>
          ))}
        </select>
      </div>

      <div className="space-y-2">
        <Label htmlFor="settings-personality">Personality</Label>
        <Textarea
          id="settings-personality"
          name="personality"
          value={personality}
          onChange={(event) => {
            setPersonality(event.target.value)
            setSaved(false)
          }}
          aria-invalid={errors.personality ? true : undefined}
          aria-describedby={errors.personality ? 'settings-personality-error' : undefined}
        />
        {errors.personality && (
          <p id="settings-personality-error" className="text-sm text-destructive">
            {errors.personality}
          </p>
        )}
      </div>

      <fieldset className="space-y-2">
        <legend className="mb-2 text-sm font-medium">Permissions</legend>
        {permissionOptions.map((permission) => (
          <Label key={permission} className="font-normal">
            <input
              type="checkbox"
              name="permissions"
              value={permission}
              checked={permissions.includes(permission)}
              onChange={(event) => togglePermission(permission, event.target.checked)}
              className="size-4 accent-primary"
            />
            {permission}
          </Label>
        ))}
        {errors.permissions && <p className="text-sm text-destructive">{errors.permissions}</p>}
      </fieldset>

      <div className="space-y-2">
        <div className="flex gap-2">
          <Button type="submit">Save changes</Button>
          <Button type="button" variant="outline" onClick={handleReset}>
            Reset
          </Button>
        </div>
        {saved && (
          <p role="status" className="text-sm text-muted-foreground">
            Settings saved for this session.
          </p>
        )}
      </div>
    </form>
  )
}

export function AgentSettingsPage() {
  const { agent } = useOutletContext<{ agent: Agent }>()

  return (
    <section aria-label="Settings">
      <AgentSettingsForm key={agent.id} agent={agent} />
    </section>
  )
}
