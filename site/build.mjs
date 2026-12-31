// Vercel runs this before serving: mac.html is index.html with the Mac download first. middleware.js sends it to
// Macs, iPhones and iPads, so the right button is in the page from the start and nothing moves as it loads.
import { readFileSync, writeFileSync } from 'node:fs'

const index = readFileSync('public/index.html', 'utf8')
const release = 'https://github.com/bentsignal/relay/releases/latest/download'
// Each button's link, logo and words; what makes it the first or the second stays where it is.
const windows = inside('<a id="first" class="button" ', `href="${release}/Relay-Setup.exe">`, 'Download for Windows</a>')
const mac = inside('<a id="second" class="button quiet" ', `href="${release}/Relay-Setup.pkg">`, 'Download for Mac</a>')
writeFileSync('public/mac.html', index.replace(windows, '\0').replace(mac, windows).replace('\0', mac))

function inside(tag, link, words) {
  const start = index.indexOf(tag + link)
  const end = index.indexOf(words, start)
  const found = index.slice(start + tag.length, end + words.length)
  if (start < 0 || end < 0 || found.includes('\n')) throw new Error(`index.html no longer has: ${tag}${link}…${words}`)
  return found
}
