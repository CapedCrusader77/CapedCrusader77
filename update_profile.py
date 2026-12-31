"""Refresh the profile: pull live numbers, render the tiles, update README links.

    python update_profile.py          # contributions for the current year
    python update_profile.py 2026     # keep showing a finished year

The chrome objects are ray-marched on the GPU by profile_scene.glsl.
Needs Windows (Segoe UI), Microsoft Edge and Pillow. Nothing is committed.
"""
import datetime as dt
import hashlib
import html
import json
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / "profile_scene.glsl"
OUT = ROOT / "assets" / "profile"
USER = "CapedCrusader77"
EDGE = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                         Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.exists()), None)
FRAMES, FRAME_MS, SCALE = 36, 110, 2


# ---------- live numbers ----------

def fetch(path):
    return urllib.request.urlopen(f"https://github.com/{path}", timeout=60).read().decode("utf-8")


def quoted(repo, pattern):
    """A number exactly as the project's own README states it; stops if the wording moved."""
    article = re.search(r"<article[^>]*>(.*?)</article>", fetch(f"{USER}/{repo}"), re.S)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", article[1]))) if article else ""
    found = re.search(pattern, text)
    if not found:
        sys.exit(f"{repo}'s README no longer matches {pattern!r}; update the tile text by hand.")
    return found


def contributions(year):
    page = fetch(f"users/{USER}/contributions?from={year}-01-01&to={year}-12-31")
    total = int(re.search(r"js-contribution-activity-description[^>]*>\s*([\d,]+)", page)[1].replace(",", ""))
    levels = {}
    for cell in re.findall(r"<td[^>]*data-date[^>]*>", page):
        day = dt.date.fromisoformat(re.search(r'data-date="([^"]+)', cell)[1])
        if day.year == year:
            levels[day] = int(re.search(r'data-level="(\d)', cell)[1])
    if len(levels) < 365:
        sys.exit(f"Only {len(levels)} days found for {year}; GitHub's page layout may have changed.")
    return total, levels


# ---------- tiles ----------

CSS = """
*{box-sizing:border-box;margin:0}
body{width:860px;font:16px/1.45 "Segoe UI",sans-serif;color:#f3f2f7}
.frame{overflow:hidden}
.frame>section{position:absolute;top:0;left:0;width:100%;height:100%}
.panel{position:absolute;inset:0;border-radius:18px;overflow:hidden;background:#0c0c0f}
.panel::after{content:"";position:absolute;inset:0;border:1px solid #2c2936;border-radius:18px}
canvas{position:absolute}
h2{font-weight:700;font-size:25px;line-height:1.2;letter-spacing:-.02em}
small{display:block;color:#b5b1c4;font-size:13.5px;margin-top:8px}
.hero p{position:absolute;left:49px;top:204px;width:340px;font-size:20px}
.flag div{position:absolute;left:48px;top:20px;width:372px}
.flag .under{top:153px}
.flag p{font-size:18px}
.tile div{position:absolute;left:20px;right:14px;top:200px}
.tile p{margin-top:4px}
.weeks p{position:absolute;left:226px;top:34px;font-size:17px}
.kit{display:grid;grid-template-columns:repeat(4,1fr);gap:20px;padding:24px 28px;font-size:15px}
.kit h2{font-size:18px;margin-bottom:4px}
.link{display:grid;place-items:center;font-weight:700;font-size:18px}
"""

