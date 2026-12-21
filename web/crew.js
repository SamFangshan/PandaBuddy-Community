// Order also selects the matching hand-drawn panda in drawPanda().
const crew = [
  {
    id: 'food',
    bg: '#ffac85',
    accent: '#ff6847',
    name: ['Food lover', '美食探索型'],
    quote: ['“Dinner’s booked. Now we need flights.”', '“餐厅订好了，机票还没买。”'],
    plan: ['I’ll favour places with food notes and markets.', '我会优先找有美食资料的地方和市集。'],
  },
  {
    id: 'planner',
    bg: '#9acbff',
    accent: '#4d99ff',
    name: ['Careful planner', '周密计划型'],
    quote: ['“Relax. I made a tab for that.”', '“别慌，表格第八页有写。”'],
    plan: ['I’ll group nearby stops and flag booking details.', '我会把顺路的地点放在一起，提醒你核对预约。'],
  },
  {
    id: 'explorer',
    bg: '#ffe072',
    accent: '#ffc225',
    name: ['Curious explorer', '小众探索型'],
    quote: ['“It’s only a tiny detour.”', '“来都来了，再拐个弯呗。”'],
    plan: ['I’ll look for lanes, pavilions and hillside stops.', '我会留意小巷、亭阁和山间景点。'],
  },
  {
    id: 'slow',
    bg: '#bde69e',
    accent: '#80cc85',
    name: ['Slow traveller', '悠闲慢游型'],
    quote: ['“What if we just stayed here?”', '“要不，今天就坐这儿吧？”'],
    plan: ['I’ll plan fewer stops and leave more time to linger.', '我会少排几个地点，多留点时间慢慢逛。'],
  },
]
const ink = '#1a2424',
  paper = '#fffaf0'
