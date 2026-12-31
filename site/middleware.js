// Macs, iPhones and iPads get mac.html (the Mac download first) in place of index.html, decided here before the
// page is sent, so the button never changes after it shows.
export const config = { matcher: '/' }

export default function middleware(request) {
  const platform = request.headers.get('sec-ch-ua-platform') || ''
  const agent = request.headers.get('user-agent') || ''
  if (/mac|ios/i.test(platform) || /Macintosh|iPhone|iPad/.test(agent)) {
    return new Response(null, { headers: { 'x-middleware-rewrite': new URL('/mac.html', request.url).href } })
  }
}
