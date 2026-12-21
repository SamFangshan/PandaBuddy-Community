const topics = {
  visit: ['What to see', '看点'],
  booking: ['Booking', '预约'],
  transport: ['Getting there', '去程交通'],
  return: ['Getting back', '返程交通'],
  access: ['Entry', '入场要求'],
  food: ['Food', '餐饮'],
}
const timingNames = { outline: ['Without times', '不标时间'], timed: ['With times', '标预计时间'] }
const dayLimit = 14
const places = () => Object.values(catalog.places)
function labels() {
  document.documentElement.lang = lang
  setLabel('new', tr(['New trip', '新行程']))
  setLabel('history', tr(['History', '历史记录']))
  setLabel('saved', tr(['Saved', '已收藏']))
  setLabel('language', tr(['中文', 'English']))
  setLabel('close', tr(['Close', '关闭']))
  setLabel('plan', tr(['Plan a trip', '规划行程']))
  setLabel('browse', tr(['Explore places', '探索地点']))
  setLabel('send', tr(['Send', '发送']))
  $('question').placeholder = catalog.assistant
    ? tr(['Ask Bao about your trip to China…', '想去哪里？问问阿宝…'])
    : tr(['Search your guide by city or place…', '输入城市或地点，搜索旅行资料…'])
  $('question').setAttribute('aria-label', $('question').placeholder)
  $('source').textContent = tr(['Source code ↗', '源代码 ↗'])
  $('source').href = catalog.source || $('source').href
  setLabel(
    'status',
    catalog.assistant
      ? tr(['Bao · AI guide', '阿宝 · AI 向导'])
      : tr(['Local guide', '本地向导']) + ' · ' + places().length + tr([' places', ' 个地点']),
  )
}
function setBusy(value) {
  busy = !!value
  $('busy').hidden = !busy
  $('busy').querySelector('span').textContent = value || ''
  for (const el of document.querySelectorAll('main button,header button,#question')) {
    if (busy) {
      if (!el.disabled) {
        el.disabled = true
        el.dataset.wait = '1'
      }
    } else if (el.dataset.wait) {
      el.disabled = false
      delete el.dataset.wait
    }
  }
}
function repaint() {
  labels()
  $('landing').hidden = !!thread
  $('messages').hidden = !thread
  $('new').hidden = !thread
  if (!thread) drawCrew()
  $('messages').replaceChildren(...(thread?.turns || []).map(drawTurn))
}
function facts(p, day = '') {
  return p.notes.filter((n) => (!day || n.until >= day) && n.until >= new Date().toISOString().slice(0, 10))
}
function about(p, day = '') {
  const body = make('div', 'facts')
  const claims = facts(p, day)
  for (const topic of Object.keys(p.review || {})) {
    body.append(
      make(
        'p',
        'warning',
        tr(topics[topic]) +
          tr([' · Sources differ. Confirm with the operator.', ' · 来源说法不一致，请向运营方核对。']),
      ),
    )
  }
  for (const n of claims) {
    const item = make('div', 'fact')
    item.append(
      make('b', '', tr(topics[n.topic])),
      make('p', '', factText(n)),
      reference(n.source, n.checked, n.until),
    )
    body.append(item)
  }
  const info = make('div', 'fact')
  info.append(make('b', '', tr(['Place record', '地点资料'])), reference(p.source, p.checked))
  if (p.credit) info.append(external(p.credit.text, p.credit.url))
  if (!p.point)
    info.append(make('small', 'muted', tr(['This record has no unique map pin.', '该地暂无唯一坐标。'])))
  body.append(info, placeLinks(p))
  return fold(tr(['Sources & details', '来源与详情']), body)
}
function snippet(p, day = '') {
  const notes = facts(p, day)
  const fact = notes.find((n) => n.topic === 'visit') || notes[0]
  return fact
    ? factText(fact)
    : (lang === 'zh' && p.description_zh ? p.description_zh : p.description) || area(p)
}
const verifyHints = {
  access: ['Check document and entry requirements with the venue.', '请向场馆确认入场证件要求。'],
  booking: [
    'Check the venue’s official page for reservations and availability.',
    '请在场馆官方页面确认预约和余量。',
  ],
  transport: ['Check each connection and the entrance in a map app.', '请在地图应用核对接驳和入口。'],
  return: [
    'Confirm the last departure and pickup point with the operator.',
    '请向运营方确认返程末班和上车点。',
  ],
  food: ['Check the current menu and dietary requirements with staff.', '请向店员核对当日菜单和饮食需求。'],
  visit: ['Check the venue’s current visitor information.', '请查看场馆最新参观指南。'],
}
function renderEvidence(card, request, through) {
  const p = catalog.places[request.id]
  if (!p) {
    card.append(
      make('p', 'warning', tr(['This record is no longer available.', '当前资料中已经没有该地点。'])),
    )
    return
  }
  const rows = facts(p, through).filter((n) => n.topic === request.topic)
  const el = make('section', 'check-line')
  el.append(make('b', '', pretty(p) + ' · ' + tr(topics[request.topic])))
  if (rows.length) {
    el.append(make('p', '', factText(rows[0])))
    for (const row of rows) el.append(reference(row.source, row.checked, row.until))
  } else {
    el.append(
      make(
        'p',
        '',
        p.review?.[request.topic]
          ? tr(['The sources disagree.', '各来源的说法不一致。'])
          : tr(['I don’t have a verified answer for this.', '我还没有可以核实这点的资料。']),
      ),
    )
  }
  el.append(make('p', 'muted', tr(verifyHints[request.topic])), placeLinks(p))
  card.append(el)
}
function showLibrary() {
  const content = panel(tr(['Explore places', '探索地点']), 'wide')
  if (!places().length) {
    content.append(
      make(
        'p',
        'muted',
        tr([
          'This guide is empty. Follow the collection steps in the README, then reload.',
          '资料库为空。请按 README 采集并导入，再刷新。',
        ]),
      ),
      external(tr(['Collection guide', '采集说明']), catalog.source + '#build-a-real-guide-first'),
    )
    return
  }
  const search = field(tr(['City or place', '城市或地点']), 'search', '')
  search.input.placeholder = tr(['Search in English or Chinese', '中英文名称均可'])
  const results = make('div', 'browse-results')
  const draw = () => {
    const query = search.input.value.trim().toLowerCase()
    const byArea = new Map()
    for (const p of places()) {
      if (![p.area, p.area_zh, p.zh, p.name].some((s) => s.toLowerCase().includes(query))) continue
      if (!byArea.has(p.area)) byArea.set(p.area, [])
      byArea.get(p.area).push(p)
    }
    results.replaceChildren()
    for (const list of byArea.values()) {
      const b = button(
        '',
        () => {
          $('panel').close()
          shortlist(area(list[0]), list.map((p) => p.id).slice(0, 42), null, '')
        },
        'area-choice',
      )
      const hint = make('span')
      hint.append(
        make('strong', '', area(list[0])),
        make('small', 'muted', list.slice(0, 3).map(pretty).join(' · ')),
      )
      b.append(icon('place'), hint, make('b', 'amount', String(list.length)), icon('right'))
      results.append(b)
    }
    if (!byArea.size)
      results.append(
        make(
          'p',
          'muted',
          tr(['No matches in this guide. Try a nearby area.', '当前资料没有匹配结果，可以换个地区。']),
        ),
      )
  }
  search.input.oninput = draw
  draw()
  content.append(search.wrap, results)
}
function drawTurn(turn) {
  const section = make('article', 'turn')
  section.id = turn.id
  const a = turn.a
  const header = make('div', 'speaker')
  const logo = make('img')
  logo.src = '/logo.svg'
  logo.alt = ''
  logo.width = 30
  header.append(logo, make('b', '', 'Bao'))
  if (a.engine)
    header.append(
      make(
        'span',
        'muted',
        a.engine === 'assistant' ? tr(['AI guide', 'AI 向导']) : tr(['Local guide', '本地向导']),
      ),
    )
  section.append(make('p', 'prompt', turn.q), header)
  const card = make('div', 'reply')
  if (a.engine === 'unavailable')
    card.append(
      make(
        'p',
        'warning',
        tr([
          'Bao could not verify an AI reply. Showing local matches only.',
          'AI 回答未通过检查，仅显示本地匹配。',
        ]),
      ),
    )
  if (a.answer) card.append(make('p', 'answer', a.answer))
  for (const request of a.lookups || []) renderEvidence(card, request, a.through)
  if (a.citations?.length) {
    const links = make('div', 'sources')
    for (const id of a.citations) {
      const p = catalog.places[id]
      if (p) {
        const ref = make('div')
        ref.append(make('b', '', pretty(p)), about(p, a.through))
        links.append(ref)
      }
    }
    card.append(fold(tr(['Records used for context', '相关资料']), links))
  }
  const v = turn.view
  if (v && currentIds(v).some((i) => !catalog.places[i])) {
    card.append(
      make(
        'p',
        'warning',
        tr([
          'A place is missing in the current guide. Rebuild this route before travelling.',
          '当前资料缺少旧地点，请重新规划。',
        ]),
      ),
      button(tr(['Browse places', '探索地点']), showLibrary, 'soft', 'place'),
    )
  } else if (v) {
    const row = make('div', 'result-bar')
    row.append(make('h2', '', titleOf(v)))
    const map = button(tr(['View map', '查看地图']), () => mapView(v), 'soft', 'map')
    row.append(map)
    card.append(row)
    if (v.days) renderTrip(card, turn)
    else renderIdeas(card, v)
  } else if ((!a.answer && !a.lookups?.length) || a.browse) {
    card.append(button(tr(['Browse the guide', '查看资料库']), showLibrary, 'outline', 'place'))
  }
  if (a.steps?.length) {
    const labels = {
      retrieve: ['Matched your request', '匹配请求'],
      generate: ['Asked the model', '请求模型'],
      search_places: ['Looked up places', '查找地点'],
      check_evidence: ['Checked a source', '核对资料'],
      route_preview: ['Ordered stops', '安排地点顺序'],
      validate: ['Checked format and place IDs', '核对格式和地点编号'],
    }
    const box = make('div', 'trace')
    for (const step of a.steps) {
      box.append(
        make(
          'div',
          '',
          tr(labels[step.stage] || [step.stage, step.stage]) +
            ' · ' +
            step.ms +
            ' ms' +
            (step.status === 'error' ? ' !' : ''),
        ),
      )
    }
    card.append(fold(tr(['How this was built', '生成步骤']), box))
  }
  section.append(card)
  return section
}
function shortlist(q, ids, count, start, a = {}) {
  const chosen = ids.slice(0, Math.min(42, (count || 2) * (selectedTravelStyle()?.id === 'slow' ? 2 : 3)))
  const view = { ids, chosen, count: count || null, start: start || '', mode: 'ideas' }
  addTurn(q, a, view)
  return view
}
function renderIdeas(parent, v) {
  parent.append(make('p', 'muted', tr(['Choose the places you want to keep.', '勾选想去的地点。'])))
  const grid = make('div', 'ideas')
  const bar = make('div', 'selection')
  const count = make('b', '')
  const hours = field(tr(['Days', '天数']), 'number', v.count || '')
  hours.input.min = 1
  hours.input.max = dayLimit
  hours.input.placeholder = '—'
  const date = field(tr(['Start · optional', '开始日期 · 选填']), 'date', v.start || '')
  date.input.min = '0001-01-01'
  date.input.max = '9998-12-31'
  const actions = make('div', 'actions')
  const message = make('p', 'warning')
  let lastThrough
  function update() {
    const n = v.chosen.length
    const d = +hours.input.value
    count.textContent = n + tr([' selected', ' 个已选'])
    v.count = d || null
    v.start = date.input.value
    // Until a stop has an assigned day, show notes valid for the whole trip.
    const end = new Date((v.start || new Date().toISOString().slice(0, 10)) + 'T00:00:00Z')
    end.setUTCDate(end.getUTCDate() + Math.min(dayLimit, Math.max(1, d || 1)) - 1)
    const through = Number.isFinite(end.getTime()) ? end.toISOString().slice(0, 10) : '9999-12-31'
    if (lastThrough !== through) {
      lastThrough = through
      Array.from(grid.children).forEach((entry, i) => {
        const p = catalog.places[v.ids[i]]
        const details = about(p, through)
        details.open = !!entry.querySelector('details[open]')
        entry.replaceChildren(entry.firstElementChild, make('p', '', snippet(p, through)), details)
      })
    }
    const over = n > d * 5 && d > 0
    message.textContent = !n
      ? tr(['Select at least one place.', '请至少选一个地点。'])
      : d && !hours.input.validity.valid
        ? tr(['Choose 1 to 14 days.', '请选择 1 至 14 天。'])
        : over
          ? tr([
              'Remove ' + (n - d * 5) + ' stops or add days.',
              '请减少 ' + (n - d * 5) + ' 个地点或增加天数。',
            ])
          : d > n
            ? tr([
                'Some days will stay open. Add places or choose a shorter trip.',
                '有些天会留空。可增加地点或缩短旅程。',
              ])
            : ''
    message.hidden = !message.textContent
    for (const b of actions.querySelectorAll('button'))
      b.disabled = !n || over || !hours.input.validity.valid || !date.input.validity.valid
    persist()
  }
  hours.input.oninput = date.input.oninput = update
  for (const id of v.ids) {
    const p = catalog.places[id]
    const entry = make('div', 'idea')
    const b = button(
      '',
      () => {
        v.chosen = v.chosen.includes(id) ? v.chosen.filter((x) => x !== id) : [...v.chosen, id]
        b.setAttribute('aria-pressed', String(v.chosen.includes(id)))
        update()
      },
      'select-place',
    )
    b.setAttribute('aria-pressed', String(v.chosen.includes(id)))
    b.append(make('span', 'tick', '✓'), placeName(p))
    entry.append(b)
    grid.append(entry)
  }
  for (const mode of ['outline', 'timed']) {
    actions.append(
      button(
        tr(timingNames[mode]),
        () => {
          if (!v.count) {
            hours.input.focus()
            notify(tr(['How many days?', '想玩几天？']))
            return
          }
          createPlan(v.chosen, v.count, v.start, mode)
        },
        mode === 'timed' ? 'primary' : 'outline',
        mode === 'timed' ? 'clock' : 'layers',
      ),
    )
  }
  bar.append(count, hours.wrap, date.wrap, actions)
  parent.append(bar, message, grid)
  update()
}