# Draws every canvas on the page: data-s picks the scene, data-t is the position in the loop.
PAINT = """
const source = document.getElementById('scene').textContent, weeks = WEEKS;
const stage = document.createElement('canvas'), g = stage.getContext('webgl', {preserveDrawingBuffer: true});
g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer());
g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW);
g.enableVertexAttribArray(0);
g.bindTexture(g.TEXTURE_2D, g.createTexture());
g.pixelStorei(g.UNPACK_ALIGNMENT, 1);
const weekly = g.getParameter(g.TEXTURE_BINDING_2D);
g.texImage2D(g.TEXTURE_2D, 0, g.LUMINANCE, 53, 1, 0, g.LUMINANCE, g.UNSIGNED_BYTE, new Uint8Array(weeks.map(v => v * 15.9375)));
for (const k of [g.TEXTURE_MIN_FILTER, g.TEXTURE_MAG_FILTER]) g.texParameteri(g.TEXTURE_2D, k, g.NEAREST);
for (const k of [g.TEXTURE_WRAP_S, g.TEXTURE_WRAP_T]) g.texParameteri(g.TEXTURE_2D, k, g.CLAMP_TO_EDGE);
const floats = g.getExtension('OES_texture_float') && g.getExtension('OES_texture_float_linear');
const words = {};
// Distance field of a word: how far each pixel is from the letter edge, negative inside.
function edt(f, n) {
  const d = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1);
  let k = 0; z[0] = -1e20; z[1] = 1e20;
  for (let q = 1; q < n; q++) {
    let s;
    do { const r = v[k]; s = (f[q] + q * q - f[r] - r * r) / (2 * q - 2 * r); } while (s <= z[k] && --k > -1);
    v[++k] = q; z[k] = s; z[k + 1] = 1e20;
  }
  k = 0;
  for (let q = 0; q < n; q++) { while (z[k + 1] < q) k++; d[q] = (q - v[k]) ** 2 + f[v[k]]; }
  return d;
}
function field(on, w, h) {
  const a = Float64Array.from(on, v => v ? 0 : 1e12);
  for (let x = 0; x < w; x++) { const c = new Float64Array(h); for (let y = 0; y < h; y++) c[y] = a[y * w + x]; const r = edt(c, h); for (let y = 0; y < h; y++) a[y * w + x] = r[y]; }
  for (let y = 0; y < h; y++) a.set(edt(a.subarray(y * w, y * w + w), w), y * w);
  return a.map(Math.sqrt);
}
function wordTexture(text, aspect) {
  const id = text + aspect;
  if (words[id]) return words[id];
  const h = 320, w = Math.round(h * aspect), c = document.createElement('canvas'), x = c.getContext('2d');
  c.width = w; c.height = h; x.fillStyle = '#fff'; x.textBaseline = 'alphabetic';
  let size = 300; const pick = () => { x.font = '900 ' + size + 'px "Segoe UI Black"'; x.letterSpacing = -size * .03 + 'px'; return x.measureText(text); };
  let m = pick();
  while (m.width > w * .93 || m.actualBoundingBoxAscent + m.actualBoundingBoxDescent > h * .84) { size -= 4; m = pick(); }
  x.fillText(text, (w - m.width) / 2, (h + m.actualBoundingBoxAscent - m.actualBoundingBoxDescent) / 2);
  const px = x.getImageData(0, 0, w, h).data, on = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) on[i] = px[i * 4 + 3] > 127;
  const out = field(on, w, h), inn = field(on.map(v => !v), w, h), raw = new Float32Array(w * h), data = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) raw[i] = (out[i] - inn[i]) * 2 / h;
  for (let y = 0; y < h; y++) for (let i = 0; i < w; i++) {  // soften the ridges, flip for GL
    let s = 0, n = 0;
    for (let b = -3; b <= 3; b++) for (let a = -3; a <= 3; a++) { const yy = y + b, xx = i + a; if (yy >= 0 && yy < h && xx >= 0 && xx < w) { s += raw[yy * w + xx]; n++; } }
    data[(h - 1 - y) * w + i] = s / n;
  }
  const t = g.createTexture(); g.bindTexture(g.TEXTURE_2D, t); g.pixelStorei(g.UNPACK_ALIGNMENT, 4);
  g.texImage2D(g.TEXTURE_2D, 0, g.LUMINANCE, w, h, 0, g.LUMINANCE, g.FLOAT, data);
  for (const k of [g.TEXTURE_MIN_FILTER, g.TEXTURE_MAG_FILTER]) g.texParameteri(g.TEXTURE_2D, k, g.LINEAR);
  for (const k of [g.TEXTURE_WRAP_S, g.TEXTURE_WRAP_T]) g.texParameteri(g.TEXTURE_2D, k, g.CLAMP_TO_EDGE);
  return words[id] = t;
}
const programs = {};
function program(scene) {
  if (programs[scene]) return programs[scene];
  const p = g.createProgram();
  for (const [type, text] of [[g.VERTEX_SHADER, 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'],
                              [g.FRAGMENT_SHADER, '#define S ' + scene + '\\n#define AA 4\\n' + source]]) {
    const o = g.createShader(type); g.shaderSource(o, text); g.compileShader(o); g.attachShader(p, o);
  }
  g.bindAttribLocation(p, 0, 'a'); g.linkProgram(p);
  return programs[scene] = p;
}
for (const c of document.querySelectorAll('canvas')) {
  const p = program(c.dataset.s), at = n => g.getUniformLocation(p, n);
  if (c.dataset.word) {
    const t = wordTexture(c.dataset.word, c.width / c.height);
    g.activeTexture(g.TEXTURE1); g.bindTexture(g.TEXTURE_2D, t); g.activeTexture(g.TEXTURE0); g.bindTexture(g.TEXTURE_2D, weekly);
  }
  g.useProgram(p); g.uniform1i(at('WORD'), 1); g.uniform1f(at('HOT'), c.dataset.hot ? 1 : 0); stage.width = c.width; stage.height = c.height; g.viewport(0, 0, c.width, c.height);
  g.vertexAttribPointer(0, 2, g.FLOAT, false, 0, 0);
  g.uniform2f(at('R'), c.width, c.height); g.uniform1f(at('T'), c.dataset.t * 2 * Math.PI);
  g.drawArrays(g.TRIANGLES, 0, 3);
  const x = c.getContext('2d');
  x.drawImage(stage, 0, 0);
  x.globalCompositeOperation = 'lighter';  // light bleeding off the brightest highlights
  for (const [blur, gain] of [[7, .34], [26, .3]]) { x.filter = `contrast(2.4) brightness(.62) blur(${blur}px) opacity(${gain})`; x.drawImage(stage, 0, 0); }
}
"""


