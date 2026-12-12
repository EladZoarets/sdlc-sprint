import { useCallback, useEffect, useEffectEvent, useId, useState, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import {
  ApiRequestError,
  approveStage,
  createArtifactVersion,
  errorMessage,
  listApprovals,
  listArtifacts,
  listRuns,
  rejectStage,
  startStageRun,
  type ApiApproval,
  type ApiArtifact,
  type ApiRun,
} from '@/lib/api'
import type { StageStatus } from '@/fixtures/venture'

const POLL_MS = 2000
// The API has no authentication yet, so there is no real identity to send.
const USER = 'web-user'
// The API refuses to start a run from these stage statuses.
const START_BLOCKED: StageStatus[] = ['awaiting_approval', 'approved', 'cancelled']
const STALE_CODES = ['prd.version_stale', 'artifact.version_conflict']
const PRIORITIES = ['P0', 'P1', 'P2'] as const

type PrdBody = {
  summary: string
  problem: string
  target_users: string[]
  features: {
    id: string
    title: string
    description: string
    priority: (typeof PRIORITIES)[number]
    rationale: string
  }[]
  user_flows: { id: string; title: string; actor: string; steps: string[]; feature_ids: string[] }[]
  acceptance_criteria: {
    id: string
    feature_id: string
    given: string
    when: string
    then: string
  }[]
  non_goals: string[]
  scope: { mvp_feature_ids: string[]; later_feature_ids: string[] }
  open_questions: string[]
}

type PrdDocument = PrdBody & { schema_version: 1 }

function parseDocument(content: string | null): PrdDocument | null {
  try {
    const document = JSON.parse(content ?? '') as PrdDocument | null
    return document?.schema_version === 1 ? document : null
  } catch {
    return null
  }
}

// The server owns these fields, so they are not offered for editing.
const SERVER_FIELDS = ['schema_version', 'run_id', 'generated_at', 'model', 'source']

function editableText(document: PrdDocument) {
  const body = Object.entries(document).filter(([name]) => !SERVER_FIELDS.includes(name))
  return JSON.stringify(Object.fromEntries(body), null, 2)
}

function parseEdit(text: string): Record<string, unknown> | null {
  try {
    const value: unknown = JSON.parse(text)
    return typeof value === 'object' && value !== null && !Array.isArray(value)
      ? (value as Record<string, unknown>)
      : null
  } catch {
    return null
  }
}

function DocumentSection({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-2 rounded-xl border p-3 text-sm">
      <h3 className="font-semibold">{title}</h3>
      {children}
    </div>
  )
}

function Entries({ entries }: { entries: string[] }) {
  return (
    <ul className="list-disc pl-5">
      {entries.map((entry, index) => (
        <li key={index}>{entry}</li>
      ))}
    </ul>
  )
}

function DocumentView({ document }: { document: PrdDocument }) {
  return (
    <>
      <DocumentSection title="Overview">
        <p>{document.summary}</p>
        <p>{document.problem}</p>
        <p>Target users</p>
        <Entries entries={document.target_users} />
      </DocumentSection>
      <DocumentSection title="Features">
        {PRIORITIES.map((priority) => {
          const features = document.features.filter((feature) => feature.priority === priority)
          return (
            features.length > 0 && (
              <div key={priority} className="space-y-1">
                <h4 className="font-medium">{priority}</h4>
                {features.map((feature) => (
                  <div key={feature.id}>
                    <p>{`${feature.id} ${feature.title}: ${feature.description}`}</p>
                    <p className="text-muted-foreground">{feature.rationale}</p>
                  </div>
                ))}
              </div>
            )
          )
        })}
      </DocumentSection>
      <DocumentSection title="User flows">
        {document.user_flows.map((flow) => (
          <div key={flow.id}>
            <p>{`${flow.id} ${flow.title} (${flow.actor}; ${flow.feature_ids.join(', ')})`}</p>
            <Entries entries={flow.steps} />
          </div>
        ))}
      </DocumentSection>
      <DocumentSection title="Acceptance criteria">
        <Entries
          entries={document.acceptance_criteria.map(
            (item) =>
              `${item.id} (${item.feature_id}): Given ${item.given}, when ${item.when}, then ${item.then}`,
          )}
        />
      </DocumentSection>
      <DocumentSection title="Non-goals">
        <Entries entries={document.non_goals} />
      </DocumentSection>
      <DocumentSection title="Scope">
        <p>{`MVP: ${document.scope.mvp_feature_ids.join(', ')}`}</p>
        <p>{`Later: ${document.scope.later_feature_ids.join(', ')}`}</p>
      </DocumentSection>
      <DocumentSection title="Open questions">
        <Entries entries={document.open_questions} />
      </DocumentSection>
    </>
  )
}

function History({ versions, approvals }: { versions: ApiArtifact[]; approvals: ApiApproval[] }) {
  const numberOf = (id: string | null) => versions.find((item) => item.id === id)?.version
  return (
    <>
      {versions.length > 0 && (
        <DocumentSection title="Versions">
          <ul>
            {versions.toReversed().map((item) => (
              <li key={item.id}>
                {`Version ${item.version} by ${item.created_by ?? 'Product Agent'}`}
                {item.parent_id && `, edited from version ${numberOf(item.parent_id)}`}
              </li>
            ))}
          </ul>
        </DocumentSection>
      )}
      {approvals.length > 0 && (
        <DocumentSection title="Decisions">
          <ul>
            {approvals.map((item) => {
              const version = numberOf(item.artifact_id)
              return (
                <li key={item.id}>
                  {item.decision === 'approved' ? 'Approved' : 'Rejected'}
                  {version !== undefined && ` version ${version}`}
                  {` by ${item.decided_by} on ${item.created_at.slice(0, 16).replace('T', ' ')}`}
                  {item.comment && `: ${item.comment}`}
                </li>
              )
            })}
          </ul>
        </DocumentSection>
      )}
    </>
  )
}

type PrdPanelProps = {
  ventureId: string
  stageStatus?: StageStatus
  researchStatus?: StageStatus
  onStageChange: () => void
}

export function PrdPanel({ ventureId, stageStatus, researchStatus, onStageChange }: PrdPanelProps) {
  const headingId = useId()
  const editorId = useId()
  const commentId = useId()
  const [runs, setRuns] = useState<ApiRun[] | null>(null)
  const [artifacts, setArtifacts] = useState<ApiArtifact[]>([])
  const [approvals, setApprovals] = useState<ApiApproval[]>([])
  const [research, setResearch] = useState<ApiArtifact[]>([])
  const [draft, setDraft] = useState<{ baseId: string; text: string } | null>(null)
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const latest = runs?.[0]
  const active = latest?.status === 'queued' || latest?.status === 'running'
  const versions = artifacts.filter((candidate) => candidate.kind === 'prd')
  const shown = versions.at(-1)
  const document = shown && parseDocument(shown.content)
  const source = research.find((candidate) => candidate.id === shown?.source_artifact_id)
  const awaiting = stageStatus === 'awaiting_approval'
  const alert = error ?? loadError

  const load = useCallback(
    (signal?: AbortSignal) =>
      listRuns(ventureId, 'prd', signal)
        // Artifacts are read after the runs, so a succeeded run always comes with its document.
        .then(async (nextRuns) => {
          const [nextArtifacts, nextApprovals, nextResearch] = await Promise.all([
            listArtifacts(ventureId, 'prd', signal),
            listApprovals(ventureId, 'prd', signal),
            listArtifacts(ventureId, 'research', signal),
          ])
          if (signal?.aborted) return false
          setRuns(nextRuns)
          setArtifacts(nextArtifacts)
          setApprovals(nextApprovals)
          setResearch(nextResearch)
          setLoadError(null)
          return true
        })
        .catch((caught: unknown) => {
          if (!signal?.aborted) setLoadError(errorMessage(caught))
          return false
        }),
    [ventureId],
  )

  useEffect(() => {
    const controller = new AbortController()
    void load(controller.signal)
    return () => controller.abort()
  }, [load])

  useEffect(() => {
    if (!active) return
    const controller = new AbortController()
    const timer = setInterval(() => void load(controller.signal), POLL_MS)
    return () => {
      clearInterval(timer)
      controller.abort()
    }
  }, [active, load])

  const finishedRun = latest && !active ? latest.id : null
  const reportFinishedRun = useEffectEvent(onStageChange)

  useEffect(() => {
    if (finishedRun) reportFinishedRun()
  }, [finishedRun])

  // A refused command also means the versions and stage shown may be stale.
  async function send(command: () => Promise<unknown>, onSuccess?: () => void) {
    setBusy(true)
    setError(null)
    let failure: unknown
    try {
      await command()
      onSuccess?.()
    } catch (caught) {
      failure = caught
    }
    const reloaded = await load()
    if (failure !== undefined) {
      const stale = failure instanceof ApiRequestError && STALE_CODES.includes(failure.code)
      setError(
        stale && reloaded
          ? `${errorMessage(failure)} The latest version is now shown.`
          : errorMessage(failure),
      )
    }
    onStageChange()
    setBusy(false)
  }

  const start = () => send(() => startStageRun(ventureId, 'prd'))

  const decide = (request: typeof approveStage, artifactId: string) =>
    send(
      () =>
        request(ventureId, 'prd', {
          decided_by: USER,
          artifact_id: artifactId,
          comment: comment.trim() || undefined,
        }),
      () => setComment(''),
    )

  function save({ baseId, text }: { baseId: string; text: string }) {
    const content = parseEdit(text)
    if (!content) {
      setError('The PRD content is not valid JSON.')
      return
    }
    void send(
      () => createArtifactVersion(ventureId, 'prd', baseId, { edited_by: USER, content }),
      () => setDraft(null),
    )
  }

  return (
    <section aria-labelledby={headingId} className="space-y-3">
      <h2 id={headingId} className="text-lg font-semibold">
        Product requirements
      </h2>
      <Button
        type="button"
        onClick={start}
        disabled={
          busy ||
          active ||
          (runs === null && loadError === null) ||
          researchStatus !== 'approved' ||
          (stageStatus !== undefined && START_BLOCKED.includes(stageStatus))
        }
      >
        Generate PRD
      </Button>
      {researchStatus !== 'approved' && (
        <p className="text-sm">Approve the research before generating a PRD.</p>
      )}
      <p role="status" className="text-sm">
        {latest
          ? `Status: ${latest.status} · Attempt: ${latest.attempt}`
          : runs && 'No PRD run yet.'}
      </p>
      {latest?.error_code && <p className="text-sm">Error code: {latest.error_code}</p>}
      {alert && (
        <p role="alert" className="text-sm text-destructive">
          {alert}
        </p>
      )}
      {shown && (
        <div className="flex flex-wrap gap-3 text-sm">
          <p>{`Version ${shown.version}`}</p>
          {shown.source_artifact_id && (
            <a href="#market-research" className="underline">
              {source ? `Source research: version ${source.version}` : 'Source research'}
            </a>
          )}
        </div>
      )}
      {shown && !document && <p className="text-sm">The stored PRD could not be read.</p>}
      {draft ? (
        <div className="space-y-2">
          <Label htmlFor={editorId}>PRD content (JSON)</Label>
          <Textarea
            id={editorId}
            value={draft.text}
            onChange={(event) => setDraft({ ...draft, text: event.target.value })}
          />
          <div className="flex gap-2">
            <Button type="button" disabled={busy} onClick={() => save(draft)}>
              Save new version
            </Button>
            <Button type="button" variant="outline" disabled={busy} onClick={() => setDraft(null)}>
              Cancel
            </Button>
          </div>
        </div>
      ) : (
        document && (
          <>
            {awaiting && (
              <Button
                type="button"
                variant="outline"
                disabled={busy}
                onClick={() => setDraft({ baseId: shown.id, text: editableText(document) })}
              >
                Edit
              </Button>
            )}
            <DocumentView document={document} />
            {awaiting && latest?.status === 'succeeded' && (
              <div className="space-y-2">
                <Label htmlFor={commentId}>Comment</Label>
                <Textarea
                  id={commentId}
                  value={comment}
                  onChange={(event) => setComment(event.target.value)}
                />
                <div className="flex gap-2">
                  <Button type="button" disabled={busy} onClick={() => decide(approveStage, shown.id)}>
                    Approve PRD
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    disabled={busy}
                    onClick={() => decide(rejectStage, shown.id)}
                  >
                    Reject PRD
                  </Button>
                </div>
              </div>
            )}
          </>
        )
      )}
      <History versions={versions} approvals={approvals} />
      {stageStatus === 'approved' && <p className="text-sm">PRD approved.</p>}
      {stageStatus === 'rejected' && <p className="text-sm">PRD rejected.</p>}
    </section>
  )
}
