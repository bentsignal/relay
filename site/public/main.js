// Puts the visitor's system first, and leaves out a download the latest release doesn't have.
const repo = 'https://github.com/bentsignal/relay'
const systems = {
  windows: { name: 'Windows', file: 'Relay-Setup.exe' },
  mac: { name: 'Mac', file: 'Relay-Setup.pkg' },
}
const platform = navigator.userAgentData?.platform || navigator.platform || navigator.userAgent
const mine = /mac|iphone|ipad/i.test(platform) ? 'mac' : 'windows'
const other = mine === 'mac' ? 'windows' : 'mac'
const first = document.getElementById('first')
const second = document.getElementById('second')

show(new Set(Object.values(systems).map((s) => s.file)))
fetch('https://api.github.com/repos/bentsignal/relay/releases/latest')
  .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
  .then((release) => show(new Set(release.assets.map((a) => a.name))))
  .catch(() => {})

function show(files) {
  const has = (key) => files.has(systems[key].file)
  const link = (key) => `${repo}/releases/latest/download/${systems[key].file}`
  first.textContent = has(mine) ? `Download for ${systems[mine].name}` : `${systems[mine].name}: coming soon`
  first.href = has(mine) ? link(mine) : repo
  first.classList.toggle('soon', !has(mine))
  second.hidden = !has(other)
  second.nextSibling.textContent = has(other) ? ' · ' : ''
  second.textContent = has(mine) ? `for ${systems[other].name}` : `Download for ${systems[other].name}`
  second.href = link(other)
}