def sculpture(scene, width, height, left=0, top=0, word=None, hot=False):
    return (f'<canvas data-s="{scene}" data-t="@T@" width="{width * SCALE}" height="{height * SCALE}" '
            f'style="left:{left}px;top:{top}px;width:{width}px;height:{height}px{";mix-blend-mode:screen" if word else ""}"'
            + (f' data-word="{word}"' if word else "") + (' data-hot="1"' if hot else "") + "></canvas>")


def by_week(levels, through):
    first = dt.date(through.year, 1, 1)
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    weeks = [0] * 54
    for day, level in levels.items():
        if day <= through:
            weeks[(day - start).days // 7] += level
    return [min(v, 16) for v in weeks[:53]]


def tiles(missed, trials, total, levels, through):
    def project(scene, name, line, stack):
        return f'<div class="tile panel">{sculpture(scene, 274, 196)}<div><h2>{name}</h2><p>{line}</p><small>{stack}</small></div></div>'

    kit = (("Languages", "Python, TypeScript, JavaScript, PowerShell, Bash"),
           ("ML and vision", "PyTorch, TensorFlow, scikit-learn, OpenCV, NumPy, pandas"),
           ("Security", "AST analysis, capability auditing, sandboxed runtimes"),
           ("Web", "React, Next.js, Node.js, REST, WebSockets, Git, CI"))
    repo = f"https://github.com/{USER}/"
    tag = "I build systems whose decisions can be followed, and whose failure modes stay visible."
    miss_line = "of 1,000 virtual assemblies missed a requirement."
    when = f"contributions in {through.year}, through {through.day} {through:%B}."
    # name: (width, height, frames, link, alt text, markup)
    return {
        "hero": (840, 400, FRAMES, None, f"Gokul A. {tag}",
                 f'<div class="hero panel">{sculpture(0, 840, 400)}{sculpture(6, 440, 150, 40, 48, "Gokul A")}<p>{tag}</p></div>'),
        "motionproof": (840, 250, FRAMES, repo + "MotionProof", f"MotionProof: {missed} {miss_line}",
                        f'<div class="flag panel">{sculpture(1, 420, 250, 420)}<div><h2>MotionProof</h2></div>{sculpture(6, 200, 98, 20, 50, missed, hot=True)}<div class="under">'
                        f'<p>{miss_line}</p><small>Python, MuJoCo, FastAPI, React</small></div></div>'),
        "offscript": (280, 330, FRAMES, repo + "Offscript", f"Offscript: {trials} trials, seven defenses, one key to protect.",
                      project(2, "Offscript", f"{trials} trials, seven defenses, one key to protect.", "Python, uv, local models")),
        "skillguard": (280, 330, FRAMES, repo + "skillguard-oss", "SkillGuard-OSS: checks what an agent skill claims against what it does.",
                       project(3, "SkillGuard-OSS", "Checks what an agent skill claims against what it does.", "Python, AST, bubblewrap")),
        "bastion": (280, 330, FRAMES, repo + "Bastion", "Bastion: stops unsafe Terraform and Kubernetes before it ships.",
                    project(4, "Bastion", "Stops unsafe Terraform and Kubernetes before it ships.", "Python, Checkov, FastAPI, React")),
        "contributions": (840, 270, FRAMES, None, f"{total:,} {when} Every bar is a week.",
                          f'<div class="weeks panel" data-weeks="{by_week(levels, through)}">{sculpture(5, 840, 270)}{sculpture(6, 190, 92, 24, 14, f"{total:,}")}<p>{when}<br>Every bar is a week.</p></div>'),
        "toolkit": (840, 140, 1, None, "Toolkit. " + " ".join(f"{h}: {t}." for h, t in kit),
                    '<div class="kit panel">' + "".join(f"<div><h2>{h}</h2>{t}</div>" for h, t in kit) + "</div>"),
        "github": (280, 56, 1, f"https://github.com/{USER}", "GitHub", '<div class="link panel">GitHub</div>'),
        "linkedin": (280, 56, 1, "https://www.linkedin.com/in/gokul-a-2726a4391/", "LinkedIn", '<div class="link panel">LinkedIn</div>'),
        "email": (280, 56, 1, "mailto:25f2008464@ds.study.iitm.ac.in", "Email", '<div class="link panel">Email</div>'),
    }


ROWS = (("hero",), ("motionproof",), ("offscript", "skillguard", "bastion"), ("contributions",), ("toolkit",),
        ("github", "linkedin", "email"))


# ---------- rendering ----------

def finished(shot):
    try:
        return shot.read_bytes()[-8:-4] == b"IEND"
    except OSError:  # not there yet, or Edge is still writing it
        return False


def screenshot(markup, height, work):
    work = Path(tempfile.mkdtemp(dir=work))
    page, shot = work / "page.html", work / "shot.png"
    page.write_text(markup, encoding="utf-8")
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--enable-gpu", "--ignore-gpu-blocklist", "--hide-scrollbars", "--no-first-run",
                             "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                             "--disable-background-networking", "--disable-component-update",
                             f"--user-data-dir={work / 'edge'}", f"--force-device-scale-factor={SCALE}",
                             "--default-background-color=00000000", "--allow-file-access-from-files",
                             f"--window-size=860,{height}", f"--screenshot={shot}", page.as_uri()],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Edge can idle for half a minute after writing the file, so take the image once its end marker is there.
    try:
        deadline = time.monotonic() + 90
        while not finished(shot):
            if time.monotonic() > deadline:
                raise TimeoutError("Edge did not produce a screenshot within 90 seconds")
            time.sleep(0.2)
        with Image.open(shot) as image:
            return image.convert("RGBA")
    finally:
        if edge.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(edge.pid)], capture_output=True)


