function newLocalId() {
  if (crypto.randomUUID) return crypto.randomUUID()
  // Safari on a LAN HTTP origin exposes getRandomValues but may omit randomUUID.
  return Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) => n.toString(16).padStart(2, '0')).join(
    '',
  )
}
const $ = (id) => document.getElementById(id)
const paths = {
  trash: 'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  layers: 'M3 7l9-4 9 4-9 4-9-4ZM3 12l9 4 9-4M3 17l9 4 9-4',
  clock: 'M22 12A10 10 0 1 1 2 12a10 10 0 1 1 20 0M12 6v6l4 2',
  edit: 'M4 6h10M18 6h2M4 12h2M10 12h10M4 18h10M18 18h2M14 4v4M10 10v4M14 16v4',
  rail: 'M8 3h8q3 0 3 4v9q0 2-2 2H7q-2 0-2-2V7q0-4 3-4ZM5 11h14M9 6h6M8 14.5h.5m7 0h.5M8 18l-3 3m11-3 3 3M9 21h6',
  bus: 'M6 3h12q2 0 2 3v12H4V6q0-3 2-3ZM4 7h16M4 13h16M7 15.5h1m8 0h1M6 18v3h2v-3m8 0v3h2v-3M2 9v3m20-3v3',
  metro: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 16l1-8 4 6 4-6 1 8',
  pier: 'M4 17l-2-5 10-4 10 4-2 5M6 10V5h12v5M12 5V2M12 8v7M2 20q2-2 5 0 2 2 5 0t5 0q3 2 5 0',
  hub: 'M3 7h17l-4-4M21 17H4l4 4',
  place: 'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 0 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  down: 'M6 9l6 6 6-6',
  up: 'M12 20V4M5 11l7-7 7 7',
  history: 'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l3 2',
  bookmark: 'M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2c-5 5-5 15 0 20 5-5 5-15 0-20',
  download: 'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  plus: 'M5 12h14M12 5v14',
  x: 'M6 6l12 12M18 6L6 18',
  right: 'M9 5l7 7-7 7',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6M12 7v.5',
  next: 'M3.5 10a8.8 8.8 0 0 1 15-4L21 9M21 4v5h-5M20.5 14a8.8 8.8 0 0 1-15 4L3 15m0 5v-5h5',
  bulb: 'M9 17c0-4-4-4-4-9a7 7 0 1 1 14 0c0 5-4 5-4 9ZM10 20h4m-3 2h2M10 10l2 2 2-2m-2 2v4',
  map: 'M2 5l7-2 6 2 7-2v16l-7 2-6-2-7 2ZM9 3v16m6-14v16',
  gem: 'M3 9l4-5h10l4 5-9 12ZM3 9h18M12 4L8 9l4 12 4-12Z',
  bowl: 'M2 12h20q-1 8-10 8T2 12M8 21h8M7 9q-2-2 1-4M12 9q-2-3 1-5M15 12l6-10m-3 10 5-7',
  heart: 'M12 21 3.8 13A5.7 5.7 0 0 1 12 5a5.7 5.7 0 0 1 8.2 8Z',
  bubble: 'M3 21l.1-8.5A9 9 0 1 1 12 21Z',
  eyes: 'M6 12a1.2 2.5 0 1 0 2.4 0 1.2 2.5 0 1 0-2.4 0M15.6 12a1.2 2.5 0 1 0 2.4 0 1.2 2.5 0 1 0-2.4 0',
}
function icon(key) {
  const i = document.createElement('i')
  i.dataset.i = key
  i.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + paths[key] + '"/></svg>'
  return i
}
document.querySelectorAll('i[data-i]').forEach((i) => i.replaceWith(icon(i.dataset.i)))

