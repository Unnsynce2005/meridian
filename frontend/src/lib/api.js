const BASE = '/api'

async function request(path, opts = {}) {
  const { method = 'GET', body, params } = opts
  let url = `${BASE}${path}`

  if (params) {
    const qs = new URLSearchParams(params).toString()
    url += `?${qs}`
  }

  const headers = {}
  if (body) headers['Content-Type'] = 'application/json'

  const res = await fetch(url, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  })

  if (!res.ok) {
    const text = await res.text()
    throw new Error(`${res.status}: ${text}`)
  }

  return res.json()
}

export const api = {
  // artifacts
  listArtifacts: (params) => request('/artifacts', { params }),
  getArtifact: (id) => request(`/artifacts/${id}`),
  getConnections: (id, limit = 10) => request(`/artifacts/${id}/connections`, { params: { limit } }),
  searchArtifacts: (query, kinds, limit = 20) =>
    request('/artifacts/search', { method: 'POST', body: { query, kinds, limit } }),
  tasteProfile: (items) =>
    request('/artifacts/taste', { method: 'POST', body: { items } }),
  createArtifact: (data) =>
    request('/artifacts', { method: 'POST', body: data }),
  getStats: () => request('/artifacts/stats'),

  // graph
  getFullGraph: (maxNodes = 150, minScore = 0) =>
    request('/graph', { params: { max_nodes: maxNodes, min_score: minScore } }),
  getEgoGraph: (id, hops = 2, maxNodes = 60) =>
    request(`/graph/${id}`, { params: { hops, max_nodes: maxNodes } }),
  triggerRebuild: () => request('/graph/rebuild', { method: 'POST' }),
  triggerIngest: (source, query) =>
    request('/graph/ingest', { method: 'POST', body: { kind: 'ingest', payload: { source, query } } }),
}
