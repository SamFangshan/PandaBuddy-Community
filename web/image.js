function tripLine(text) {
  const line = text
    .trim()
    .replace(/^#{1,6}\s+/, '')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
  if (/^\|[ :|\-]+\|$/.test(line)) return ''
  return /^\|.*\|$/.test(line)
    ? line
        .slice(1, -1)
        .split('|')
        .map((x) => x.trim())
        .join('  ·  ')
    : line
}
function wrapTripLine(c, text, width) {
  const rows = []
  let line = ''
  function push() {
    if (line.trim()) rows.push(line.trim())
    line = ''
  }
  function add(piece) {
    if (!line && !piece.trim()) return
    if (line && c.measureText(line + piece).width > width) {
      // Keep closing punctuation attached to the preceding character.
      if (/^[.,!?)，。？！、；：”）】》]/u.test(piece) && line.length > 1) {
        const letters = Array.from(line),
          tail = letters.pop()
        line = letters.join('')
        push()
        line = tail
      } else push()
    }
    if (line || piece.trim()) line += piece
  }
  for (const token of text.match(/[A-Za-z0-9À-ž’'-]+[!?,.;:)”]*|./gu) || []) {
    if (c.measureText(token).width > width) for (const ch of token) add(ch)
    else add(token)
  }
  push()
  return rows
}

// Shared with the print header. Keep the same pose, colours and crop on paper.
function drawTripBao(c) {
  c.save()
  c.beginPath()
  c.rect(0, 0, 123, 89)
  c.clip()
  c.beginPath()
  c.arc(63, 69, 56, 0, Math.PI * 2)
  c.fillStyle = '#dcf797'
  c.fill()
  c.translate(8, 0)
  c.scale(0.34, 0.34)
  drawPanda(c, 2)
  c.restore()
}
function tripImage(doc) {
  const a = { title: doc.title, detail: doc.rows.some(([kind]) => kind === 'slot') ? 'timed' : 'outline' }
  const lines = doc.rows.map(([, clock, line]) => (clock ? clock + ' · ' + line : line))
  const canvas = make('canvas', ''),
    c = canvas.getContext('2d')
  const font = '-apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif'
  const green = '#135b47',
    dark = '#162f29',
    subtle = '#516860',
    cream = '#fffdf6'
  const width = 390,
    margin = 23,
    span = width - 2 * margin
  // Measure in phone points. One bounded bitmap holds all days, including the final note.
  const draw = []
  const put = (text, x, y, size, weight, color) => {
    const type = weight + ' ' + size + 'px ' + font
    draw.push(() => {
      c.font = type
      c.fillStyle = color
      c.fillText(text, x, y)
    })
  }
  const block = (x, y, w, h, color) =>
    draw.push(() => {
      c.fillStyle = color
      c.fillRect(x, y, w, h)
    })
  const dot = (x, y, r, color) =>
    draw.push(() => {
      c.beginPath()
      c.arc(x, y, r, 0, Math.PI * 2)
      c.fillStyle = color
      c.fill()
    })
  let y = 109
  function paragraph(text, size, weight, color, leading, x = margin, measure = span) {
    c.font = weight + ' ' + size + 'px ' + font
    for (const row of wrapTripLine(c, text, measure)) {
      put(row, x, y + size, size, weight, color)
      y += leading
    }
  }
  const heading = /^(Day\s*\d+\b|第\s*[0-9一二三四五六七八九十百]+\s*天)\s*[·.、:：—–-]?\s*/i
  const dayCount = lines.filter((line) => heading.test(line)).length
  const timed = a.detail === 'timed'
  const tag = timed ? tr(['TIMED ITINERARY', '分时行程']) : tr(['TRAVEL ITINERARY', '旅行计划'])
  block(0, 0, width, 89, green)
  draw.push(() => {
    c.save()
    c.translate(width - 123, 0)
    drawTripBao(c)
    c.restore()
  })
  put('PandaBuddy', margin, 38, 23, 800, '#ffffff')
  put(
    dayCount ? tag + '   /   ' + dayCount + tr([dayCount === 1 ? ' DAY' : ' DAYS', ' 天']) : tag,
    margin,
    65,
    12,
    700,
    '#dcf797',
  )
  paragraph(tripLine(a.title), 23, 760, dark, 29)
  y += 10
  let prev = ''
  for (const [i, line] of lines.entries()) {
    const day = line.match(heading),
      slot = line.match(/^(≈?\d\d:\d\d|Morning|PM|Evening|Night|夜间|上午|下午|晚上)\s*·\s*(.+)$/)
    if (day) {
      y += 10
      block(margin, y, span, 1, '#ccdbd2')
      y += 15
      const label = day[1].toUpperCase(),
        place = line.slice(day[0].length)
      c.font = '800 13px ' + font
      const box = Math.max(60, Math.ceil(c.measureText(label).width) + 18)
      block(margin, y, box, 25, '#dcf797')
      put(label, margin + 9, y + 17, 13, 800, dark)
      const start = y
      if (place) paragraph(place, 18, 740, green, 25, margin + box + 10, span - box - 10)
      y = Math.max(y, start + 25) + 12
      prev = 'day'
    } else if (slot) {
      const time = slot[1]
      const estimate = time.startsWith('≈') || !time.includes(':')
      put(time, margin, y + 16, 14, 700, estimate ? green : dark)
      dot(margin + 64, y + 11, 3, estimate ? '#6ba993' : green)
      paragraph(slot[2], 16, 450, dark, 23, margin + 85, span - 85)
      y += 11
      prev = 'slot'
    } else {
      if (prev === 'slot') y += 3
      paragraph(line, 16, 450, dark, 24)
      y += 9
      prev = 'body'
    }
  }
  // Even a one-stop outline should open upright in the phone's photo viewer.
  y = Math.max(378, y + 9)
  block(margin, y, span, 1, '#ccdbd2')
  y += 13
  paragraph(doc.footer, 13, 500, subtle, 20)
  if (doc.links.length) {
    y += 16
    paragraph(doc.heading, 14, 750, green, 22)
    for (const [name, url, meta] of doc.links) {
      paragraph(name, 13, 650, green, 18)
      paragraph(url, 12, 500, subtle, 17)
      paragraph(meta, 12, 450, subtle, 17)
      y += 7
    }
  }
  const height = Math.ceil(y + 22)
  // Bound area and each dimension for older mobile canvas implementations.
  const scale = Math.min(3, Math.sqrt(14000000 / (width * height)), 15800 / height)
  canvas.width = Math.ceil(width * scale)
  canvas.height = Math.ceil(height * scale)
  c.fillStyle = cream
  c.fillRect(0, 0, canvas.width, canvas.height)
  c.scale(scale, scale)
  for (const paint of draw) paint()
  canvas.setAttribute('aria-label', [a.title, ...lines, ...(doc ? doc.links.flat() : [])].join('\n'))
  return canvas
}