def settle(frame, base):
    """Reuse the first frame's pixels wherever nothing visibly moved, so still artwork costs no bytes."""
    bands = ImageChops.difference(frame, base).split()
    change = bands[0]
    for band in bands[1:]:
        change = ImageChops.lighter(change, band)
    return Image.composite(frame, base, change.point(lambda v: 255 if v > 6 else 0))


PAGE_WIDTH, PAGE_HEIGHT = 860, 4000  # CSS pixels per screenshot


def shoot(cells, work):
    """Photograph (name, frame number, spec) cells of one height, packed side by side on one page."""
    body, spots, x, y, shelf = [], [], 0, 0, 0
    for name, n, (width, height, _, _, _, markup) in cells:
        if x + width > PAGE_WIDTH:
            x, y, shelf = 0, y + shelf, 0
        shelf = max(shelf, height)
        # Three tiles fill a row exactly; the gaps between them are part of the images.
        slot = next(row.index(name) for row in ROWS if name in row)
        inner = f"left:{slot * 10 / 3:.3f}px;width:273.333px" if width == 280 else ""
        body.append(f'<div class="frame" style="position:absolute;left:{x}px;top:{y}px;width:{width}px;height:{height}px;'
                    f'"><section style="{inner}">{markup.replace('@T@', f'{n / FRAMES:.5f}')}</section></div>')
        spots.append((name, x, y, width, height))
        x += width
    page = f'<!doctype html><meta charset="utf-8"><style>{CSS}</style><body>{"".join(body)}'
    if "<canvas" in page:
        weeks = re.search(r'data-weeks="([^"]+)"', page)
        page += (f'<script type="x" id="scene">{SCENE.read_text(encoding="utf-8")}</script>'
                 f'<script>{PAINT.replace("WEEKS", weeks[1] if weeks else "Array(53).fill(0)")}</script>')
    sheet = screenshot(page, y + shelf, work)
    return [(name, sheet.crop(tuple(v * SCALE for v in (x, y, x + w, y + h)))) for name, x, y, w, h in spots]


