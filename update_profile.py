"""Refresh the profile: pull live numbers, render the tiles, update README links.

    python update_profile.py          # contributions for the current year
    python update_profile.py 2026     # keep showing a finished year

Needs Windows (Georgia, Cambria, Segoe UI), Microsoft Edge and Pillow. Nothing is committed.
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
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent
ART = ROOT / "assets" / "sunlit"
OUT = ROOT / "assets" / "profile"
USER = "CapedCrusader77"
EDGE = next((p for p in (Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                         Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")) if p.exists()), None)
FRAMES, FRAME_MS, SCALE = 40, 100, 2
LOOP = FRAMES * FRAME_MS / 1000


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
body{width:860px;font:15px/1.45 "Segoe UI",sans-serif;color:#fff7e8}
.frame{position:relative;overflow:hidden}
.frame>*{position:absolute;top:0;left:0;width:100%;height:100%;border-radius:16px;overflow:hidden}
.frame *{animation-play-state:paused!important;animation-delay:calc(0s - var(--t) - var(--d,0s))!important}
h1,h2,h3,h4,.big{font-family:Georgia,serif}
.small{font-size:13.5px;opacity:.75;margin-top:12px}
.dark{background:#1c1a17;border:1px solid #3b352d}

.hero{background:url(ART/hero-bg.jpg) right center/cover;color:#1c1a17;padding:44px;display:flex;flex-direction:column;justify-content:space-between}
.hero h1{font-size:104px;line-height:1.15;letter-spacing:-.03em;white-space:nowrap;margin-top:-10px;width:max-content;
  padding-right:8px;color:transparent;background:linear-gradient(100deg,#1c1a17 40%,#f25436 50%,#1c1a17 60%) 100% 0/300% 100%;
  -webkit-background-clip:text;animation:sheen LOOPs linear infinite}
@keyframes sheen{from{background-position:100% 0}to{background-position:0 0}}
.hero p{font-size:23px;line-height:1.35;max-width:390px}

.flag{padding:0 30px;display:grid;grid-template-columns:1fr 400px;gap:28px;align-items:center}
.flag h2{font-size:22px;color:#ffd33d}
.result{display:flex;align-items:center;gap:14px;margin:8px 0 10px}
.count{flex:none;width:122px;font:700 72px/1 Cambria,serif;color:#f25436;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.big{font-size:18px;line-height:1.25;font-weight:700}
.flag .small{margin-top:6px}
.go{fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;margin-left:9px}

.tile{background:#fff7e8;color:#1c1a17}
.tile .art{display:block;width:100%;height:140px;object-fit:cover;object-position:50% 62%}
.tile .copy{padding:18px 20px}
.tile h3{font-size:22px;margin-bottom:6px}
.tile .copy p:not(.small){font-size:16px;line-height:1.4}
.coral{background:#f25436}.coral .small{opacity:1}
.key{animation:key LOOPs ease-in-out infinite}
@keyframes key{0%,100%{transform:translate(-3px,3px)}40%{transform:translate(9px,-4px)}46%{transform:translate(4px,-2px)}52%{transform:translate(9px,-4px)}}
.first{animation:hit LOOPs linear infinite}
@keyframes hit{0%,36%,62%,100%{fill:#1c1a17}42%,52%{fill:#ffd33d}}

.days{padding:26px 30px}
.days header{display:flex;align-items:flex-end;gap:16px;margin-bottom:18px}
.days b{font:700 64px/.8 Cambria,serif;color:#ffd33d}
.days header span{font-size:17px;line-height:1.3}
.days svg{display:block}.days text{fill:#cfc4b0;font:13px "Segoe UI",sans-serif}
.day{animation:sweep LOOPs linear infinite}
@keyframes sweep{0%,14%,100%{opacity:1}7%{opacity:.45}}

.kit{background:#ffd33d;color:#1c1a17;padding:26px 30px;display:grid;grid-template-columns:repeat(4,1fr);gap:22px;font-size:16px}
.kit h4{font-size:19px;margin-bottom:6px}
.link{background:#fff7e8;color:#1c1a17;font:700 19px Georgia,serif;display:flex;justify-content:center;align-items:center}
"""


RUN = 60  # MotionProof frames: hold the result, then replay the run


def run_frames(missed, page):
    """One markup per frame: the 1,000 assemblies are simulated column by column while the count climbs."""
    chosen = set(random.Random(7).sample(range(1000), missed))
    frames = []
    for n in range(RUN):
        done = 50 if n < 22 else min(50, (n - 22) * 50 / 33)
        count, out = 0, []
        for i in range(1000):
            col, row = i % 50, i // 50
            if col >= done:
                color = "#2e2a24"
            elif i in chosen:
                count += 1
                color = "#ffd33d" if done < 50 and col >= done - 2 else "#f25436"
            else:
                color = "#6b6052"
            out.append(f'<circle cx="{col * 8 + 4}" cy="{row * 8 + 4}" r="2.9" fill="{color}"/>')
        frames.append(page(count, "".join(out)))
    return frames


