// The only place that knows where data comes from: the FastAPI backend (docs/API.md).
//
// Requests use relative URLs (`/api/...`). In development Vite proxies them to the backend
// (vite.config.js). For a build served from another origin, set VITE_API_URL (for example
// `http://localhost:8000`) when building, and allow that origin in the backend's ALLOWED_ORIGINS.

// The "Dữ liệu minh họa" badge in the UI shows only while this is true.
export const SAMPLE_MODE = false

const BASE = import.meta.env.VITE_API_URL ?? ''

// `status` is the HTTP status; 0 means the server could not be reached at all.
export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

// GET a path with the non-empty params; errors become an ApiError (status 0 when the server is unreachable).
async function request(path, params = {}) {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== '' && value != null) query.set(key, value)
  }
  const url = `${BASE}${path}${query.size ? `?${query}` : ''}`

  let response
  try {
    response = await fetch(url)
  } catch {
    throw new ApiError(0, 'Không kết nối được máy chủ')
  }
  if (!response.ok) {
    throw new ApiError(response.status, response.status === 404 ? 'Không tìm thấy chủ đề' : `Lỗi máy chủ (${response.status})`)
  }
  try {
    return await response.json()
  } catch {
    throw new ApiError(response.status, 'Phản hồi không hợp lệ')
  }
}

// The URL of one topic, with the id escaped.
const topicPath = (topicId) => `/api/topics/${encodeURIComponent(String(topicId))}`

// GET /api/topics
export function getTopics({ range = '24h', source = '', sort = 'score', q = '', limit = 10, offset = 0 } = {}) {
  return request('/api/topics', { range, source, sort, q, limit, offset })
}

// GET /api/topics/{topic_id}. A missing topic is an ApiError with status 404.
export function getTopic(topicId, { range = '24h' } = {}) {
  return request(topicPath(topicId), { range })
}

// GET /api/topics/{topic_id}/articles: { total, limit, offset, items }, newest first.
export function getTopicArticles(topicId, { range = '24h', source = '', limit = 10, offset = 0 } = {}) {
  return request(`${topicPath(topicId)}/articles`, { range, source, limit, offset })
}

// GET /api/keywords: keywords with the most growth (or articles) in the range.
export function getKeywords({ range = '7d', source = '', sort = 'growth', limit = 10 } = {}) {
  return request('/api/keywords', { range, source, sort, limit })
}

// GET /api/status
export function getStatus() {
  return request('/api/status')
}
