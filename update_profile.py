"""Render the profile tiles and the README.

    python update_profile.py                        # every tile except contributions; rewrites README.md
    python update_profile.py --contributions live   # only the contributions tiles, into the folder "live"

GitHub runs the second form daily (.github/workflows/contributions.yml) and publishes the result on the
"live" branch, which the README links to. That keeps daily images out of this branch's history.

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
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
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
.frame>section{position:absolute;top:0;left:0;width:100%;height:100%}
.frame>section>*{position:absolute;inset:0;border-radius:16px;overflow:hidden}
.frame *{animation-play-state:paused!important;animation-delay:calc(0s - var(--t) - var(--d,0s))!important}
h1,h2,h3,h4,.big{font-family:Georgia,serif}
.small{font-size:13.5px;opacity:.75;margin-top:12px}
.dark{background:#1c1a17;border:1px solid #3b352d}

.hero{background:url(ART/hero-bg.jpg) right center/cover;color:#1c1a17;padding:44px;display:flex;flex-direction:column;justify-content:space-between}
.hero h1{font-size:104px;line-height:1.15;letter-spacing:-.03em;white-space:nowrap;margin-top:-10px;width:max-content;
  padding-right:8px;color:transparent;background:linear-gradient(100deg,#1c1a17 40%,#f25436 50%,#1c1a17 60%) 100% 0/300% 100%;
  -webkit-background-clip:text;animation:sheen LOOPs linear infinite}
/* The name and the camera take turns, which keeps each frame of the image small. */
@keyframes sheen{0%{background-position:100% 0}48%,100%{background-position:0 0}}
.hero p{font-size:23px;line-height:1.35;max-width:390px}

.hero svg{position:absolute;left:0;top:0}
.look{animation:look LOOPs ease-in-out infinite}
@keyframes look{0%,50%,100%{transform:translate(0,0)}58%,66%{transform:translate(-13px,5px)}74%,82%{transform:translate(12px,-6px)}90%,94%{transform:translate(4px,9px)}}
.lid{transform-origin:607px 221px;animation:lid LOOPs linear infinite}
@keyframes lid{0%,67%,73%,100%{transform:scaleY(0)}69%,71%{transform:scaleY(1)}}

.flag h2{position:absolute;left:30px;top:22px;font-size:22px;color:#ffd33d}
.flag b{position:absolute;left:28px;top:46px;width:130px;font:700 74px/1 Cambria,serif;color:#f25436;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.flag .big{position:absolute;left:160px;top:60px;width:250px;font-size:18px;line-height:1.3;font-weight:700}
.flag .note{position:absolute;right:30px;top:24px;width:236px;font-size:14.5px;line-height:1.4;color:#d8cfbd}
.flag svg.field{position:absolute;left:30px;bottom:12px}
.go{fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round;margin-left:9px}

.tile{background:#f25436;color:#1c1a17}
.tile.sun{background:#ffd33d}.tile.leaf{background:#3f7d4e;color:#fff7e8}
.tile>svg{display:block}
.tile .copy{padding:14px 20px}
.tile h3{font-size:22px;margin-bottom:5px}
.tile .copy p:not(.small){font-size:16px;line-height:1.38}
.tile .small{opacity:1;margin-top:9px}
.key{transform-origin:44px 92px;animation:key LOOPs infinite}
@keyframes key{0%,6%{transform:translate(3px,4px) rotate(0);animation-timing-function:cubic-bezier(.6,-.5,1,.7)}
  24%{transform:translate(27px,-2px) scaleX(1);animation-timing-function:ease-out}27%{transform:translate(27px,-2px) scaleX(.82)}
  46%{transform:translate(-6px,-26px) rotate(-200deg)}60%{transform:translate(-8px,10px) rotate(-360deg)}66%{transform:translate(-6px,2px) rotate(-360deg)}74%,100%{transform:translate(3px,4px) rotate(-360deg)}}
.post{transform-box:fill-box;transform-origin:50% 100%;animation:post LOOPs infinite}
@keyframes post{0%,24%,58%,100%{transform:none}28%{transform:rotate(9deg)}34%{transform:rotate(-6deg)}41%{transform:rotate(4deg)}49%{transform:rotate(-2deg)}}
.first{animation:hit LOOPs steps(1) infinite}
@keyframes hit{0%{fill:#1c1a17}24%{fill:#ffd33d}42%{fill:#1c1a17}}
.zap{animation:zap LOOPs steps(1) infinite}
@keyframes zap{0%{opacity:0}24%{opacity:1}36%{opacity:0}}
.belt{animation:belt LOOPs linear infinite}
@keyframes belt{0%{transform:translateX(-70px)}100%{transform:translateX(290px)}}
.bad{animation:bad LOOPs linear infinite}
@keyframes bad{0%{transform:translateX(-70px)}57.2%{transform:translateX(136px)}66%{transform:translate(172px,-46px) rotate(60deg)}76%{transform:translate(206px,-66px) rotate(150deg)}92%,100%{transform:translate(262px,-190px) rotate(300deg)}}
.stamp{animation:stamp LOOPs steps(1) infinite}
@keyframes stamp{0%{opacity:0}53%{opacity:1}}
.beam{animation:beam 1.3333s linear infinite}
@keyframes beam{0%,100%{opacity:.25}50%{opacity:.9}}
.good{animation:good LOOPs infinite}
@keyframes good{0%{transform:translateX(-60px)}14%{transform:translateX(40px)}27%{transform:translateX(182px);opacity:1}36%,100%{transform:translate(182px,-9px) scale(.62);opacity:0}}
.evil{animation:evil LOOPs infinite}
@keyframes evil{0%,38%{transform:translateX(-60px);animation-timing-function:cubic-bezier(.5,0,1,.8)}57%{transform:translateX(94px)}59%{transform:translateX(94px) scaleX(.86)}
  72%{transform:translate(40px,-34px) rotate(-190deg)}82%{transform:translate(4px,0) rotate(-360deg)}100%{transform:translate(-80px,0) rotate(-540deg)}}
.gate{animation:gate LOOPs infinite}
@keyframes gate{0%,40%{transform:translateY(-62px)}48%{transform:translateY(-62px);animation-timing-function:cubic-bezier(.7,0,1,.6)}55%{transform:none}58%{transform:translateY(-9px)}61%,88%{transform:none}97%,100%{transform:translateY(-62px)}}
.flagpole{animation:wave LOOPs ease-in-out infinite;transform-origin:206px 18px}
@keyframes wave{0%,50%,100%{transform:skewY(0)}25%,75%{transform:skewY(12deg)}}

.days{padding:26px 30px}
.days header{display:flex;align-items:flex-end;gap:16px;margin-bottom:18px}
.days b{font:700 64px/.8 Cambria,serif;color:#ffd33d}
.days header span{font-size:17px;line-height:1.3}
.days svg{display:block}.days text{fill:#cfc4b0;font:13px "Segoe UI",sans-serif}
.day{transform-box:fill-box;transform-origin:50% 50%;animation:sweep LOOPs linear infinite}
@keyframes sweep{0%,14%,100%{transform:none}5%{transform:translateY(-5px) scale(1.18)}10%{transform:translateY(1px) scale(.96)}}

.kit{background:#ffd33d;color:#1c1a17;padding:26px 30px;display:grid;grid-template-columns:repeat(4,1fr);gap:22px;font-size:16px}
.kit h4{font-size:19px;margin-bottom:6px}

.phone.hero{background:#fff3dd;padding:26px 24px;justify-content:flex-start}
.phone.hero::before{content:"";position:absolute;left:0;right:0;bottom:0;height:270px;background:url(ART/hero-bg.jpg) -410px 0/810px 270px;
  -webkit-mask-image:linear-gradient(transparent,#000 34%)}
.phone.hero h1{position:relative;font-size:78px;margin-top:-8px}
.phone.hero p{position:relative;font-size:21px;line-height:1.32;margin-top:6px}
.phone.flag h2{left:22px;top:20px;font-size:25px}
.phone.flag b{left:20px;top:56px;width:150px;font-size:86px}
.phone.flag .big{left:22px;top:142px;width:310px;font-size:19px;line-height:1.25}
.phone.flag .note{left:22px;right:20px;top:auto;bottom:18px;width:auto;font-size:16px;line-height:1.35}
.phone.flag svg.field{left:18px;bottom:92px}
.phone.days{padding:24px 18px}
.phone.days header{margin-bottom:20px}
.phone.days header span{font-size:18px}
.phone.days text{font-size:14.5px}
.phone.kit{grid-template-columns:1fr 1fr;gap:20px 18px;padding:24px 22px;font-size:17px;line-height:1.38}
.phone.kit h4{font-size:20px}
.link{background:#fff7e8;color:#1c1a17;font:700 19px Georgia,serif;display:flex;justify-content:center;align-items:center}
"""