def gates():
    """Seven posts receding along a floor, with the key at the first one."""
    out = ['<path d="M0 112L274 58V140H0Z" fill="#d9432a"/>']
    for i in reversed(range(7)):
        x, base, tall = 84 + i * 26, 118 - i * 6.2, 92 - i * 7.5
        wide = 11 - i * .7
        out.append(f'<path d="M{x} {base}l{wide + 5} -3l18 16h-{wide + 2}z" fill="#8f2714" opacity=".45"/>'
                   f'<path d="M{x + wide} {base - tall}l5 -4v{tall}l-5 4z" fill="#4a4137"/>'
                   f'<path d="M{x} {base - tall}l5 -4h{wide}l-5 4z" fill="#6b6052"/>'
                   f'<rect x="{x}" y="{base - tall:.1f}" width="{wide:.1f}" height="{tall:.1f}" fill="#1c1a17"{" class='first'" if i == 0 else ""}/>')
    key = "M36 66a15 15 0 1 0 0 12h25v9h7v-9h5v-12zM22 66a6 6 0 1 1 0 12a6 6 0 1 1 0-12z"
    out.append(f'<g class="key"><ellipse cx="42" cy="117" rx="30" ry="4" fill="#8f2714" opacity=".5"/>'
               f'<path d="{key}" fill="#b07d0c" fill-rule="evenodd" transform="translate(2 4)"/><path d="{key}" fill="#ffd33d" fill-rule="evenodd"/></g>')
    return "".join(out)


ARROW = '<svg class="go" width="15" height="15" viewBox="0 0 15 15"><path d="M2 13L13 2M5 2h8v8"/></svg>'


def calendar(levels, through):
    first = dt.date(through.year, 1, 1)
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    weeks = (dt.date(through.year, 12, 31) - start).days // 7 + 1
    step, colors = 780 / weeks, ("#3b352d", "#7d4a2b", "#c0602f", "#f25436", "#ffd33d")
    out = []
    for month in range(1, 13):
        first_day = dt.date(through.year, month, 1)
        out.append(f'<text x="{(first_day - start).days // 7 * step:.1f}" y="12">{first_day:%b}</text>')
    for day, level in sorted(levels.items()):
        week, weekday = divmod((day - start).days, 7)
        # Days still to come stay as faint outlines so the grid always shows the full year.
        paint = f'fill="{colors[level]}" class="day" style="--d:-{week / weeks * LOOP * .86:.2f}s"' \
            if day <= through else 'fill="none" stroke="#3b352d"'
        out.append(f'<rect x="{week * step:.1f}" y="{22 + weekday * step:.1f}" width="{step - 3:.1f}" height="{step - 3:.1f}" rx="2.5" {paint}/>')
    return "".join(out)


def tiles(missed, trials, total, levels, through):
    def project(art, name, line, stack, extra=""):
        return f'<div class="tile {extra}">{art}<div class="copy"><h3>{name}{ARROW}</h3><p>{line}</p><p class="small">{stack}</p></div></div>'

    def picture(name):
        return f'<img class="art" src="{(ART / name).as_uri()}">'

    kit = (("Languages", "Python, TypeScript, JavaScript, PowerShell, Bash"),
           ("ML and vision", "PyTorch, TensorFlow, scikit-learn, OpenCV, NumPy, pandas"),
           ("Security", "AST analysis, capability auditing, sandboxed runtimes"),
           ("Web", "React, Next.js, Node.js, REST, WebSockets, Git, CI"))
    repo = f"https://github.com/{USER}/"
    miss_line = f"{missed} of 1,000 virtual assemblies missed a requirement."
    
    def flagship(count, field):
        return (f'<div class="flag dark"><div><h2>MotionProof{ARROW}</h2><div class="result"><p class="count">{count}</p>'
                '<p class="big">of 1,000 virtual assemblies missed a requirement.</p></div>'
                '<p>Simulates copies drawn from a tolerance spec, then names the tolerance to blame.</p>'
                f'<p class="small">Python, MuJoCo, FastAPI, React</p></div><svg width="400" height="160">{field}</svg></div>')

    # name: (width, height, frames, link, alt text, markup or one markup per frame)
    return {
        "hero": (840, 400, FRAMES, None, "Gokul A. I build systems whose decisions can be followed, and whose failure modes stay visible.",
                 '<div class="hero"><h1>Gokul A</h1><p>I build systems whose decisions can be followed, and whose failure modes stay visible.</p></div>'),
        "motionproof": (840, 220, RUN, repo + "MotionProof", f"MotionProof: {miss_line}", run_frames(missed, flagship)),
        "offscript": (280, 292, FRAMES, repo + "Offscript", f"Offscript: {trials} trials, seven defenses, one key to protect.",
                      project(f'<svg width="274" height="140" style="display:block">{gates()}</svg>', "Offscript",
                              f"{trials} trials, seven defenses, one key to protect.", "Python, uv, local models", "coral")),
        "skillguard": (280, 292, 1, repo + "skillguard-oss", "SkillGuard-OSS: checks what an agent skill claims against what it does.",
                       project(picture("skillguard-bg.jpg"), "SkillGuard-OSS",
                               "Checks what an agent skill claims against what it does.", "Python, AST, bubblewrap")),
        "bastion": (280, 292, 1, repo + "Bastion", "Bastion: stops unsafe Terraform and Kubernetes before it ships.",
                    project(picture("siege-bg.jpg"), "Bastion",
                            "Stops unsafe Terraform and Kubernetes before it ships.", "Python, Checkov, FastAPI, React")),
        "contributions": (840, 246, FRAMES, None, f"{total:,} GitHub contributions in {through.year}, through {through.day} {through:%B}",
                          f'<div class="days dark"><header><b>{total:,}</b><span>contributions in {through.year},<br>through {through.day} {through:%B}</span></header>'
                          f'<svg width="780" height="126">{calendar(levels, through)}</svg></div>'),
        "toolkit": (840, 158, 1, None, "Toolkit. " + " ".join(f"{h}: {t}." for h, t in kit),
                    '<div class="kit">' + "".join(f"<div><h4>{h}</h4>{t}</div>" for h, t in kit) + "</div>"),
        "github": (280, 60, 1, f"https://github.com/{USER}", "GitHub", f'<div class="link">GitHub{ARROW}</div>'),
        "linkedin": (280, 60, 1, "https://www.linkedin.com/in/gokul-a-2726a4391/", "LinkedIn", f'<div class="link">LinkedIn{ARROW}</div>'),
        "email": (280, 60, 1, "mailto:25f2008464@ds.study.iitm.ac.in", "Email", f'<div class="link">Email{ARROW}</div>'),
    }


