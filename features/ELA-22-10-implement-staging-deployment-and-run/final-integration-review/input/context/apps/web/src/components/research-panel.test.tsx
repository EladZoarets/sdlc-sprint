import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ResearchPanel } from '@/components/research-panel'
import type { StageStatus } from '@/fixtures/venture'
import type { ApiArtifact, ApiRun } from '@/lib/api'

const RUNS_URL = '/api/ventures/v-1/stages/research/runs'
const ARTIFACTS_URL = '/api/ventures/v-1/stages/research/artifacts'

const run = (status: ApiRun['status'], overrides: Partial<ApiRun> = {}): ApiRun => ({
  id: 'run-1',
  stage_id: 'stage-research',
  status,
  attempt: 1,
  error_code: null,
  error_message: null,
  started_at: null,
  finished_at: null,
  created_at: '2026-12-12T10:00:00Z',
  updated_at: '2026-12-12T10:00:00Z',
  ...overrides,
})

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })

type Api = {
  runs?: ApiRun[]
  artifacts?: ApiArtifact[]
  post?: (url: string) => Response
  stage?: StageStatus
}

function stubApi(api: Api = {}) {
  const state = { runs: [], artifacts: [], stage: 'pending' as StageStatus, post: () => json(202, run('queued', { attempt: 0 })), ...api }
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = String(input)
    if (init.method === 'POST') return state.post(url)
    if (url === RUNS_URL) return json(200, state.runs)
    if (url === ARTIFACTS_URL) return json(200, state.artifacts)
    throw new Error(`Unexpected request: ${url}`)
  })
  vi.stubGlobal('fetch', fetchMock)
  const urls = (method: 'GET' | 'POST') =>
    fetchMock.mock.calls.filter(([, init]) => (init?.method ?? 'GET') === method).map(([url]) => String(url))
  const stageChanges: StageStatus[] = []
  return { state, fetchMock, urls, stageChanges }
}

const advance = (ms = 0) => act(() => vi.advanceTimersByTimeAsync(ms))
const click = async (name: string) => {
  fireEvent.click(screen.getByRole('button', { name }))
  await advance()
}

// Stands in for the page: the stage status is re-read whenever the panel reports a change.
function Panel({ api }: { api: ReturnType<typeof stubApi> }) {
  const [stage, setStage] = useState(api.state.stage)
  const [sync] = useState(() => () => {
    api.stageChanges.push(api.state.stage)
    setStage(api.state.stage)
  })
  return <ResearchPanel ventureId="v-1" stageStatus={stage} onStageChange={sync} />
}

async function renderPanel(api: ReturnType<typeof stubApi>) {
  const view = render(<Panel api={api} />)
  await advance()
  return view
}

const runStatus = () => screen.getByRole('status').textContent

const item = (overrides: object) => ({
  source_urls: [],
  uncertainty: null,
  verified: false,
  ...overrides,
})

const report = {
  schema_version: 1,
  competitors: [
    item({
      name: 'Acme',
      summary: 'Sells grooming vans',
      source_urls: ['https://acme.example/about', 'javascript:alert(1)'],
      verified: true,
    }),
  ],
  customer_hypotheses: [
    item({ statement: 'Owners want home visits', uncertainty: 'No survey data' }),
  ],
  risks: [
    item({
      statement: 'Licensing',
      severity: 'high',
      source_urls: ['ftp://acme.example/rules'],
      verified: true,
    }),
  ],
  recommendation: item({
    decision: 'go',
    rationale: 'Demand looks real',
    source_urls: ['http://news.example/pets'],
    verified: true,
  }),
  missing_data: ['Pricing data is missing'],
}

const artifact = (content: unknown): ApiArtifact => ({
  id: 'artifact-1',
  run_id: 'run-1',
  kind: 'market_research',
  title: 'Market research: Pet Spa',
  uri: null,
  content: JSON.stringify(content),
  version: 1,
  parent_id: null,
  created_by: null,
  source_artifact_id: null,
  created_at: '2026-12-12T10:01:00Z',
})

const section = (name: string) =>
  within(screen.getByRole('heading', { name }).parentElement as HTMLElement)

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] })
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

