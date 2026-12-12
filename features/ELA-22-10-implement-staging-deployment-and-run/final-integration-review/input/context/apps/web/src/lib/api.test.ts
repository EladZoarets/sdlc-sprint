import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiRequestError,
  apiBaseUrl,
  createArtifactVersion,
  createVenture,
  fetchHealth,
  getRunMonitor,
  getVenture,
  listApprovals,
} from '@/lib/api'

function mockFetch(impl: (...args: Parameters<typeof fetch>) => Promise<Response>) {
  const spy = vi.fn(impl)
  vi.stubGlobal('fetch', spy)
  return spy
}

const json = (body: unknown, init?: ResponseInit) => new Response(JSON.stringify(body), init)

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('fetchHealth', () => {
  it('test_fetch_health_resolves_on_ok_body', async () => {
    mockFetch(async () => json({ status: 'ok' }))
    await expect(fetchHealth()).resolves.toEqual({ status: 'ok' })
  })

  it('test_fetch_health_calls_api_health_by_default', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    const spy = mockFetch(async () => json({ status: 'ok' }))
    await fetchHealth()
    expect(spy.mock.calls[0][0]).toBe('/api/health')
  })

  it('test_api_base_url_strips_trailing_slash', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://example.test:3001//')
    expect(apiBaseUrl()).toBe('http://example.test:3001')
    const spy = mockFetch(async () => json({ status: 'ok' }))
    await fetchHealth()
    expect(spy.mock.calls[0][0]).toBe('http://example.test:3001/health')
  })

  it('test_fetch_health_rejects_on_non_2xx', async () => {
    mockFetch(async () => json({ status: 'ok' }, { status: 503 }))
    await expect(fetchHealth()).rejects.toThrow()
  })

  it('test_fetch_health_rejects_on_wrong_status_body', async () => {
    mockFetch(async () => json({ status: 'degraded' }))
    await expect(fetchHealth()).rejects.toThrow()
  })

  it('test_fetch_health_rejects_on_invalid_json', async () => {
    mockFetch(async () => new Response('not json'))
    await expect(fetchHealth()).rejects.toThrow()
  })

  it('test_fetch_health_rejects_on_network_error', async () => {
    mockFetch(async () => {
      throw new TypeError('Failed to fetch')
    })
    await expect(fetchHealth()).rejects.toThrow('Failed to fetch')
  })

  it('test_fetch_health_rejects_when_signal_aborted', async () => {
    mockFetch(
      (_input, init) =>
        new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(init.signal?.reason))
        }),
    )
    const controller = new AbortController()
    const pending = fetchHealth(controller.signal)
    controller.abort()
    await expect(pending).rejects.toBeDefined()
  })
})

const apiVenture = {
  id: 'v-1',
  name: 'Idea',
  description: null,
  created_at: '2026-11-23T10:00:00Z',
  updated_at: '2026-11-23T10:00:00Z',
  stages: [],
}

describe('createVenture', () => {
  it('test_create_venture_posts_name_and_description_to_ventures', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    const spy = mockFetch(async () => json(apiVenture, { status: 201 }))
    await expect(createVenture({ name: 'Idea', description: 'Details' })).resolves.toEqual(apiVenture)
    const [url, init] = spy.mock.calls[0]
    expect(url).toBe('/api/ventures')
    expect(init?.method).toBe('POST')
    expect(init?.headers).toEqual({ 'Content-Type': 'application/json' })
    expect(JSON.parse(init?.body as string)).toEqual({ name: 'Idea', description: 'Details' })
  })

  it('test_create_venture_omits_empty_description', async () => {
    const spy = mockFetch(async () => json(apiVenture, { status: 201 }))
    await createVenture({ name: 'Idea', description: '' })
    expect(JSON.parse(spy.mock.calls[0][1]?.body as string)).toEqual({ name: 'Idea' })
  })

  it('test_create_venture_throws_on_non_201_success_status', async () => {
    mockFetch(async () => json(apiVenture, { status: 200 }))
    await expect(createVenture({ name: 'Idea' })).rejects.toMatchObject({
      status: 200,
      code: 'http.200',
      message: 'Request failed with status 200',
    })
  })
})