ROWS = (("hero",), ("motionproof",), ("offscript", "skillguard", "bastion"), ("contributions",), ("toolkit",),
        ("github", "linkedin", "email"))


# ---------- rendering ----------

def screenshot(markup, height, work):
    page, shot = work / "page.html", work / "shot.png"
    page.write_text(markup, encoding="utf-8")
    shot.unlink(missing_ok=True)
    subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                    f"--user-data-dir={work / 'edge'}", f"--force-device-scale-factor={SCALE}",
                    "--default-background-color=00000000", "--allow-file-access-from-files",
                    f"--window-size=860,{height}", f"--screenshot={shot}", page.as_uri()],
                   check=True, capture_output=True, timeout=180)
    with Image.open(shot) as image:
        return image.convert("RGBA")


def settle(frame, base):
    """Reuse the first frame's pixels wherever nothing visibly moved, so still artwork costs no bytes."""
    bands = ImageChops.difference(frame, base).split()
    change = bands[0]
    for band in bands[1:]:
        change = ImageChops.lighter(change, band)
    return Image.composite(frame, base, change.point(lambda v: 255 if v > 6 else 0))


def render(name, spec, work):
    width, height, count, _, _, markup = spec
    # Three tiles fill a row exactly; the gaps between them are part of the images.
    inset = ""
    if width == 280:
        slot = next(row.index(name) for row in ROWS if name in row)
        inset = f'<style>.frame>*{{left:{slot * 10 / 3:.3f}px;width:273.333px}}</style>'
    css = CSS.replace("LOOPs", f"{LOOP}s").replace("ART", ART.as_uri())
    frames, batch = [], 10
    for begin in range(0, count, batch):
        steps = range(begin, min(begin + batch, count))
        body = "".join(f'<div class="frame" style="width:{width}px;height:{height}px;--t:{i * FRAME_MS / 1000}s">{markup if isinstance(markup, str) else markup[i]}</div>' for i in steps)
        strip = screenshot(f'<!doctype html><meta charset="utf-8"><style>{css}</style>{inset}<body>{body}', height * len(steps), work)
        for k in range(len(steps)):
            frames.append(strip.crop((0, k * height * SCALE, width * SCALE, (k + 1) * height * SCALE)))
    frames[1:] = [settle(frame, frames[0]) for frame in frames[1:]]
    photo = name == "hero"
    options = dict(format="WEBP", quality=82 if photo else 90, method=4)
    if count > 1:
        options.update(save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0,
                       minimize_size=True, allow_mixed=not photo)  # lossless frames only pay off on flat art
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
    script = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    sources = {name: hashlib.sha256(script + repr(spec).replace(ROOT.as_uri(), "").encode()).hexdigest()[:16]
               for name, spec in specs.items()}
    stale = [name for name in specs if known.get(name) != sources[name] or not (OUT / f"{name}.webp").exists()]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work, ProcessPoolExecutor(4) as pool:
        jobs = {}
        for name in stale:
            folder = Path(work) / name  # each tile gets its own browser profile
            folder.mkdir()
            jobs[name] = pool.submit(render, name, specs[name], folder)
        for name, job in jobs.items():
            job.result()
            print(f"{name + '.webp':<20}{(OUT / f'{name}.webp').stat().st_size / 1024:7.0f} KB")
    record.write_text(json.dumps(sources, indent=1) + "\n", newline="\n")
    (ROOT / "README.md").write_text(readme(specs), encoding="utf-8", newline="\n")
    print(f"{total:,} contributions through {through}; MotionProof {missed} of 1,000 missed; Offscript {trials} trials")


if __name__ == "__main__":
    main()
