const dayTones = ['#0b755c', '#b84a2c', '#3c55ac', '#7e4696', '#93610b']
function dayName(i) {
  return tr(['Day ' + (i + 1), '第 ' + (i + 1) + ' 天'])
}
function mapView(view, initial = -1) {
  let map,
    layer,
    active = initial
  const box = panel(tr(['Trip map', '行程地图']), 'atlas', () => map?.remove())
  const days = view.days || [{ stops: view.ids.map((id) => ({ id })) }]
  const tabbar = make('div', 'atlas-days')
  const frame = make('div', 'atlas-frame')
  const layout = make('div', 'atlas-layout')
  const list = make('div', 'atlas-stops')
  const viewport = make('div', 'atlas-map')
  const caption = make('div', 'map-caption')
  const summary = make('span')
  const fit = button(tr(['Fit stops', '显示全部']), () => refit(), 'mini')
  const status = make('p', 'map-warning')
  const opts = make('div', 'map-options')
  opts.append(fit)
  caption.append(summary, opts)
  frame.append(viewport, caption, status)
  layout.append(frame, list)
  box.append(tabbar, layout)
  map = L.map(viewport, {
    zoomControl: false,
    attributionControl: false,
    maxZoom: 17,
    minZoom: 2,
    zoomAnimation: false,
  })
  L.control.zoom({ position: 'topright' }).addTo(map)
  L.control.scale({ imperial: false }).addTo(map)
  const credit = L.control.attribution({ prefix: false }).addTo(map)
  credit.addAttribution('<a href="https://leafletjs.com/" target="_blank" rel="noopener">Leaflet</a>')
  const pins = L.layerGroup().addTo(map)
  let bounds = [],
    rows = []
  function mapHint() {
    status.textContent = view.days
      ? tr([
          'Dashed lines show visit order. Check walking or transit directions separately.',
          '虚线仅表示游览顺序，请另外核对步行或乘车路线。',
        ])
      : tr([
          'Positions are approximate. Check the entrance in your map app.',
          '位置仅供参考，请在地图应用内核对入口。',
        ])
    if (catalog.tiles && !layer)
      status.textContent += tr([
        ' Street map loads OpenStreetMap tiles.',
        ' 街道地图将加载 OpenStreetMap 瓦片。',
      ])
  }
  function refit() {
    if (!bounds.length) {
      map.setView([32, 108], 4)
      return
    }
    map.fitBounds(bounds, { maxZoom: 15, padding: [54, 60], animate: false })
  }
  if (catalog.tiles) {
    const streets = button(
      tr(['Street map', '街道地图']),
      () => {
        if (layer) {
          map.removeLayer(layer)
          layer = null
          streets.textContent = tr(['Street map', '街道地图'])
        } else {
          layer = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            attribution:
              '© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap contributors</a>',
            maxZoom: 17,
            updateWhenIdle: true,
            keepBuffer: 1,
          })
          layer.on(
            'tileerror',
            () =>
              (status.textContent = tr([
                'Some map tiles are unavailable. Pins still work.',
                '部分地图瓦片载入失败，仍可查看标记。',
              ])),
          )
          layer.addTo(map)
          streets.textContent = tr(['Pins only', '只看标记'])
        }
        viewport.classList.toggle('streets', !!layer)
        mapHint()
      },
      'mini',
    )
    streets.title = tr(['Load map tiles from OpenStreetMap', '从 OpenStreetMap 加载地图'])
    opts.prepend(streets)
  }
  function select(row, scroll = false) {
    for (const r of rows) {
      r.el.classList.toggle('highlight', r === row)
      r.pin?.getElement()?.classList.toggle('highlight', r === row)
    }
    if (scroll) row.el.scrollIntoView({ block: 'nearest' })
    if (row.pin) {
      map.panTo(row.pin.getLatLng(), { animate: false })
      row.pin.openTooltip()
    }
  }
  function show(index) {
    active = index
    pins.clearLayers()
    list.replaceChildren()
    bounds = []
    rows = []
    tabbar
      .querySelectorAll('button')
      .forEach((b, i) => b.setAttribute('aria-pressed', String(i - 1 === active)))
    days.forEach((day, d) => {
      if (active >= 0 && d !== active) return
      const tone = dayTones[d % dayTones.length]
      const section = make('section', 'map-day')
      section.style.setProperty('--tone', tone)
      section.append(make('h3', '', view.days ? dayName(d) : tr(['Shortlist', '备选清单'])))
      list.append(section)
      const points = []
      for (const [index, stop] of day.stops.entries()) {
        const p = catalog.places[stop.id]
        if (!p) continue
        const row = { el: make('div', 'map-row') }
        const label = button('', () => select(row), 'pin-heading')
        label.append(make('b', 'num', String(index + 1)), placeName(p))
        row.el.append(label, placeLinks(p))
        section.append(row.el)
        rows.push(row)
        if (!p.point) {
          label.disabled = true
          row.el.append(make('small', 'muted', tr(['No pin · search by name', '暂无坐标，可按名称搜索'])))
          points.push(null)
          continue
        }
        const pin = make('div', 'pin', String(index + 1))
        pin.style.setProperty('--tone', tone)
        row.pin = L.marker(p.point, {
          icon: L.divIcon({ html: pin, className: 'stop-marker', iconSize: [32, 32], iconAnchor: [16, 16] }),
          title: pretty(p),
        })
          .bindTooltip(make('span', '', pretty(p)), { direction: 'top', offset: [0, -15] })
          .addTo(pins)
        row.pin.on('click', () => select(row, true))
        points.push(p.point)
        bounds.push(p.point)
      }
      // Draw only consecutive mapped stops. Never bridge an unknown location.
      if (view.days)
        points.forEach((pt, i) => {
          if (i && pt && points[i - 1])
            L.polyline([points[i - 1], pt], {
              weight: 3,
              color: tone,
              dashArray: '6 6',
              opacity: 0.76,
            }).addTo(pins)
        })
    })
    const missing = rows.length - bounds.length
    summary.textContent =
      bounds.length +
      tr([' pins', ' 处标记']) +
      (missing ? ' · ' + missing + tr([' by name', ' 处按名称搜索']) : '')
    mapHint()
    list.scrollTop = 0
    map.invalidateSize()
    refit()
  }
  if (view.days) {
    tabbar.append(button(tr(['Overview', '总览']), () => show(-1), 'day-pill'))
    days.forEach((day, d) => {
      const b = button(dayName(d), () => show(d), 'day-pill')
      b.style.setProperty('--tone', dayTones[d % dayTones.length])
      tabbar.append(b)
    })
  } else tabbar.hidden = true
  show(initial)
  requestAnimationFrame(() => {
    if (viewport.isConnected) {
      map.invalidateSize()
      refit()
    }
  })
}
