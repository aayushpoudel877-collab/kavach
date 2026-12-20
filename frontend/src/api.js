async function json(res) {
  const body = await res.json().catch(() => ({}))
  if (!res.ok) {
    const d = body.detail
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d[0]?.msg?.replace(/^Value error, /, '') : res.statusText)
  }
  return body
}

export const post = (url, body) =>
  fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(json)

export const get = (url) => fetch(url).then(json)

export function checkImage(file, lang) {
  const form = new FormData()
  form.append('image', file)
  return fetch(`/api/check-image?lang=${lang}`, { method: 'POST', body: form }).then(json)
}

/** POST and read a Server-Sent Events stream; calls onEvent for every `data:` JSON payload. */
export async function stream(url, body, onEvent, signal) {
  const res = await fetch(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
  })
  if (!res.ok) return json(res)
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    let i
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const chunk = buf.slice(0, i)
      buf = buf.slice(i + 2)
      if (chunk.startsWith('data: ')) onEvent(JSON.parse(chunk.slice(6)))
    }
  }
}