describe('getVenture', () => {
  it('test_get_venture_gets_encoded_id_and_parses_200', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '')
    const spy = mockFetch(async () => json(apiVenture))
    await expect(getVenture('a/b c')).resolves.toEqual(apiVenture)
    expect(spy.mock.calls[0][0]).toBe('/api/ventures/a%2Fb%20c')
  })

  it('test_get_venture_throws_on_non_200_status', async () => {
    mockFetch(async () => json(apiVenture, { status: 201 }))
    await expect(getVenture('v-1')).rejects.toBeInstanceOf(ApiRequestError)
  })
})

describe('api error parsing', () => {
  it('test_api_envelope_error_maps_to_api_request_error_code_and_message', async () => {
    mockFetch(async () =>
      json({ error: { code: 'venture.not_found', message: 'Venture not found.', details: {} } }, { status: 404 }),
    )
    const error = await getVenture('v-1').catch((caught: unknown) => caught)
    expect(error).toBeInstanceOf(ApiRequestError)
    expect(error).toMatchObject({ status: 404, code: 'venture.not_found', message: 'Venture not found.' })
  })

  it('test_api_non_json_error_falls_back_to_status_message', async () => {
    mockFetch(async () => new Response('<html>oops</html>', { status: 500 }))
    await expect(getVenture('v-1')).rejects.toMatchObject({
      status: 500,
      code: 'http.500',
      message: 'Request failed with status 500',
    })
  })

  it('test_api_fastapi_detail_shape_falls_back_to_generic_message', async () => {
    mockFetch(async () => json({ detail: [{ loc: ['body', 'name'], msg: 'too long' }] }, { status: 422 }))
    await expect(createVenture({ name: 'x'.repeat(201) })).rejects.toMatchObject({
      status: 422,
      code: 'http.422',
      message: 'Request failed with status 422',
    })
  })

  it('test_api_fetch_rejection_propagates', async () => {
    mockFetch(async () => {
      throw new TypeError('Failed to fetch')
    })
    const error = await getVenture('v-1').catch((caught: unknown) => caught)
    expect(error).toBeInstanceOf(TypeError)
    expect(error).not.toBeInstanceOf(ApiRequestError)
  })
})

describe('PRD versions and approvals', () => {
  it('test_client_sends_version_and_approvals_requests', async () => {
    const spy = mockFetch(async (_url, init) =>
      init?.method === 'POST' ? json({ id: 'a-2' }, { status: 201 }) : json([{ id: 'approval-1' }]),
    )
    const edit = { edited_by: 'web-user', content: { summary: 'New' } }

    await expect(createArtifactVersion('v 1', 'prd', 'a/1', edit)).resolves.toEqual({ id: 'a-2' })
    await expect(listApprovals('v 1', 'prd')).resolves.toEqual([{ id: 'approval-1' }])

    const [[postUrl, postInit], [getUrl, getInit]] = spy.mock.calls
    expect(postUrl).toBe('/api/ventures/v%201/stages/prd/artifacts/a%2F1/versions')
    expect(postInit?.method).toBe('POST')
    expect(postInit?.headers).toEqual({ 'Content-Type': 'application/json' })
    expect(JSON.parse(postInit?.body as string)).toEqual(edit)
    expect(getUrl).toBe('/api/ventures/v%201/stages/prd/approvals')
    expect(getInit?.method).toBeUndefined()
  })
})

describe('run monitor', () => {
  it('test_get_run_monitor_fetches_and_surfaces_errors', async () => {
    const monitor = { stages: [], sdlc: null, staging: null, logs: { sdlc: null, staging: null } }
    const spy = mockFetch(async () => json(monitor))
    const signal = new AbortController().signal

    await expect(getRunMonitor('v 1', signal)).resolves.toEqual(monitor)

    expect(spy.mock.calls).toEqual([['/api/ventures/v%201/run-monitor', { signal }]])

    const missing = { error: { code: 'venture.not_found', message: 'The venture does not exist.' } }
    mockFetch(async () => json(missing, { status: 404 }))
    const error = await getRunMonitor('v-1').catch((caught: unknown) => caught)

    expect(error).toBeInstanceOf(ApiRequestError)
    expect(error).toMatchObject({
      status: 404,
      code: 'venture.not_found',
      message: 'The venture does not exist.',
    })
  })
})
