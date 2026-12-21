const storageKey = 'pandabuddy.community.v1'
let threads = []
let thread = null
let catalog = { places: {}, formats: [] }
function restoreLocal() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) || '{}')
    threads = Array.isArray(saved.threads) ? saved.threads : []
    lang = saved.lang === 'zh' ? 'zh' : 'en'
  } catch {
    notify(tr(['History is unavailable in this browser.', '此浏览器无法读取历史记录。']))
  }
}
function persist() {
  try {
    localStorage.setItem(storageKey, JSON.stringify({ lang, threads }))
  } catch {
    notify(
      tr([
        'Browser storage is full or disabled. Export before closing.',
        '存储空间不足或不可用，请在关闭前导出。',
      ]),
    )
  }
}
function ensureThread(title) {
  if (!thread) {
    thread = { id: newLocalId(), title: title.slice(0, 75), picked, turns: [] }
    threads.unshift(thread)
  }
  return thread
}
function latestTurn() {
  return thread?.turns.findLast((t) => t.view)
}
function currentIds(v) {
  if (!v) return []
  return v.days ? v.days.flatMap((d) => d.stops.map((s) => s.id)) : v.ids
}
function chooseTravelStyle(k) {
  if (busy) return
  picked = k
  if (thread) thread.picked = k
  syncCrew()
  persist()
}
function openThread(t = null, target = '') {
  if (busy) return
  thread = t
  picked = t?.picked ?? -1
  $('panel').close()
  repaint()
  requestAnimationFrame(() => {
    const node = target && $(target)
    if (node) node.scrollIntoView({ block: 'start', behavior: 'instant' })
    else window.scrollTo({ top: thread ? document.body.scrollHeight : 0 })
  })
}
function historyPanel(saved) {
  const body = panel(saved ? tr(['Saved trips', '收藏的行程']) : tr(['History', '历史记录']))
  body.append(make('p', 'muted', tr(['Stored in this browser only.', '只保存在此浏览器里。'])))
  let n = 0
  for (const t of threads) {
    const list = saved ? t.turns.filter((row) => row.saved).reverse() : [t.turns.at(-1)]
    for (const entry of list) {
      if (!entry) continue
      n++
      const row = make('div', 'history-row')
      const jump = button('', () => openThread(t, entry.id), 'history-jump')
      jump.append(
        make('strong', '', saved ? titleOf(entry.view) : t.title),
        make(
          'small',
          'muted',
          saved ? tr(['Open in conversation', '回到对话']) : t.turns.length + tr([' messages', ' 条消息']),
        ),
      )
      const remove = button(
        '',
        () => {
          if (saved) {
            entry.saved = false
          } else {
            if (
              !confirm(
                tr([
                  'Delete this conversation and its saved trips from this browser?',
                  '要从浏览器删除此对话和里面收藏的行程吗？',
                ]),
              )
            )
              return
            threads = threads.filter((x) => x.id !== t.id)
            if (thread === t) {
              thread = null
              picked = -1
            }
          }
          persist()
          repaint()
          historyPanel(saved)
        },
        'icon-btn',
        saved ? 'bookmark' : 'trash',
      )
      remove.setAttribute('aria-label', saved ? tr(['Unsave', '取消收藏']) : tr(['Delete chat', '删除对话']))
      row.append(jump, remove)
      body.append(row)
    }
  }
  if (!n)
    body.append(
      make(
        'p',
        'blank',
        saved
          ? tr(['Use Save on an itinerary to find it here.', '收藏行程后可以在这里找到。'])
          : tr(['No conversations yet.', '还没有历史对话。']),
      ),
    )
}
function titleOf(v) {
  const names = [
    ...new Set(
      currentIds(v)
        .map((id) => catalog.places[id])
        .filter(Boolean)
        .map(area),
    ),
  ]
  return (
    names.slice(0, 3).join(' → ') +
    (names.length > 3 ? '…' : '') +
    (v.days
      ? ' · ' + v.days.length + tr([v.days.length === 1 ? ' day' : ' days', ' 天'])
      : tr([' · Explore', ' · 备选地点']))
  )
}
function addTurn(q, a, view = null) {
  const turn = { id: newLocalId(), q, a, view }
  ensureThread(q).turns.push(turn)
  persist()
  repaint()
  const row = $(turn.id)
  requestAnimationFrame(() => row.scrollIntoView({ block: 'start', behavior: 'instant' }))
  return turn
}
function downloadFile(blob, ext) {
  const a = make('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'PandaBuddy.' + ext
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 30000)
}
async function exportPanel(view) {
  const box = panel(tr(['Export itinerary', '导出行程']), 'wide')
  const options = make('div', 'export-actions')
  const preview = make('div', 'export-preview', tr(['Preparing your preview…', '正在生成预览…']))
  box.append(options, preview)
  const payload = { days: view.days, mode: view.mode, notes: view.notes || {}, zh: lang === 'zh' }
  try {
    const doc = await post('document', payload)
    if (!preview.isConnected) return
    const canvas = tripImage(doc)
    preview.replaceChildren(canvas)
    for (const fmt of ['png', ...catalog.formats]) {
      const title = { png: tr(['Phone image', '手机长图']), docx: 'Word', pdf: 'PDF' }[fmt]
      const action = button(
        title,
        async () => {
          action.disabled = true
          try {
            const blob =
              fmt === 'png'
                ? await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))
                : await post('document', { ...payload, format: fmt }, true)
            if (!blob || !blob.size) throw Error('empty')
            downloadFile(blob, fmt)
          } catch (e) {
            showError(e)
          } finally {
            action.disabled = false
          }
        },
        fmt === 'png' ? 'primary' : 'outline',
        'download',
      )
      options.append(action)
    }
    if (!catalog.formats.includes('pdf'))
      options.append(button(tr(['Print / PDF', '打印 / PDF']), () => window.print(), 'outline'))
  } catch {
    preview.textContent = tr([
      'Preview unavailable. Check the current guide and try again.',
      '暂时不能生成预览，请核对当前资料后重试。',
    ])
  }
}