let lang = 'en'
let picked = -1
let busy = false
let cleanup, toastTimer
const tr = (words) => words[lang === 'zh' ? 1 : 0]
const make = (tag, cls = '', value = '') => {
  const node = document.createElement(tag)
  if (cls) node.className = cls
  if (value) node.textContent = value
  return node
}
function button(label, onClick, cls = '', symbol = '') {
  const b = make('button', cls)
  b.type = 'button'
  if (symbol) b.append(icon(symbol))
  if (label) b.append(make('span', '', label))
  b.onclick = onClick
  return b
}
function external(title, url) {
  const a = make('a', '', title + ' ↗')
  a.href = url
  a.target = '_blank'
  a.rel = 'noopener noreferrer'
  return a
}
function setLabel(id, title) {
  $(id).setAttribute('aria-label', title)
  const s = $(id).querySelector('span')
  if (s) s.textContent = title
}
function panel(title, cls = '', onClose = null) {
  if (cleanup) cleanup()
  cleanup = onClose
  $('panelTitle').textContent = title
  $('panel').className = cls
  $('content').replaceChildren()
  $('content').scrollTop = 0
  if (!$('panel').open) $('panel').showModal()
  return $('content')
}
$('close').onclick = () => $('panel').close()
$('panel').onclose = () => {
  if ($('panel').open) return
  if (cleanup) cleanup()
  cleanup = null
  $('content').replaceChildren()
}
function notify(msg) {
  clearTimeout(toastTimer)
  const box = $('toast')
  ;($('panel').open ? $('panel') : document.body).append(box)
  box.hidden = false
  box.textContent = msg
  toastTimer = setTimeout(() => (box.hidden = true), 4000)
}
function fold(title, ...content) {
  const el = make('details')
  el.append(make('summary', '', title), ...content)
  return el
}
function pretty(p) {
  return lang === 'zh' && p.zh ? p.zh : p.name
}
function area(p) {
  return lang === 'zh' && p.area_zh ? p.area_zh : p.area
}
function alternate(p) {
  return pretty(p) === p.name ? p.zh : p.name
}
function factText(n) {
  return lang === 'zh' && n.zh ? n.zh : n.text
}
function placeName(p) {
  const label = make('div', 'place-title')
  label.append(make('strong', '', pretty(p)))
  if (alternate(p)) label.append(make('span', 'alt', alternate(p)))
  return label
}
function placeLinks(p) {
  const row = make('div', 'reference-links')
  if (p.zh) {
    const copy = button(
      tr(['Copy Chinese', '复制中文名']),
      async () => {
        try {
          await navigator.clipboard.writeText(p.zh)
          copy.textContent = tr(['Copied ✓', '已复制 ✓'])
        } catch {
          const manual = make('input', 'manual')
          manual.value = p.zh
          manual.readOnly = true
          copy.replaceWith(manual)
          manual.focus()
          manual.select()
        }
      },
      'mini',
    )
    row.append(copy)
  }
  const label = p.zh || p.name
  const city = p.area_zh || p.area
  const q = encodeURIComponent(city + ' ' + label)
  if (/hong kong|maca[ou]|香港|澳门/i.test(p.area + ' ' + p.area_zh)) {
    row.append(external('Google Maps', 'https://www.google.com/maps/search/?api=1&query=' + q))
  } else {
    row.append(
      external(
        tr(['AMap', '高德']),
        'https://uri.amap.com/search?keyword=' +
          encodeURIComponent(label) +
          '&city=' +
          encodeURIComponent(city) +
          '&view=list&src=PandaBuddy&callnative=1',
      ),
      external(
        tr(['Baidu Maps', '百度地图']),
        'https://map.baidu.com/mobile/webapp/search/search/qt=s&wd=' + q + '&vt=map',
      ),
    )
  }
  return row
}
function reference(url, checked, until) {
  const box = make('div', 'source-line')
  box.append(
    external(new URL(url).hostname.replace(/^www\./, ''), url),
    make(
      'small',
      '',
      tr(['Checked ', '查阅于 ']) + checked + (until ? tr([' · Review by ', ' · 复核期限 ']) + until : ''),
    ),
  )
  return box
}
function field(label, type, value) {
  const wrap = make('label', 'field', label)
  const input = make('input')
  input.type = type
  input.value = value
  wrap.append(input)
  return { wrap, input }
}
function showError(error) {
  notify(
    error.message === 'changed'
      ? tr(['The guide was updated. Reload to use the latest sources.', '资料已更新，请重新载入。'])
      : tr(['That didn’t work. Your previous version is still here.', '这次操作没有完成，上一版仍在。']),
  )
}
async function post(path, body, download = false) {
  const response = await fetch('/api/' + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...body, version: catalog.version }),
    signal: AbortSignal.timeout(120000),
  })
  if (!response.ok) throw new Error(response.status === 409 ? 'changed' : 'request')
  return download ? response.blob() : response.json()
}