function renderTrip(card, turn) {
  const v = turn.view
  const toolbar = make('div', 'trip-tools')
  const mark = button(
    '',
    () => {
      turn.saved = !turn.saved
      sync()
      persist()
      notify(
        turn.saved
          ? tr(['Saved to this browser', '已收藏到此浏览器'])
          : tr(['Removed from Saved', '已取消收藏']),
      )
    },
    'outline',
    'bookmark',
  )
  function sync() {
    mark.setAttribute('aria-pressed', String(!!turn.saved))
    let span = mark.querySelector('span')
    if (!span) {
      span = make('span')
      mark.append(span)
    }
    span.textContent = turn.saved ? tr(['Saved', '已收藏']) : tr(['Save', '收藏'])
  }
  sync()
  const edit = button(tr(['Edit places', '编辑地点']), () => editTrip(v), 'outline', 'edit')
  const switchMode = button(
    tr(timingNames[v.mode === 'timed' ? 'outline' : 'timed']),
    () => {
      v.mode = v.mode === 'timed' ? 'outline' : 'timed'
      persist()
      repaint()
      $(turn.id).scrollIntoView({ block: 'start', behavior: 'instant' })
    },
    'outline',
    v.mode === 'timed' ? 'layers' : 'clock',
  )
  const actions = button(tr(['Export', '导出']), () => exportPanel(v), 'primary', 'download')
  toolbar.append(mark, edit, switchMode, actions)
  const index = thread.turns.indexOf(turn)
  const previous = thread.turns.slice(0, index).findLast((t) => t.view?.days)
  if (previous)
    toolbar.append(
      button(
        tr(['Previous version', '上一版']),
        () => $(previous.id).scrollIntoView({ block: 'start', behavior: 'smooth' }),
        'quiet',
        'history',
      ),
    )
  card.append(toolbar)
  if (v.mode === 'timed')
    card.append(
      make(
        'p',
        'advice',
        tr([
          '≈ Estimated visit times. Check opening hours, routes and the last return before you go.',
          '≈ 为预计时间，请在出发前确认开放时间、路线和末班返程。',
        ]),
      ),
    )
  const dayGrid = make('div', 'day-grid')
  v.days.forEach((day, d) => {
    const box = make('section', 'day-box')
    box.style.setProperty('--tone', dayTones[d % dayTones.length])
    const head = make('div', 'day-title')
    head.append(
      make('b', '', dayName(d)),
      make('span', '', day.date),
      button(tr(['Map', '地图']), () => mapView(v, d), 'quiet', 'map'),
    )
    box.append(head)
    for (const [j, stop] of day.stops.entries()) {
      const p = catalog.places[stop.id]
      const item = make('div', 'stop')
      const row = make('div', 'stop-top')
      const badge = make(
        'small',
        'stop-index',
        v.mode === 'timed' ? '≈' + stop.time : String(j + 1).padStart(2, '0'),
      )
      row.append(badge, placeName(p))
      item.append(row, make('p', '', snippet(p, day.date)), about(p, day.date))
      box.append(item)
    }
    if (!day.stops.length) box.append(make('p', 'blank', tr(['Open day', '自由活动'])))
    if (v.notes?.[d]) box.append(make('p', 'my-note', v.notes[d]))
    const checks = make('div', 'checks')
    for (const topic of ['access', 'booking', 'transport', 'return']) {
      const detail = make('div', 'check-line')
      const missing = []
      const required = topic === 'return' ? day.stops.slice(-1) : day.stops
      for (const s of required) {
        const p = catalog.places[s.id]
        const rows = facts(p, day.date).filter((n) => n.topic === topic)
        if (rows.length) {
          const n = rows[0]
          detail.append(
            make('p', '', pretty(p) + ' · ' + factText(n)),
            reference(n.source, n.checked, n.until),
          )
        } else missing.push(pretty(p))
      }
      if (missing.length) {
        detail.append(
          make('small', 'muted', tr(['Unverified for ', '尚未核实 ']) + missing.join(' · ')),
          make('p', '', tr(verifyHints[topic])),
        )
      }
      detail.prepend(make('b', '', tr(topics[topic])))
      checks.append(detail)
    }
    if (day.stops.length) box.append(fold(tr(['Before you go', '出发前确认']), checks))
    dayGrid.append(box)
  })
  card.append(dayGrid)
}
function editTrip(v) {
  const body = panel(tr(['Edit places', '编辑地点']), 'wide')
  let copy = structuredClone(v)
  copy.notes ??= {}
  const contents = make('div', 'edit-days')
  const apply = button(
    tr(['Apply changes', '应用修改']),
    () => {
      if (!contents.querySelectorAll('.edit-stop').length) {
        notify(tr(['Keep at least one stop or start a new trip.', '请至少保留一个地点，或重新规划。']))
        return
      }
      for (const d of copy.days) {
        if (d.stops.some((s, j) => !s.time || (j > 0 && s.time <= d.stops[j - 1].time))) {
          notify(tr(['Put visit times in order first.', '请按顺序填写游览时间。']))
          return
        }
      }
      $('panel').close()
      addTurn(tr(['Update my itinerary', '更新行程']), {}, copy)
    },
    'primary',
  )
  const buttons = make('div', 'actions fixed-actions')
  buttons.append(
    button(tr(['Cancel', '取消']), () => $('panel').close(), 'outline'),
    apply,
  )
  body.append(
    make(
      'p',
      'muted',
      tr([
        'Move or remove a stop. Your previous version stays in this conversation.',
        '可以增减或移动地点，上一版会留在本次对话中。',
      ]),
    ),
    contents,
    buttons,
  )
  function draw() {
    contents.replaceChildren()
    const included = currentIds(copy)
    copy.days.forEach((day, d) => {
      const box = make('section', 'edit-day')
      const title = make('h3', '', dayName(d) + (day.date ? ' · ' + day.date : ''))
      box.append(title)
      for (const [j, s] of day.stops.entries()) {
        const row = make('div', 'edit-stop')
        const p = catalog.places[s.id]
        if (copy.mode === 'timed') {
          const time = make('input')
          time.type = 'time'
          time.value = s.time
          time.setAttribute('aria-label', pretty(p))
          time.onchange = () => {
            s.time = time.value
          }
          row.append(time)
        }
        row.append(placeName(p))
        for (const offset of [-1, 1]) {
          const move = button(
            '',
            () => {
              const other = day.stops[j + offset]
              ;[s.id, other.id] = [other.id, s.id]
              draw()
            },
            'mini',
            offset === -1 ? 'up' : 'down',
          )
          move.disabled = !day.stops[j + offset]
          move.title = tr(offset === -1 ? ['Earlier', '提前'] : ['Later', '推后'])
          move.setAttribute('aria-label', move.title + ' ' + pretty(p))
          row.append(move)
        }
        const del = button(
          '',
          () => {
            day.stops.splice(j, 1)
            draw()
          },
          'mini',
          'trash',
        )
        del.setAttribute('aria-label', tr(['Remove ', '移除 ']) + pretty(p))
        row.append(del)
        box.append(row)
      }
      if (day.stops.length < 5 && included.length < 42) {
        const select = make('select')
        select.setAttribute('aria-label', tr(['Add a stop to ', '添加到 ']) + dayName(d))
        select.append(new Option(tr(['+ Add a place', '+ 添加地点']), ''))
        for (const p of places()
          .filter((p) => !included.includes(p.id))
          .sort((a, b) => pretty(a).localeCompare(pretty(b)))) {
          select.append(new Option(area(p) + ' · ' + pretty(p), p.id))
        }
        select.disabled = select.length === 1
        select.onchange = () => {
          if (!select.value) return
          const last = day.stops.at(-1)?.time
          let start = last ? Math.min(1439, +last.slice(0, 2) * 60 + +last.slice(3) + 120) : 570
          if (last === '23:59') {
            notify(tr(['Adjust the last time first.', '请先调整最后一个时间。']))
            return
          }
          day.stops.push({
            id: select.value,
            time: String(Math.floor(start / 60)).padStart(2, '0') + ':' + String(start % 60).padStart(2, '0'),
          })
          draw()
        }
        box.append(select)
      }
      const note = field(tr(['Day note · optional', '当天备注 · 选填']), 'text', copy.notes[d] || '')
      note.input.placeholder = tr(['Hotel, meeting point or a reminder', '住宿、集合地点或提醒'])
      note.input.maxLength = 320
      note.input.oninput = () => (copy.notes[d] = note.input.value)
      box.append(note.wrap)
      contents.append(box)
    })
  }
  draw()
}

