import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, SAMPLE_MODE, getStatus, getTopic, getTopicArticles, getTopics } from './api'

const respond = (body, status = 200) => ({ ok: status >= 200 && status < 300, status, json: async () => body })
const mockFetch = (impl) => vi.stubGlobal('fetch', vi.fn(impl))
const lastUrl = () => fetch.mock.calls.at(-1)[0]

afterEach(() => vi.unstubAllGlobals())

describe('api.js talks to the backend', () => {
  it('is not in sample mode', () => {
    expect(SAMPLE_MODE).toBe(false)
  })

  it('builds the Overview query and leaves out empty filters', async () => {
    mockFetch(async () => respond({ topics: [] }))
    await getTopics({ range: '7d', sort: 'growth', q: 'giá vàng', limit: 4, offset: 8 })
    expect(lastUrl()).toBe('/api/topics?range=7d&sort=growth&q=gi%C3%A1+v%C3%A0ng&limit=4&offset=8')

    await getTopics({ source: 'vnexpress' })
    expect(lastUrl()).toBe('/api/topics?range=24h&source=vnexpress&sort=score&limit=10&offset=0')
  })

  it('asks for one topic, and for its articles of a range and source', async () => {
    mockFetch(async () => respond({}))
    await getTopic(23, { range: '6h' })
    expect(lastUrl()).toBe('/api/topics/23?range=6h')
    await getTopicArticles(23, { range: '7d', source: 'tuoitre', limit: 10, offset: 10 })
    expect(lastUrl()).toBe('/api/topics/23/articles?range=7d&source=tuoitre&limit=10&offset=10')
    await getStatus()
    expect(lastUrl()).toBe('/api/status')
  })

  it('returns the parsed JSON', async () => {
    mockFetch(async () => respond({ total: 3 }))
    expect(await getTopics()).toEqual({ total: 3 })
  })

  it('turns a 404 into an ApiError the Topic Detail page can recognise', async () => {
    mockFetch(async () => respond({ error: { code: 'topic_not_found' } }, 404))
    await expect(getTopic(9999)).rejects.toMatchObject({ name: 'Error', status: 404, message: 'Không tìm thấy chủ đề' })
    await expect(getTopic(9999)).rejects.toBeInstanceOf(ApiError)
  })

  it('turns a server error, a network failure and invalid JSON into ApiErrors', async () => {
    mockFetch(async () => respond({}, 500))
    await expect(getStatus()).rejects.toMatchObject({ status: 500 })

    mockFetch(async () => {
      throw new TypeError('Failed to fetch')
    })
    await expect(getStatus()).rejects.toMatchObject({ status: 0 })

    mockFetch(async () => ({ ok: true, status: 200, json: async () => { throw new SyntaxError('bad json') } }))
    await expect(getStatus()).rejects.toBeInstanceOf(ApiError)
  })

  it('encodes a strange topic id instead of building a different URL', async () => {
    mockFetch(async () => respond({}))
    await getTopic('1/../status')
    expect(lastUrl()).toBe('/api/topics/1%2F..%2Fstatus?range=24h')
  })
})