function drawPanda(c, k, sassy = false) {
  const oval = (x, y, w, h, color, rot = 0, line = 0) => {
    c.beginPath()
    c.ellipse(x, y, w, h, rot, 0, Math.PI * 2)
    c.fillStyle = color
    c.fill()
    if (line) {
      c.lineWidth = line
      c.strokeStyle = ink
      c.stroke()
    }
  }
  const path = (d, color, line = 0, edge = ink) => {
    const p = new Path2D(d)
    if (color) {
      c.fillStyle = color
      c.fill(p)
    }
    if (line) {
      c.strokeStyle = edge
      c.lineWidth = line
      c.stroke(p)
    }
  }
  c.lineJoin = c.lineCap = 'round'
  c.save()
  c.translate(160, 148)
  c.rotate([-0.1, 0.06, -0.14, 0.12][k])
  c.translate(-160, -148)
  const accent = crew[k].accent
  path('M52 287 Q50 192 154 189 Q267 184 265 287Z', ink)
  oval(157, 267, 74, 57, paper)
  for (const x of [77, 241]) {
    oval(x, 78, 35, 36, ink)
    oval(x, 78, 21, 22, '#374044')
  }
  path('M44 158C44 99 89 52 156 52C227 52 275 97 275 163C275 258 44 257 44 158Z', paper, 6)
  for (const sign of [-1, 1]) {
    const x = 159 + sign * 53
    oval(x, 145, 30, 40, ink, -sign * 0.58)
    if (sassy) {
      oval(x, 147, 15, 10, paper)
      oval(x + 6, 147, 6, 8, ink)
      path('M' + (x - 17) + ' 138l34 ' + sign * 6, null, 6)
      path('M' + (x - 16) + ' ' + (sign === 1 ? 94 : 104) + 'q18 -10 32 0', null, 6)
    } else if (k === 3 || k === 0)
      path('M' + (x - 12) + ' 145q12 ' + (k === 0 ? -15 : 13) + ' 24 0', null, 5, paper)
    else {
      oval(x, 144, 12, 14, paper)
      oval(x + sign * 2, 146, 7, 10, ink)
      oval(x + 4, 141, 3, 3, 'white')
    }
    oval(159 + sign * 83, 176, 16, 9, '#ff947d')
  }
  path('M148 157Q160 153 170 157Q170 169 159 169Q148 168 148 157Z', ink)
  if (sassy) path('M144 180Q164 182 174 174', null, 4)
  else path('M144 177Q153 182 159 174Q166 182 175 177', null, 4)
  if (k === 0) {
    if (!sassy) path('M149 181Q158 209 170 181Z', '#f67064', 3)
    path('M165 245L269 146M179 247L288 164', null, 7)
    oval(157, 235, 75, 22, '#ffcc4f', 0, 5)
    for (let i = 0; i < 6; i++) path('M' + (113 + i * 14) + ' 242q-19 -40 18 -32', null, 5, '#ff893f')
    path('M78 231Q158 254 239 231Q220 307 158 305Q93 300 78 231Z', '#f44c30', 5)
    path('M91 252Q158 273 227 252', null, 6, paper)
  } else if (k === 1) {
    for (const x of [109, 209]) oval(x, 141, 43, 40, '#9aeaff30', 0, 6)
    path('M153 139h12M64 137L48 124M253 137L270 124', null, 6)
    path('M80 221L235 206L245 307H91Z', '#4968e5', 5)
    path('M95 230L225 218L234 307H105Z', paper, 3)
    for (let y of [243, 261, 279]) path('M126 ' + y + 'l70 -6', null, 4)
    path('M188 274L205 239L268 182L281 197L218 252Z', '#ffcb38', 4)
  } else if (k === 2) {
    path('M69 95Q89 -4 198 28Q233 34 254 88Q157 64 69 95Z', '#fa593c', 5)
    path('M68 94Q153 45 277 85Q290 100 240 104Q152 84 68 94Z', '#ff7a3f', 5)
    path('M161 31L162 67', null, 4)
    path('M47 207L119 226L188 203L268 221L249 303H59Z', '#fff2b0', 5)
    path('M119 228L124 302M188 205L181 300', null, 4, '#c39053')
    path('M114 270Q116 230 154 251T205 242', null, 5, '#50936e')
    oval(205, 239, 10, 10, '#fa593c')
  } else {
    path('M156 61Q107 58 110 19Q155 14 156 61M158 60Q158 12 216 10Q214 63 158 60', '#65ac62', 5)
    path('M190 211Q182 197 194 190M207 210Q198 201 211 188', null, 5, '#fff')
    oval(219, 257, 27, 20, accent, 0, 5)
    path('M106 227H219Q221 306 166 299Q103 297 106 227Z', '#5fa96d', 5)
    oval(162, 229, 56, 9, '#935624', 0, 4)
  }
  for (const sign of [-1, 1]) oval(159 + sign * 81, 264, 36, 29, ink, sign * -0.6)
  c.restore()
  for (const [x, y, r] of [
    [35, 104, 16],
    [281, 55, 19],
    [299, 88, 9],
  ]) {
    c.save()
    c.translate(x, y)
    c.scale(r / 15, r / 15)
    path('M0 -17Q1 -2 13 0Q1 2 0 17Q-2 2 -13 0Q-2 -2 0 -17', paper, 2)
    c.restore()
  }
}
function art(k) {
  const canvas = make('canvas', '')
  canvas.width = 1280
  canvas.height = 852
  const c = canvas.getContext('2d')
  c.scale(4, 4)
  c.fillStyle = crew[k].bg
  c.fillRect(0, 0, 320, 213)
  c.fillStyle = '#17212118'
  for (let i = 0; i < 320; i += 7) for (let j = 0; j < 213; j += 7) c.fillRect(i, j, 1.4, 1.4)
  c.translate(36, -11)
  c.scale(0.78, 0.78)
  drawPanda(c, k)
  return canvas
}
function selectedTravelStyle() {
  return crew[picked]
}
function travelStyleSummary() {
  const style = selectedTravelStyle(),
    row = make('div', 'planning-style')
  if (style) row.append(make('strong', '', tr(style.name)), make('span', '', tr(style.plan)))
  return row
}
function syncCrew() {
  const style = selectedTravelStyle()
  const note = $('styleNote')
  if (!note) return
  note.textContent = style
    ? tr(style.plan)
    : tr([
        'Pick a card and Bao will plan around your style. Or just ask below.',
        '选一张卡，阿宝就按这个风格规划。也可以直接提问。',
      ])
  document
    .querySelectorAll('#intro .role')
    .forEach((b, i) => b.setAttribute('aria-pressed', String(i === picked)))
  $('clearStyle').hidden = !style
}
function drawCrew() {
  const root = $('intro')
  root.replaceChildren()
  const title = make('h1', '', tr(['What’s your travel style?', '你喜欢怎么玩？']))
  const note = make('p', 'deckline')
  note.id = 'styleNote'
  note.setAttribute('aria-live', 'polite')
  const deck = make('div', 'deck')
  deck.setAttribute('role', 'group')
  deck.setAttribute('aria-label', tr(['Travel style for this chat', '本次对话的旅行风格']))
  crew.forEach((style, k) => {
    const b = button('', () => chooseTravelStyle(picked === k ? -1 : k), 'role')
    b.style.setProperty('--card', style.bg)
    b.setAttribute('aria-describedby', 'styleNote')
    const image = art(k),
      copy = make('span', 'role-copy')
    image.setAttribute('aria-hidden', 'true')
    copy.append(make('strong', '', tr(style.name)), make('span', '', tr(style.quote)))
    const check = make('span', 'role-check', '✓')
    check.setAttribute('aria-hidden', 'true')
    b.append(image, copy, check)
    deck.append(b)
  })
  const top = make('div', 'style-intro')
  const clear = button(tr(['Clear', '取消选择']), () => chooseTravelStyle(-1), 'clear-style')
  clear.id = 'clearStyle'
  top.append(note, clear)
  root.append(
    make('b', 'stamp', tr(['PANDABUDDY  /  CHINA TRIP CREW', 'PANDABUDDY  /  中国旅行搭子'])),
    title,
    top,
    deck,
  )
  syncCrew()
}
