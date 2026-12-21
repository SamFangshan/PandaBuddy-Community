// Controls create visible traveller requests. No intent inference or network call on render.
const tripPlanner = (() => {
  const labels = {
    ideas: ['Explore places', '先看看景点'],
    outline: ['Without times', '不标时间'],
    timed: ['With estimated times', '标上预计时间'],
  }
  const descriptions = {
    ideas: ['Browse individual sights and choose your favourites.', '逐个了解景点，挑出你想去的。'],
    outline: ['A day-by-day route with room for changes.', '按天列出地点和顺序，随时可以调整。'],
    timed: ['Plan your day with adjustable time estimates.', '标出估算时间，方便调整每日行程。'],
  }
  const cardIcon = { ideas: 'gem', outline: 'layers', timed: 'clock' }
  function entryButton(title, subtitle, onClick, keyName, cls) {
    const b = button('', onClick, cls)
    const description = make('span', 'plan-option-text')
    description.append(make('b', '', title), make('small', '', subtitle))
    b.append(icon(keyName), description, icon('right'))
    return b
  }
  function panelField(title, placeholder, value, limit) {
    const label = make('label', 'planning-field', title)
    const field = make('input')
    field.type = 'text'
    field.maxLength = limit
    field.autocomplete = 'off'
    field.value = value
    field.placeholder = placeholder
    label.append(field)
    return { label, field }
  }
  const stages = ['ideas', 'outline', 'timed']
  function start() {
    const dest = panelField(
      tr(['Where would you like to go?', '想去哪里？']),
      tr(['A city, region or type of trip', '城市、地区或感兴趣的主题']),
      '',
      500,
    )
    const details = panelField(
      tr(['Time and interests · optional', '天数、日期和喜好 · 选填']),
      tr(['3 days, street food and gardens', '3 天，喜欢小吃和园林']),
      '',
      200,
    )
    const wrap = make('div', 'planning-entry')
    if (typeof travelStyleSummary === 'function' && selectedTravelStyle()) wrap.append(travelStyleSummary())
    wrap.append(
      dest.label,
      details.label,
      formatButtons((mode) => {
        const text = dest.field.value.trim()
        if (!text) {
          dest.field.setCustomValidity(
            tr(['Tell Bao a destination or an interest.', '写一个地点或感兴趣的主题。']),
          )
          dest.field.reportValidity()
          dest.field.focus()
          return
        }
        $('panel').close()
        advance(null, mode, [text, details.field.value.trim()].filter(Boolean).join('\n'))
      }, stages),
    )
    dest.field.oninput = () => dest.field.setCustomValidity('')
    return wrap
  }
  function formatButtons(callback, formats = ['ideas', 'outline', 'timed']) {
    const group = make('div', 'plan-options')
    group.setAttribute('role', 'group')
    group.setAttribute(
      'aria-label',
      tr(
        formats.includes('ideas')
          ? ['How should we start?', '想从哪一步开始？']
          : ['Itinerary timing', '行程时间偏好'],
      ),
    )
    for (const mode of formats) {
      const b = entryButton(
        tr(labels[mode]),
        tr(descriptions[mode]),
        () => callback(mode),
        cardIcon[mode],
        'plan-option',
      )
      b.dataset.format = mode
      group.append(b)
    }
    return group
  }
  return { start, formatButtons, labels }
})()