async function createPlan(ids, count, start, mode, question = null, result = {}) {
  setBusy(tr(['Grouping stops and checking your sources…', '正在安排顺序和核对资料…']))
  try {
    const plan = await post('plan', {
      ids,
      count,
      start: start || '',
      style: selectedTravelStyle()?.id || '',
    })
    const view = { mode, days: plan.days, notes: {} }
    addTurn(
      question ||
        tr(['Plan ' + ids.length + ' stops · ', '安排 ' + ids.length + ' 个地点 · ']) + tr(timingNames[mode]),
      { ...result, steps: [...(result.steps || []), ...plan.steps] },
      view,
    )
  } catch (err) {
    showError(err)
  } finally {
    setBusy('')
  }
}
async function advance(base, mode, text) {
  if (busy || !text.trim()) return
  const prev = latestTurn()?.view
  if (!catalog.assistant && !places().length) {
    showLibrary()
    return
  }
  const active = (prev?.chosen ?? currentIds(prev)).filter((id) => !!catalog.places[id])
  const history =
    thread?.turns
      .flatMap((t) => [t.q, t.a.answer || ''])
      .filter(Boolean)
      .slice(-6) || []
  setBusy(tr(['Looking through the guide…', '正在查找资料…']))
  try {
    const a = await post('ask', {
      question: text,
      mode,
      style: selectedTravelStyle()?.id || '',
      zh: lang === 'zh',
      active,
      history,
      count: prev?.days?.length || prev?.count || null,
      start: prev?.days?.[0]?.date || prev?.start || '',
    })
    const askToPlan = mode === 'timed' || mode === 'outline'
    const count = a.count
    if (!a.ids.length) {
      if (!a.answer && !a.lookups?.length) {
        a.answer = tr([
          'I couldn’t find a match in this guide. Try the local name or browse the places I have.',
          '这份指南里没找到匹配的地点。换个名字试试，或者看看已收录的地点。',
        ])
        a.browse = true
      }
      addTurn(text, a)
    } else if (askToPlan && count && a.ids.length <= count * 5) {
      await createPlan(a.ids, count, a.start, mode, text, a)
    } else {
      if (askToPlan && count && a.ids.length > count * 5)
        a.answer = tr([
          'There are more stops than will fit. Choose your favourites first.',
          '地点太多，请先选想去的地方。',
        ])
      if (a.over)
        a.answer = tr([
          'I can plan up to 14 days at a time. Pick a shorter section first.',
          '一次最多可排 14 天，请先选其中一段。',
        ])
      shortlist(text, a.ids, count, a.start, a)
    }
    $('question').value = ''
  } catch (e) {
    showError(e)
  } finally {
    setBusy('')
  }
}
$('composer').onsubmit = (e) => {
  e.preventDefault()
  advance(null, 'ask', $('question').value.trim())
}
$('question').onkeydown = (e) => {
  if (!e.isComposing && e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    $('composer').requestSubmit()
  }
}
$('history').onclick = () => historyPanel(false)
$('saved').onclick = () => historyPanel(true)
$('language').onclick = () => {
  lang = lang === 'en' ? 'zh' : 'en'
  persist()
  repaint()
}
$('new').onclick = $('home').onclick = () => {
  openThread()
  $('question').value = ''
}
$('plan').onclick = () => panel(tr(['Plan a trip', '规划行程'])).append(tripPlanner.start())
$('browse').onclick = showLibrary
$('status').onclick = () => {
  const box = panel('PandaBuddy')
  box.append(
    make(
      'p',
      '',
      catalog.assistant
        ? tr([
            'Bao sends your question, recent turns and matching records to the configured AI provider. Verify details before travelling.',
            '阿宝会将问题、近期对话和匹配资料发给已配置的模型。请在出行前核实细节。',
          ])
        : tr([
            'This guide searches locally reviewed places and arranges your selection by distance. It cannot check live routes or bookings.',
            '本地向导按地名检索和按距离排序，不能核实实时路线或预订情况。',
          ]),
    ),
    make(
      'p',
      '',
      tr([
        'History and saved trips stay in this browser. Delete them in History.',
        '历史记录与收藏保存在当前浏览器，可在历史记录中删除。',
      ]),
    ),
    external(tr(['Source code', '源代码']), catalog.source),
    document.createTextNode(' · '),
    external('AGPL-3.0', '/LICENSE'),
  )
}
async function init() {
  restoreLocal()
  try {
    const response = await fetch('/api/catalog')
    if (!response.ok) throw new Error('guide')
    catalog = await response.json()
    repaint()
  } catch {
    $('intro').replaceChildren(
      make(
        'p',
        'warning',
        tr(['Unable to load the guide. Check your local service.', '加载失败，请检查本地服务。']),
      ),
      button(tr(['Retry', '重试']), () => location.reload(), 'outline'),
    )
  }
}
init()
