const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '')

export function apiUrl(path) {
  return `${API_BASE_URL}${path}`
}

export async function apiRequest(path, options = {}) {
  const { headers: optHeaders, ...rest } = options
  const response = await fetch(apiUrl(path), {
    ...rest,
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
      ...(optHeaders || {}),
    },
  })

  const contentType = response.headers.get('content-type') || ''
  if (!contentType.toLowerCase().includes('json')) {
    throw new Error(
      `The API returned an unexpected response (${response.status}, ${contentType || 'unknown content type'}). Check the API URL and server proxy.`,
    )
  }

  const payload = await response.json()

  if (!response.ok) {
    const detail = payload.detail
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg).join(', ')
      : detail || payload.message
    throw new Error(message || `Request failed (${response.status})`)
  }

  return payload
}
