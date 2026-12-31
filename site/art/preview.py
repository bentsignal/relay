"""Pictures of the site at a desktop's and a phone's width, and of the README's top as GitHub shows it.

    python site/art/preview.py OUTDIR

Serves the site and the repository on loopback while it photographs them. Renders the README through
GitHub's Markdown API (`gh`), in GitHub's dark style.
"""
import functools
import http.server
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

from PIL import Image

from make import BUILD, PUBLIC, ROOT, photograph


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def serve(folder):
    handler = functools.partial(Quiet, directory=str(folder))
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{server.server_address[1]}'


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    site, repo = serve(PUBLIC), serve(ROOT)
    photograph(site + '/', out / 'site-desktop.png', 1440, 900, 1)
    # Chrome's headless window is never narrower than 500, so a phone is a frame inside it.
    (PUBLIC / 'phone.html').write_text(f'<body style="margin:0"><iframe src="/" width="390" height="844" '
                                       f'style="border:0;display:block"></iframe>')
    try:
        photograph(site + '/phone.html', out / 'site-mobile.png', 600, 844, 2)
    finally:
        (PUBLIC / 'phone.html').unlink()
    Image.open(out / 'site-mobile.png').crop((0, 0, 780, 1688)).save(out / 'site-mobile.png')
    shutil.copy(BUILD / 'og.jpg', out / 'og.jpg')
    shutil.copy(BUILD / 'og-orange.jpg', out / 'og-orange.jpg')

    css = BUILD / 'github-markdown-dark.css'
    if not css.exists():
        urllib.request.urlretrieve('https://cdn.jsdelivr.net/npm/github-markdown-css@5/github-markdown-dark.css', css)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    html = subprocess.run(['gh', 'api', 'markdown', '-f', 'mode=gfm', '-f', 'context=bentsignal/relay', '-f', f'text={readme}'],
                          capture_output=True, text=True, encoding='utf-8', check=True).stdout
    (BUILD / 'readme.html').write_text(f'''<!doctype html><meta charset="utf-8"><base href="/">
<link rel="stylesheet" href="/site/art/build/github-markdown-dark.css">
<style>body{{margin:0;background:#0d1117}}.box{{margin:24px;border:1px solid #30363d;border-radius:6px}}
.bar{{padding:12px 16px;border-bottom:1px solid #30363d;color:#e6edf3;font:600 14px -apple-system,'Segoe UI',sans-serif}}
.markdown-body{{padding:32px}}</style>
<div class="box"><div class="bar">README</div><article class="markdown-body">{html}</article></div>''', encoding='utf-8')
    photograph(repo + '/site/art/build/readme.html', out / 'readme-full.png', 880, 1400, 2)
    Image.open(out / 'readme-full.png').crop((0, 0, 1760, 2100)).save(out / 'readme-top.png')
    (out / 'readme-full.png').unlink()
    print('previews in', out)


if __name__ == '__main__':
    main()