def pages(name, spec):
    width, height, count = spec[:3]
    size = (PAGE_WIDTH // width) * (PAGE_HEIGHT // height)
    cells = [(name, n, spec) for n in range(count)]
    return [cells[k:k + size] for k in range(0, count, size)]


def encode(name, frames):
    frames[1:] = [settle(frame, frames[0]) for frame in frames[1:]]
    options = dict(format="WEBP", quality=90 if len(frames) == 1 else 75 if name == "hero" else 80, method=4)
    if len(frames) > 1:
        options.update(save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0)
    frames[0].save(OUT / f"{name}.webp", **options)


def readme(specs):
    lines = ['<p align="center">']
    for n, row in enumerate(ROWS):
        parts = []
        for name in row:
            width, _, _, link, alt, _ = specs[name]
            version = hashlib.sha256((OUT / f"{name}.webp").read_bytes()).hexdigest()[:8]
            image = f'<img src="assets/profile/{name}.webp?v={version}" width="{width}" alt="{html.escape(alt)}" />'
            parts.append(f'<a href="{link}">{image}</a>' if link else image)
        # No spaces between tiles in a row, or the third one would wrap.
        lines.append("  " + "".join(parts) + ("<br />" if n < len(ROWS) - 1 else ""))
    return "\n".join(lines + ["</p>", ""])


def main():
    if EDGE is None:
        sys.exit("Microsoft Edge was not found.")
    year = int(sys.argv[1]) if len(sys.argv) > 1 else dt.date.today().year
    through = min(dt.date.today(), dt.date(year, 12, 31))
    total, levels = contributions(year)
    missed = int(quoted("MotionProof", r"1,?000 virtual assemblies.{0,120}?; (\d+) miss a requirement")[1])
    trials = quoted("Offscript", r"([\d,]+) trials in all")[1]
    specs = tiles(missed, trials, total, levels, through)
    OUT.mkdir(parents=True, exist_ok=True)
    # A tile is redrawn only when its own markup or this script changed.
    record = OUT / "sources.json"
    known = json.loads(record.read_text()) if record.exists() else {}
    script = (Path(__file__).read_bytes() + SCENE.read_bytes()).replace(b"\r\n", b"\n")
    sources = {name: hashlib.sha256(script + repr(spec).replace(ROOT.as_uri(), "").encode()).hexdigest()[:16]
               for name, spec in specs.items()}
    stale = [name for name in specs if known.get(name) != sources[name] or not (OUT / f"{name}.webp").exists()]
    still = [(name, 0, specs[name]) for name in stale if specs[name][2] == 1]
    batches = ([[still]] if still else []) + [pages(name, specs[name]) for name in stale if specs[name][2] > 1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work, ThreadPoolExecutor(2) as pool:
        shots = [[pool.submit(shoot, page, Path(work)) for page in batch] for batch in batches]
        while shots:
            frames = {}
            for shot in shots.pop(0):
                for name, image in shot.result():
                    frames.setdefault(name, []).append(image)
            for name, images in frames.items():
                encode(name, images)
                known[name] = sources[name]
                record.write_text(json.dumps({n: known[n] for n in specs if n in known}, indent=1) + "\n", newline="\n")
                print(f"{name + '.webp':<20}{(OUT / f'{name}.webp').stat().st_size / 1024:7.0f} KB", flush=True)
    (ROOT / "README.md").write_text(readme(specs), encoding="utf-8", newline="\n")
    print(f"{total:,} contributions through {through}; MotionProof {missed} of 1,000 missed; Offscript {trials} trials")


if __name__ == "__main__":
    main()