describe('ResearchPanel', () => {
  it('test_research_panel_starts_run_and_follows_status', async () => {
    const api = stubApi()
    await renderPanel(api)
    expect(runStatus()).toBe('No research run yet.')

    await click('Start research')
    expect(api.urls('POST')).toEqual([RUNS_URL])
    expect(runStatus()).toBe('Status: queued · Attempt: 0')

    api.state.runs = [run('running')]
    await advance(2000)
    expect(runStatus()).toBe('Status: running · Attempt: 1')

    api.state.runs = [run('succeeded')]
    await advance(2000)
    expect(runStatus()).toBe('Status: succeeded · Attempt: 1')
  })

  it('test_research_panel_shows_failed_run_error_code', async () => {
    const api = stubApi({ runs: [run('failed', { error_code: 'research.not_configured' })] })
    await renderPanel(api)
    expect(runStatus()).toBe('Status: failed · Attempt: 1')
    expect(screen.getByText('Error code: research.not_configured')).toBeTruthy()
    expect(screen.queryByRole('heading', { name: 'Recommendation' })).toBeNull()
  })

  it('test_research_panel_stops_polling_on_terminal_status_or_unmount', async () => {
    const api = stubApi({ runs: [run('running')] })
    await renderPanel(api)
    api.state.runs = [run('succeeded')]
    await advance(2000)
    const afterTerminal = api.fetchMock.mock.calls.length
    await advance(10_000)
    expect(api.fetchMock.mock.calls).toHaveLength(afterTerminal)
    cleanup()

    const second = stubApi({ runs: [run('running')] })
    const { unmount } = await renderPanel(second)
    await advance(2000)
    expect(second.urls('GET').filter((url) => url === RUNS_URL)).toHaveLength(2)
    unmount()
    const afterUnmount = second.fetchMock.mock.calls.length
    await advance(10_000)
    expect(second.fetchMock.mock.calls).toHaveLength(afterUnmount)
  })

  it('test_research_panel_renders_verified_links_and_unverified_labels', async () => {
    const api = stubApi({ runs: [run('succeeded')], artifacts: [artifact(report)] })
    await renderPanel(api)

    expect(
      screen
        .getAllByRole('link')
        .map((link) => [link.getAttribute('href'), link.getAttribute('target'), link.getAttribute('rel')]),
    ).toEqual([
      ['https://acme.example/about', '_blank', 'noopener noreferrer'],
      ['http://news.example/pets', '_blank', 'noopener noreferrer'],
    ])
    expect(section('Competitors').queryByText('Unverified')).toBeNull()
    expect(section('Customer hypotheses').getByText('Unverified')).toBeTruthy()
    expect(section('Customer hypotheses').getByText('Uncertainty: No survey data')).toBeTruthy()
    expect(section('Risks').getByText('Unverified')).toBeTruthy()
    expect(section('Risks').getByText('Licensing (severity: high)')).toBeTruthy()
    expect(section('Recommendation').getByText('Go: Demand looks real')).toBeTruthy()
    expect(section('Missing data').getByText('Pricing data is missing')).toBeTruthy()
  })

  it('test_research_panel_approves_rejects_and_shows_conflict', async () => {
    const api = stubApi({
      runs: [run('succeeded')],
      artifacts: [artifact(report)],
      stage: 'awaiting_approval',
      post: (url) => {
        if (url.endsWith('/approve')) {
          return json(409, {
            error: { code: 'research.report_missing', message: 'Research can only be approved with a report.' },
          })
        }
        api.state.stage = 'rejected'
        return json(200, {})
      },
    })
    await renderPanel(api)

    await click('Approve research')
    expect(screen.getByRole('alert').textContent).toBe('Research can only be approved with a report.')

    await click('Reject research')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(screen.getByText('Research rejected.')).toBeTruthy()

    expect(api.urls('POST')).toEqual([
      '/api/ventures/v-1/stages/research/approve',
      '/api/ventures/v-1/stages/research/reject',
    ])
    for (const [, init] of api.fetchMock.mock.calls.filter(([, call]) => call?.method === 'POST')) {
      expect(JSON.parse(init?.body as string)).toEqual({ decided_by: 'web-user' })
    }
  })

  const button = (name: string) => screen.queryByRole('button', { name }) as HTMLButtonElement | null

  it.each([
    ['awaiting_approval', true, true, null],
    ['approved', false, true, 'Research approved.'],
    ['rejected', false, false, 'Research rejected.'],
    ['cancelled', false, true, null],
  ] as const)(
    'test_research_panel_offers_only_actions_the_%s_stage_allows',
    async (stage, canDecide, startDisabled, message) => {
      const api = stubApi({ runs: [run('succeeded')], artifacts: [artifact(report)], stage })
      await renderPanel(api)

      expect(button('Approve research') !== null).toBe(canDecide)
      expect(button('Reject research') !== null).toBe(canDecide)
      expect(button('Start research')?.disabled).toBe(startDisabled)
      expect(screen.queryByText(/^Research (approved|rejected)\.$/)?.textContent ?? null).toBe(message)
    },
  )

  it('test_research_panel_reports_stage_changes_after_start_and_terminal_run', async () => {
    const api = stubApi()
    await renderPanel(api)
    expect(api.stageChanges).toEqual([])

    api.state.stage = 'in_progress'
    await click('Start research')
    expect(api.stageChanges).toEqual(['in_progress'])

    api.state.runs = [run('running')]
    await advance(2000)
    expect(api.stageChanges).toEqual(['in_progress'])

    api.state.runs = [run('succeeded')]
    api.state.stage = 'awaiting_approval'
    await advance(2000)
    expect(api.stageChanges).toEqual(['in_progress', 'awaiting_approval'])
    expect(button('Approve research')).not.toBeNull()
  })

  it('test_research_panel_labels_report_from_an_earlier_run', async () => {
    const label = 'This report is from an earlier run, not the latest one.'
    const current = stubApi({ runs: [run('succeeded')], artifacts: [artifact(report)] })
    await renderPanel(current)
    expect(screen.queryByText(label)).toBeNull()
    cleanup()

    const rerun = stubApi({
      runs: [run('failed', { id: 'run-2' }), run('succeeded')],
      artifacts: [artifact(report)],
    })
    await renderPanel(rerun)
    expect(screen.getByText(label)).toBeTruthy()
  })
})
