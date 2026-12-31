// Vercel runs this before serving: mac.html is index.html with the Mac download first. middleware.js sends it to
// Macs, iPhones and iPads, so the right button is in the page from the start and nothing moves as it loads.
import { readFileSync, writeFileSync } from 'node:fs'

const release = 'https://github.com/bentsignal/relay/releases/latest/download'
const index = readFileSync('public/index.html', 'utf8')
const swaps = [
  [`<a id="first" class="button" href="${release}/Relay-Setup.exe">Download for Windows</a>`,
   `<a id="first" class="button" href="${release}/Relay-Setup.pkg">Download for Mac</a>`],
  [`<a id="second" href="${release}/Relay-Setup.pkg">for Mac</a>`,
   `<a id="second" href="${release}/Relay-Setup.exe">for Windows</a>`],
]
let mac = index
for (const [from, to] of swaps) {
  if (!mac.includes(from)) throw new Error(`index.html no longer has: ${from}`)
  mac = mac.replace(from, to)
}
writeFileSync('public/mac.html', mac)
