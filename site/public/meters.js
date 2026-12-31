// Lets the meters in the picture of the mixer move, as they do in the app. Beside the picture there is
// a strip of each meter dark, dim (the peak it holds) and lit, from the same camera (art/hero_pack.py);
// this shows as much of each as the sound would. The picture alone is complete without it.
const inputs = ['mic', 'game', 'music', 'chat', 'studio']
// What each output hears, as the picture's "Send to" buttons are set.
const outputs = [['game', 'music', 'chat', 'studio'], ['mic'], ['mic', 'game', 'music']]
// Where the picture's meters stand: lit up to, and the peak, as shares of the scale.
const start = [[0.48, 0.61], [0.77, 0.89], [0.78, 0.9], [0.52, 0.65], [0.81, 0.93], [0.8, 0.9], [0.81, 0.9], [0.85, 0.96]]
const still = matchMedia('(prefers-reduced-motion: reduce)')
const small = matchMedia('(max-width: 800px), (max-aspect-ratio: 1/1)')
const figure = document.querySelector('figure')
const numbers = fetch('/hero.json').then((r) => r.json())

let meters = []
let width = 0
let moving = false
let shown = true
let frame = 0
let last = 0

still.addEventListener('change', setUp)
small.addEventListener('change', setUp)
new ResizeObserver(() => fit()).observe(figure)
document.addEventListener('visibilitychange', play)
new IntersectionObserver(([entry]) => {
  shown = entry.isIntersecting
  play()
}).observe(figure)
setUp()

async function setUp() {
  figure.querySelectorAll('canvas').forEach((c) => c.remove())
  meters = []
  moving = false
  if (still.matches) return
  const name = small.matches ? 'tall' : 'wide'
  const sheet = new Image()
  sheet.src = `/meters-${name}.webp`
  const [all] = await Promise.all([numbers, sheet.decode(), figure.querySelector('img').decode()])
  if (still.matches || name !== (small.matches ? 'tall' : 'wide') || meters.length) return
  const { p, strips } = all[name]
  meters = strips.map(([x, y, w, h, at, sw, sh, left, top, bottom], i) => {
    const canvas = document.createElement('canvas')
    canvas.style.cssText = `left:${x * 100}%;top:${y * 100}%;width:${w * 100}%;height:${h * 100}%`
    // From the screenshot's pixels to this strip's.
    const point = (px, py) => {
      const d = p[6] * px + p[7] * py + 1
      return [(((p[0] * px + p[1] * py + p[2]) / d - x) / w) * sw, (((p[3] * px + p[4] * py + p[5]) / d - y) / h) * sh]
    }
    const [lit, peak] = start[i]
    const sides = [0, 1].map((s) => ({ x: left + 16 * s, lit: lit - 0.02 * s, peak: peak - 0.02 * s, held: 0 }))
    return { canvas, context: canvas.getContext('2d'), sheet, at, w, sw, sh, top, bottom, point, sides, drawn: '' }
  })
  width = 0
  fit()
  // They stand as in the picture, fade in over it, and only then start to move.
  const mine = meters
  figure.append(...mine.map((m) => m.canvas))
  const fades = mine.map((m) => m.canvas.animate({ opacity: [0, 1] }, { duration: 500, delay: 700, fill: 'backwards' }))
  await Promise.allSettled(fades.map((f) => f.finished))
  if (meters !== mine) return
  moving = true
  play()
}

// Each canvas as large as it is on screen: scaled down by the browser instead, the segments shimmer.
function fit() {
  const now = figure.clientWidth * devicePixelRatio
  if (now === width) return
  width = now
  for (const m of meters) {
    const scale = Math.min(1, (m.w * width) / m.sw)
    m.canvas.width = Math.ceil(m.sw * scale)
    m.canvas.height = Math.ceil(m.sh * scale)
    m.context.scale(m.canvas.width / m.sw, m.canvas.height / m.sh)
    m.context.imageSmoothingQuality = 'high'
    m.drawn = ''
    draw(m)
  }
}

function play() {
  cancelAnimationFrame(frame)
  if (shown && !document.hidden && moving) frame = requestAnimationFrame(tick)
}

function tick(now) {
  frame = requestAnimationFrame(tick)
  const passed = now - last
  if (passed < 30) return
  last = now
  const dt = Math.min(passed, 100) / 1000
  const heard = sound(now / 1000)
  const levels = [
    ...inputs.map((name) => heard[name]),
    ...outputs.map((from) => 0.03 + Math.max(...from.map((name) => heard[name]))),
  ]
  meters.forEach((m, i) => {
    m.sides.forEach((side, s) => {
      const level = Math.min(0.97, levels[i] - s * 0.012 + (Math.random() - 0.5) * 0.02)
      side.lit += (level - side.lit) * (1 - Math.exp(-dt * (level > side.lit ? 26 : 5)))
      if (side.lit >= side.peak) {
        side.peak = side.lit
        side.held = 0.9
      } else if ((side.held -= dt) < 0) side.peak = Math.max(side.lit, side.peak - 0.22 * dt)
    })
    draw(m)
  })
}

// Something like a song, a game, and two people taking turns to talk.
function sound(t) {
  const beat = (t * 1.8) % 1
  const half = (t * 3.6) % 1
  const turn = Math.sin(t * 0.7) + 0.5 * Math.sin(t * 0.31 + 1)
  const talk = (from) => 0.36 + 0.4 * Math.sqrt(Math.abs(Math.sin(t * 5.1 + from) * Math.sin(t * 1.9 + from * 2)))
  return {
    mic: turn > -0.2 ? talk(0) : 0.16,
    chat: turn < 0.2 ? talk(2) + 0.04 : 0.2,
    music: 0.66 + 0.24 * Math.exp(-beat * 4) + 0.06 * Math.exp(-half * 5) + 0.03 * Math.sin(t * 0.9),
    game: 0.64 + 0.12 * Math.sin(t * 0.8) + 0.13 * Math.max(0, Math.sin(t * 2.3) * Math.sin(t * 3.7)),
    studio: 0.72 + 0.1 * Math.sin(t * 1.3) + 0.08 * Math.sin(t * 2.9 + 1),
  }
}

function draw(m) {
  // Whole segments, six of the screenshot's pixels each.
  const edge = (share) => m.bottom - 6 * Math.round((share * (m.bottom - m.top)) / 6)
  const edges = m.sides.map((side) => [m.top - 5, edge(side.peak), edge(side.lit)])
  const key = edges.join()
  if (key === m.drawn) return
  m.drawn = key
  for (let look = 0; look < 3; look++) {
    m.context.save()
    m.context.beginPath()
    m.sides.forEach(({ x }, s) => {
      // The dark look covers the picture's own meters, soft edges and all, and what stands beside them.
      const from = look ? x - 2 : x - 5
      const to = look ? x + 14 : x + 26
      m.context.moveTo(...m.point(from, edges[s][look]))
      m.context.lineTo(...m.point(to, edges[s][look]))
      m.context.lineTo(...m.point(to, m.bottom + 3))
      m.context.lineTo(...m.point(from, m.bottom + 3))
      m.context.closePath()
    })
    m.context.clip()
    m.context.drawImage(m.sheet, m.at + look * (m.sw + 2), 0, m.sw, m.sh, 0, 0, m.sw, m.sh)
    m.context.restore()
  }
}