RUN = 60  # MotionProof frames: hold the result, then replay the run


def run_frames(missed, page, phone=False):
    """Replay the published run: every dot is one of its 1,000 assemblies, falling onto its measured column."""
    dots = json.loads((ROOT / "profile_dots.json").read_text())
    if sum(kind > 0 for *_, kind in dots) != missed or len(dots) != 1000:
        sys.exit("profile_dots.json no longer matches MotionProof's published run; read its chart again.")
    if phone:  # neighbouring columns share a stack so the dots stay visible; the 2 mm limit stays between stacks
        stacks = {}
        for col, _, kind in sorted(dots, key=lambda dot: (dot[1], dot[0])):
            stacks.setdefault((col + 1) // 2, []).append(kind)
        dots = [(col, row, kind) for col, stack in stacks.items() for row, kind in enumerate(stack)]
        wide, floor, pitch, radius, limit, sky = 324, 186, 4.74, 2.05, 48.5, "M0 18H324V190H0Z"
    else:
        wide, floor, pitch, radius, limit, sky = 780, 136, 5.75, 2.5, 96.5, "M400 10H780V140H0V36H400Z"
    frames = []
    for n in range(RUN):
        t = 1 if n < 20 else (n - 20) / 34 * .93
        landed, out = 0, []
        for col, row, kind in dots:
            fall = (t - (col * 37 + row * 61) % 100 / 100 * .62) / .31
            if fall <= 0:
                continue
            rest, fall = floor - radius - 1 - row * pitch, min(1, fall)
            y = -6 + (rest + 6) * fall * fall
            landed += fall == 1 and kind > 0
            color = "#f25436" if kind else "#ffd33d"
            out.append(f'<circle cx="{radius + 1 + col * pitch:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}"/>')
        x = radius + 1 + limit * pitch
        clip = "sky-phone" if phone else "sky"
        field = f'<clipPath id="{clip}"><path d="{sky}"/></clipPath><g clip-path="url(#{clip})">{"".join(out)}</g>'
        field += (f'<path d="M0 {floor}H{wide}" stroke="#6b6052"/><path d="M{x:.1f} {0 if phone else 16}V{floor}" stroke="#fff7e8" stroke-width="2"/>'
                   f'<text x="{x + (7 if phone else 8):.1f}" y="{13 if phone else 26}" fill="#fff7e8" font-family="Segoe UI" font-size="{16 if phone else 14}" font-weight="600">2 mm limit</text>')
        frames.append(page(landed, f'<svg class="field" width="{wide}" height="{floor + 4}">{field}</svg>'))
    return frames


def lens(cx=607, cy=221, size=1.0):
    """The camera on the desk looks around and blinks."""
    return (f'<svg width="840" height="445"><g transform="translate({cx - 607 * size:.2f} {cy - 221 * size:.2f}) scale({size:.3f})">'
            '<clipPath id="glass"><circle cx="607" cy="221" r="33"/></clipPath><circle cx="607" cy="221" r="34" fill="#12100e"/>'
            '<g clip-path="url(#glass)"><g class="look"><circle cx="607" cy="221" r="22" fill="#f25436"/><circle cx="607" cy="221" r="22" fill="none" stroke="#a5321b" stroke-width="3"/>'
            '<circle cx="607" cy="221" r="12" fill="#12100e"/><circle cx="599" cy="212" r="5" fill="#fff7e8"/><circle cx="614" cy="228" r="2.4" fill="#fff7e8"/></g>'
            '<rect class="lid" x="572" y="186" width="70" height="70" fill="#2a2622"/></g></g></svg>')


def gates():
    """The key charges the first of seven posts and gets thrown back."""
    out = ['<path d="M0 134L274 80V170H0Z" fill="#d9432a"/>']
    for i in reversed(range(7)):
        x, base, tall, wide = 100 + i * 24, 140 - i * 6, 112 - i * 9, 13 - i * .8
        delay = f"--d:{-i * .06:.2f}s"
        out.append(f'<path d="M{x} {base}l{wide + 5} -3l20 18h-{wide + 2}z" fill="#8f2714" opacity=".45"/><g class="post" style="{delay}">'
                   f'<path d="M{x + wide} {base - tall}l5 -4v{tall}l-5 4z" fill="#4a4137"/><path d="M{x} {base - tall}l5 -4h{wide}l-5 4z" fill="#6b6052"/>'
                   f'<rect x="{x}" y="{base - tall:.1f}" width="{wide:.1f}" height="{tall:.1f}" fill="#1c1a17"{" class='first'" if i == 0 else ""}/></g>')
    key = "M36 86a15 15 0 1 0 0 12h25v9h7v-9h5v-12zM22 86a6 6 0 1 1 0 12a6 6 0 1 1 0-12z"
    out.append(f'<g class="zap" stroke="#fff7e8" stroke-width="4" stroke-linecap="round"><path d="M92 74l-10-16M82 82l-18-8M84 112l-16 10M94 118l-6 16"/></g>'
               f'<g class="key"><path d="{key}" fill="#b07d0c" fill-rule="evenodd" transform="translate(2 4)"/><path d="{key}" fill="#ffd33d" fill-rule="evenodd"/></g>')
    return f'<svg width="274" height="170">{"".join(out)}</svg>'


def scanner():
    """Pages ride through the scanner; the one that lied is stamped and thrown out."""
    def sheet(kind, delay, mark):
        lines = "".join(f'<rect x="8" y="{y}" width="{w}" height="4" rx="2" fill="{c}"/>' for y, w, c in ((10, 26, "#1c1a17"), (19, 32, "#cbbfa8"), (28, 22, "#cbbfa8"), (37, 29, "#cbbfa8")))
        return (f'<g class="{kind}" style="--d:{delay}s"><g transform="translate(0 66)"><rect x="3" y="4" width="48" height="58" rx="4" fill="#1c1a17" opacity=".18"/>'
                f'<rect width="48" height="58" rx="4" fill="#fff7e8"/>{lines}<g class="stamp" style="--d:{delay}s">{mark}</g></g></g>')
    tick = '<circle cx="36" cy="46" r="11" fill="#3f7d4e"/><path d="M31 46l4 4l7-8" fill="none" stroke="#fff7e8" stroke-width="3" stroke-linecap="round"/>'
    cross = '<circle cx="24" cy="30" r="19" fill="#f25436"/><path d="M16 22l16 16M32 22l-16 16" stroke="#fff7e8" stroke-width="5" stroke-linecap="round"/>'
    rollers = "".join(f'<circle cx="{x}" cy="136" r="7" fill="#4a4137"/><circle cx="{x}" cy="136" r="2.5" fill="#ffd33d"/>' for x in range(12, 280, 25))
    third = LOOP / 3
    return ('<svg width="274" height="170"><path d="M0 146H274V170H0Z" fill="#e5b51e"/><path d="M120 34h46v92h-46z" fill="#1c1a17"/>'
            + sheet("belt", 0, tick) + sheet("belt", round(third, 3), tick) + sheet("bad", round(third * 2, 3), cross) +
            f'<rect x="0" y="126" width="274" height="20" fill="#1c1a17"/>{rollers}'
            '<path d="M126 126L132 50H154L160 126Z" fill="#fff7e8" class="beam" opacity=".5"/><path d="M108 24h70a8 8 0 0 1 8 8v24h-86V32a8 8 0 0 1 8-8z" fill="#1c1a17"/>'
            '<rect x="112" y="34" width="38" height="9" rx="4.5" fill="#fff7e8"/><circle cx="168" cy="38.500" r="6" fill="#f25436" class="beam"/></svg>')


def fortress():
    """Safe cargo rolls in; the gate slams on the crate that is not."""
    def crate(kind, body, trim, mark):
        return (f'<g class="{kind}" style="transform-box:fill-box;transform-origin:50% 50%"><rect x="0" y="102" width="40" height="40" rx="4" fill="{body}"/>'
                f'<rect x="4.500" y="106.500" width="31" height="31" rx="2" fill="none" stroke="{trim}" stroke-width="3"/>{mark}</g>')
    safe = '<path d="M12 122l6 6l11-12" fill="none" stroke="#1c1a17" stroke-width="4.500" stroke-linecap="round"/>'
    danger = '<path d="M20 112v12" stroke="#fff7e8" stroke-width="5" stroke-linecap="round"/><circle cx="20" cy="132" r="3" fill="#fff7e8"/>'
    teeth = "".join(f'<rect x="{x}" y="30" width="16" height="16" fill="#fff7e8"/>' for x in range(142, 262, 26))
    bricks = "".join(f'<path d="M{x} {y}h15" stroke="#d9c9a6" stroke-width="3" stroke-linecap="round"/>' for x, y in ((152, 62), (176, 72), (236, 64), (246, 88), (148, 92), (247, 116), (148, 122)))
    bars = "".join(f'<path d="M{x} 74V140" stroke="#1c1a17" stroke-width="5"/>' for x in range(174, 236, 12))
    return ('<svg width="274" height="170"><circle cx="52" cy="40" r="20" fill="#ffd33d"/><path d="M0 142H274V170H0Z" fill="#2c5a38"/>'
            f'<path d="M206 30V6" stroke="#1c1a17" stroke-width="3"/><path class="flagpole" d="M207 7l26 7l-26 8z" fill="#f25436"/>{teeth}<rect x="142" y="44" width="120" height="98" fill="#fff7e8"/>{bricks}'
            '<clipPath id="arch"><path d="M168 142V100a34 34 0 0 1 68 0V142Z"/></clipPath><path d="M168 142V100a34 34 0 0 1 68 0V142Z" fill="#1c1a17"/>'
            f'<g clip-path="url(#arch)"><rect x="168" y="60" width="68" height="82" fill="#5b5246"/></g>{crate("good", "#ffd33d", "#1c1a17", safe)}'
            f'<path d="M236 142V100a34 34 0 0 0 -4 -16V44H274V142Z" fill="none"/><g clip-path="url(#arch)"><g class="gate">{bars}<path d="M168 92H236M168 116H236" stroke="#1c1a17" stroke-width="5"/></g></g>'
            f'{crate("evil", "#f25436", "#a5321b", danger)}</svg>')


ARROW = '<svg class="go" width="15" height="15" viewBox="0 0 15 15"><path d="M2 13L13 2M5 2h8v8"/></svg>'


def calendar(levels, through, phone=False):
    first = dt.date(through.year, 1, 1)
    start = first - dt.timedelta(days=(first.weekday() + 1) % 7)
    weeks = (dt.date(through.year, 12, 31) - start).days // 7 + 1
    half = (dt.date(through.year, 7, 1) - start).days // 7
    step = 324 / (weeks - half) if phone else 780 / weeks
    colors = ("#3b352d", "#7d4a2b", "#c0602f", "#f25436", "#ffd33d")
    out = []

    def place(day):  # phones show the year as two half-year rows
        week = (day - start).days // 7
        return ((week - half * (week >= half)) * step, (week >= half) * (7 * step + 38)) if phone else (week * step, 0)

    for month in range(1, 13):
        first_day = dt.date(through.year, month, 1)
        out.append(f'<text x="{place(first_day)[0]:.1f}" y="{place(first_day)[1] + 12:.1f}">{first_day:%b}</text>')
    for day, level in sorted(levels.items()):
        week, weekday = divmod((day - start).days, 7)
        # Days still to come stay as faint outlines so the grid always shows the full year.
        paint = f'fill="{colors[level]}" class="day" style="--d:-{week / weeks * LOOP * .86:.2f}s"' \
            if day <= through else 'fill="none" stroke="#3b352d"'
        x, y = place(day)
        out.append(f'<rect x="{x:.1f}" y="{y + 22 + weekday * step:.1f}" width="{step - 3:.1f}" height="{step - 3:.1f}" rx="2.5" {paint}/>')
    return "".join(out)


def contribution_tiles(total, levels, through):
    noun = "contribution" if total == 1 else "contributions"
    head = f'<header><b>{total:,}</b><span>{noun} in {through.year},<br>through {through.day} {through:%B}</span></header>'
    return {
        "contributions": (840, 246, FRAMES, None, "", f'<div class="days dark">{head}<svg width="780" height="126">{calendar(levels, through)}</svg></div>'),
        "contributions" + PHONE: (360, 350, FRAMES, None, "", f'<div class="phone days dark">{head}<svg width="324" height="236">{calendar(levels, through, phone=True)}</svg></div>'),
    }


def tiles(missed, trials):
    def project(art, name, line, stack, extra=""):
        return f'<div class="tile {extra}">{art}<div class="copy"><h3>{name}{ARROW}</h3><p>{line}</p><p class="small">{stack}</p></div></div>'

    kit = (("Languages", "Python, TypeScript, JavaScript, PowerShell, Bash"),
           ("ML and vision", "PyTorch, TensorFlow, scikit-learn, OpenCV, NumPy, pandas"),
           ("Security", "AST analysis, capability auditing, sandboxed runtimes"),
           ("Web", "React, Next.js, Node.js, REST, WebSockets, Git, CI"))
    repo = f"https://github.com/{USER}/"
    miss_line = f"{missed} of 1,000 virtual assemblies missed a requirement."
    
    def flagship(count, field, phone=False):
        return (f'<div class="{"phone " if phone else ""}flag dark"><h2>MotionProof{ARROW}</h2><b>{count}</b><p class="big">of 1,000 virtual assemblies missed a requirement.</p>'
                f'<p class="note">Each dot is one simulated copy of a robot joint, built slightly off.{"" if phone else " Python, MuJoCo, FastAPI, React."}</p>{field}</div>')

    tag = "I build systems whose decisions can be followed, and whose failure modes stay visible."
    skills = "".join(f"<div><h4>{h}</h4>{t}</div>" for h, t in kit)
    # name: (width, height, frames, link, alt text, markup or one markup per frame)
    specs = {
        "hero": (840, 400, FRAMES, None, "Gokul A. I build systems whose decisions can be followed, and whose failure modes stay visible.",
                 f'<div class="hero">{lens()}<h1>Gokul A</h1><p>I build systems whose decisions can be followed, and whose failure modes stay visible.</p></div>'),
        "motionproof": (840, 230, RUN, repo + "MotionProof", f"MotionProof: {miss_line}", run_frames(missed, flagship)),
        "offscript": (280, 322, FRAMES, repo + "Offscript", f"Offscript: {trials} trials, seven defenses, one key to protect.",
                      project(gates(), "Offscript",
                              f"{trials} trials, seven defenses, one key to protect.", "Python, uv, local models", "coral")),
        "skillguard": (280, 322, FRAMES, repo + "skillguard-oss", "SkillGuard-OSS: checks what an agent skill claims against what it does.",
                       project(scanner(), "SkillGuard-OSS",
                               "Checks what an agent skill claims against what it does.", "Python, AST, bubblewrap", "sun")),
        "bastion": (280, 322, FRAMES, repo + "Bastion", "Bastion: stops unsafe Terraform and Kubernetes before it ships.",
                    project(fortress(), "Bastion",
                            "Stops unsafe Terraform and Kubernetes before it ships.", "Python, Checkov, FastAPI, React", "leaf")),
        "toolkit": (840, 158, 1, None, "Toolkit. " + " ".join(f"{h}: {t}." for h, t in kit),
                    '<div class="kit">' + "".join(f"<div><h4>{h}</h4>{t}</div>" for h, t in kit) + "</div>"),
        "github": (280, 60, 1, f"https://github.com/{USER}", "GitHub", f'<div class="link">GitHub{ARROW}</div>'),
        "linkedin": (280, 60, 1, "https://www.linkedin.com/in/gokul-a-2726a4391/", "LinkedIn", f'<div class="link">LinkedIn{ARROW}</div>'),
        "email": (280, 60, 1, "mailto:25f2008464@ds.study.iitm.ac.in", "Email", f'<div class="link">Email{ARROW}</div>'),
    }
    # Taller versions of the wide tiles, shown by the README on narrow screens.
    phones = {
        "hero": (445, f'<div class="phone hero">{lens(242.700, 324.200, .675)}<h1>Gokul A</h1><p>{tag}</p></div>'),
        "motionproof": (472, run_frames(missed, lambda count, field: flagship(count, field, phone=True), phone=True)),
        "toolkit": (324, f'<div class="phone kit">{skills}</div>'),
    }
    for name, (height, markup) in phones.items():
        _, _, count, link, alt, _ = specs[name]
        specs[name + PHONE] = (360, height, count, link, alt, markup)
    return specs


PHONE = "-phone"
LIVE = f"https://raw.githubusercontent.com/{USER}/{USER}/live"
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
    edge = subprocess.Popen([str(EDGE), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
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


# Where the photo tiles really move, in CSS pixels: the name, then the camera lens.
MOVING = {"hero": ((36, 20, 480, 150), (570, 184, 644, 258)),
          "hero-phone": ((16, 20, 350, 100), (216, 298, 270, 351))}


def settle(name, frame, base):
    """Reuse the first frame's pixels wherever nothing visibly moved, so still artwork costs no bytes."""
    bands = ImageChops.difference(frame, base).split()
    change = bands[0]
    for band in bands[1:]:
        change = ImageChops.lighter(change, band)
    change = change.point(lambda v: 255 if v > 6 else 0)
    if name in MOVING:  # one stray pixel elsewhere would make the encoder store the whole photo again
        allowed = Image.new("L", change.size)
        for box in MOVING[name]:
            allowed.paste(255, tuple(v * SCALE for v in box))
        change = ImageChops.multiply(change, allowed)
    return Image.composite(frame, base, change)


PAGE_WIDTH, PAGE_HEIGHT = 860, 4000  # CSS pixels per screenshot


def shoot(cells, work):
    """Photograph (name, frame number, spec) cells of one height, packed side by side on one page."""
    css = CSS.replace("LOOPs", f"{LOOP}s").replace("ART", ART.as_uri())
    body, spots, x, y, shelf = [], [], 0, 0, 0
    for name, n, (width, height, _, _, _, markup) in cells:
        if x + width > PAGE_WIDTH:
            x, y, shelf = 0, y + shelf, 0
        shelf = max(shelf, height)
        # Three tiles fill a row exactly; the gaps between them are part of the images.
        slot = next(row.index(name.removesuffix(PHONE)) for row in ROWS if name.removesuffix(PHONE) in row)
        inner = f"left:{slot * 10 / 3:.3f}px;width:273.333px" if width == 280 else ""
        body.append(f'<div class="frame" style="position:absolute;left:{x}px;top:{y}px;width:{width}px;height:{height}px;'
                    f'--t:{n * FRAME_MS / 1000}s"><section style="{inner}">{markup if isinstance(markup, str) else markup[n]}</section></div>')
        spots.append((name, x, y, width, height))
        x += width
    sheet = screenshot(f'<!doctype html><meta charset="utf-8"><style>{css}</style><body>{"".join(body)}', y + shelf, work)
    return [(name, sheet.crop(tuple(v * SCALE for v in (x, y, x + w, y + h)))) for name, x, y, w, h in spots]


def pages(name, spec):
    width, height, count = spec[:3]
    size = (PAGE_WIDTH // width) * (PAGE_HEIGHT // height)
    cells = [(name, n, spec) for n in range(count)]
    return [cells[k:k + size] for k in range(0, count, size)]


def limit_colours(frames):
    """Give flat artwork one shared 256-colour palette, which lossless WebP stores far more compactly."""
    picks = frames[::max(1, len(frames) // 5)][:6]
    sheet = Image.new("RGB", (frames[0].width, frames[0].height * len(picks)))
    for k, frame in enumerate(picks):
        sheet.paste(frame.convert("RGB"), (0, k * frame.height))
    palette = sheet.quantize(256, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    out = []
    for frame in frames:
        flat = frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE).convert("RGBA")
        flat.putalpha(frame.getchannel("A"))
        out.append(flat)
    return out


def encode(name, frames, folder):
    frames[1:] = [settle(name, frame, frames[0]) for frame in frames[1:]]
    if name.startswith("hero"):
        options = dict(format="WEBP", quality=82, method=4)
    else:  # flat colour: lossless is crisper, smaller and quicker than lossy
        frames = limit_colours(frames)
        options = dict(format="WEBP", lossless=True, quality=60, method=4)
    if len(frames) > 1:
        options.update(save_all=True, append_images=frames[1:], duration=FRAME_MS, loop=0,
                       kmin=900, kmax=1000)  # never repeat the full picture mid-loop
    frames[0].save(folder / f"{name}.webp", **options)


def readme(specs):
    def source(name):
        version = hashlib.sha256((OUT / f"{name}.webp").read_bytes()).hexdigest()[:8]
        return f"assets/profile/{name}.webp?v={version}"

    def picture(wide, narrow, width, alt):
        image = f'<img src="{wide}" width="{width}" alt="{html.escape(alt)}" />'
        return f'<picture><source media="(max-width: 640px)" srcset="{narrow}" />{image}</picture>' if narrow else image

    lines = ['<p align="center">']
    for n, row in enumerate(ROWS):
        parts = []
        for name in row:
            if name == "contributions":  # refreshed daily on its own branch
                parts.append(picture(f"{LIVE}/{name}.webp", f"{LIVE}/{name}{PHONE}.webp", 840, "GitHub contributions this year, updated daily"))
                continue
            width, _, _, link, alt, _ = specs[name]
            image = picture(source(name), source(name + PHONE) if name + PHONE in specs else None, width, alt)
            parts.append(f'<a href="{link}">{image}</a>' if link else image)
        # No spaces between tiles in a row, or the third one would wrap.
        lines.append("  " + "".join(parts) + ("<br />" if n < len(ROWS) - 1 else ""))
    return "\n".join(lines + ["</p>", ""])


def draw(specs, names, folder, finished_tile=lambda name: None):
    """Photograph and encode the named tiles, still ones together and animated ones in turn."""
    still = [(name, 0, specs[name]) for name in names if specs[name][2] == 1]
    batches = ([[still]] if still else []) + [pages(name, specs[name]) for name in names if specs[name][2] > 1]
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work, ThreadPoolExecutor(2) as pool:
        shots = [[pool.submit(shoot, page, Path(work)) for page in batch] for batch in batches]
        while shots:
            frames = {}
            for shot in shots.pop(0):
                for name, image in shot.result():
                    frames.setdefault(name, []).append(image)
            for name, images in frames.items():
                encode(name, images, folder)
                finished_tile(name)
                print(f"{name + '.webp':<26}{(folder / f'{name}.webp').stat().st_size / 1024:7.0f} KB", flush=True)


def refresh_contributions(folder):
    # GitHub's machines run on UTC; the chart follows the date in India.
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date()
    total, levels = contributions(today.year)
    specs = contribution_tiles(total, levels, today)
    draw(specs, list(specs), folder)
    print(f"{total:,} contributions through {today}")


def refresh_profile():
    missed = int(quoted("MotionProof", r"1,?000 virtual assemblies.{0,120}?; (\d+) miss a requirement")[1])
    trials = quoted("Offscript", r"([\d,]+) trials in all")[1]
    specs = tiles(missed, trials)
    # A tile is redrawn only when its own markup or this script changed.
    record = OUT / "sources.json"
    known = json.loads(record.read_text()) if record.exists() else {}
    script = Path(__file__).read_bytes().replace(b"\r\n", b"\n")
    sources = {name: hashlib.sha256(script + repr(spec).replace(ROOT.as_uri(), "").encode()).hexdigest()[:16]
               for name, spec in specs.items()}

    def remember(name):
        known[name] = sources[name]
        record.write_text(json.dumps({n: known[n] for n in specs if n in known}, indent=1) + "\n", newline="\n")

    draw(specs, [name for name in specs if known.get(name) != sources[name] or not (OUT / f"{name}.webp").exists()], OUT, remember)
    (ROOT / "README.md").write_text(readme(specs), encoding="utf-8", newline="\n")
    print(f"MotionProof {missed} of 1,000 missed; Offscript {trials} trials")


def main():
    if EDGE is None:
        sys.exit("Microsoft Edge was not found.")
    if sys.argv[1:2] == ["--contributions"] and len(sys.argv) == 3:
        refresh_contributions(Path(sys.argv[2]).resolve())
    elif len(sys.argv) == 1:
        refresh_profile()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
