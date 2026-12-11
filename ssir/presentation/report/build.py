# Builds report.html from report.md; pdf.mjs prints it to ../regime_detection_report.pdf.
# Run:  cd ~/ssir/presentation/report && uv run -q --no-project --with markdown python build.py && node pdf.mjs
import json, re, html
from pathlib import Path
import markdown

D = Path(__file__).parent
IMG = D.parent / "build" / "img"

# ---- cover details: fill these in -------------------------------------------
AUTHOR = "Kushal Suvan Jenamani"
DETAILS = ["Roll no. IMT2022057", "Project Elective", "Instructor: Prof. Vivek Yadav", "github.com/KushalSuvan/detecting-market-regimes"]
DATE = "December 2026"
# -----------------------------------------------------------------------------

BG, INK, DIM, FAINT, LINE, PANEL = "#0A0C12", "#ECEEF3", "#8A90A2", "#4A5064", "#232836", "#10131B"
AMBER, TEAL, RED = "#F0A04B", "#4FC3C7", "#E5534B"


# ---------------------------------------------------------------- figures (SVG)
def svg_arch():
    def box(x, y, w, name, l1, l2="", hot=False):
        st = AMBER if hot else FAINT
        fill = "rgba(240,160,75,0.08)" if hot else "none"
        cx = x + w / 2
        t = f'<rect x="{x}" y="{y}" width="{w}" height="72" rx="6" fill="{fill}" stroke="{st}" stroke-width="{1.6 if hot else 1}"/>'
        t += f'<text x="{cx}" y="{y+26}" text-anchor="middle" class="n">{name}</text>'
        t += f'<text x="{cx}" y="{y+45}" text-anchor="middle" class="q">{l1}</text>'
        if l2: t += f'<text x="{cx}" y="{y+61}" text-anchor="middle" class="q">{l2}</text>'
        return t
    def frame(x, y, w, h, label, anchor="start", lx=None):
        lx = lx if lx is not None else x + 16
        return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" fill="none" stroke="{LINE}"/>'
                f'<text x="{lx}" y="{y+22}" text-anchor="{anchor}" class="lab">{label}</text>')
    a = f'stroke="{DIM}" stroke-width="1" fill="none" marker-end="url(#ar)"'
    s = f'''<svg viewBox="0 0 760 520" class="dia"><defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{DIM}"/></marker></defs>
{frame(208, 40, 528, 128, "CAPTURE · LIVE, ALWAYS ON")}
{frame(24, 208, 712, 120, "REFINE · PYSPARK EVERY 15 MIN", "end", 720)}
{frame(24, 368, 712, 120, "MONITOR")}
<path d="M184 116H232" {a}/><path d="M452 116H500" {a}/><path d="M610 152V188H140V240" {a}/>
<path d="M240 276H280" {a}/><path d="M480 276H520" {a}/><path d="M140 328V400" {a} stroke-dasharray="3 4"/>
<path d="M240 436H280" {a}/><path d="M480 436H520" {a}/>
<text x="380" y="181" text-anchor="middle" class="q">batch load, then delete from landing</text>
<text x="150" y="358" class="q">job results</text>
{box(24, 80, 160, "Binance", "WS diffs, 100 ms", "REST snapshots")}
{box(232, 80, 220, "Ingestor", "stores every frame untouched", "snapshot on gap, every 10 min")}
{box(500, 80, 220, "Landing", "one .jsonl.gz per minute", "written .part, then renamed")}
{box(40, 240, 200, "Bronze", "raw envelopes, append-only", "ground truth, never edited", True)}
{box(280, 240, 200, "Silver", "typed, deduplicated", "is_gap and segment_id")}
{box(520, 240, 200, "Gold", "top of book every second", "spread, crossed-book flag")}
{box(40, 400, 200, "Pushgateway", "receives each job's result")}
{box(280, 400, 200, "Prometheus", "also scrapes the ingestor", "keeps 30 days of metrics")}
{box(520, 400, 200, "Grafana", "dashboard on port 3000")}
</svg>'''
    return s


def svg_sync():
    w, g, y0, h = 80, 10, 92, 44
    xs = [60 + i * (w + g) for i in range(5)] + [60 + 5 * (w + g) + 44]
    ax = 150
    s = f'<svg viewBox="0 0 760 236" class="dia">'
    s += f'<line x1="40" y1="{ax}" x2="720" y2="{ax}" stroke="{FAINT}"/>'
    s += f'<text x="720" y="{ax+40}" text-anchor="end" class="lab">UPDATE ID →</text>'
    for i, x in enumerate(xs):
        if i < 2:
            s += f'<rect x="{x}" y="{ax+14}" width="{w}" height="{h-10}" fill="none" stroke="{FAINT}" stroke-dasharray="3 3"/>'
        elif i == 2:
            s += f'<rect x="{x}" y="{y0}" width="{w}" height="{h}" fill="{AMBER}"/>'
        elif i < 5:
            s += f'<rect x="{x}" y="{y0}" width="{w}" height="{h}" fill="{TEAL}"/>'
        else:
            s += f'<rect x="{x}" y="{y0}" width="{w}" height="{h}" fill="none" stroke="{RED}" stroke-width="1.4"/>'
    s += f'<text x="{xs[0]}" y="{ax+68}" class="lab">DROPPED · u ≤ L</text>'
    L = xs[2] + 34
    s += f'<line x1="{L}" y1="56" x2="{L}" y2="{ax+6}" stroke="{INK}" stroke-width="1.5"/>'
    s += f'<text x="{L}" y="46" text-anchor="middle" class="lab" fill="{INK}">SNAPSHOT · lastUpdateId = L</text>'
    s += f'<text x="{xs[2]+w/2}" y="{ax+28}" text-anchor="middle" class="lab" fill="{AMBER}">U ≤ L+1 ≤ u</text>'
    s += f'<text x="{(xs[3]+xs[4]+w)/2}" y="{ax+28}" text-anchor="middle" class="lab" fill="{TEAL}">U = PREV u + 1</text>'
    gx = xs[4] + w
    s += f'<rect x="{gx}" y="{ax-4}" width="{xs[5]-gx}" height="8" fill="{RED}"/>'
    s += f'<text x="{xs[5]+w/2}" y="{ax+28}" text-anchor="middle" class="lab" fill="{RED}">GAP → RESYNC</text>'
    return s + "</svg>"


def svg_score():
    rows = [("HMM, without VIX", 0.036, "vs HAR"), ("HMM", -0.002, ""), ("Wasserstein, raw", -0.012, ""), ("Wasserstein, shape", 0.005, ""),
            ("Moment k-means", -0.004, ""), ("Skew and kurtosis", 0.005, "")]
    lo, hi, x0, x1 = -0.02, 0.05, 250, 640
    X = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    H0 = 22 + len(rows) * 40
    s = f'<svg viewBox="0 0 760 {H0 + 34}" class="dia">'
    for gv in [-0.02, -0.01, 0.01, 0.02, 0.03, 0.04, 0.05]:
        s += f'<line x1="{X(gv)}" y1="14" x2="{X(gv)}" y2="{H0}" stroke="{LINE}"/>'
        s += f'<text x="{X(gv)}" y="{H0 + 20}" text-anchor="middle" class="lab">{"+" if gv > 0 else "−"}{abs(gv):.2f}</text>'
    s += f'<line x1="{X(0)}" y1="8" x2="{X(0)}" y2="{H0 + 4}" stroke="{INK}"/>'
    s += f'<text x="{X(0)}" y="{H0 + 20}" text-anchor="middle" class="lab" fill="{INK}">0</text>'
    for i, (n, v, note) in enumerate(rows):
        y = 24 + i * 40
        s += f'<text x="24" y="{y+17}" class="n" fill="{DIM if note else INK}">{n}</text>'
        a, b = sorted([X(0), X(v)])
        col = FAINT if note else (TEAL if v > 0 else AMBER)
        s += f'<rect x="{a}" y="{y}" width="{b-a}" height="24" fill="{col}"/>'
        tx, anc = (b + 8, "start") if v > 0 else (a - 8, "end")
        lab = f'{"+" if v > 0 else "−"}{abs(v):.3f}' + (f"  ({note})" if note else "")
        s += f'<text x="{tx}" y="{y+17}" text-anchor="{anc}" class="v">{lab}</text>'
    if rows[0][2]:
        y = 24 + 40 - 8
        s += f'<line x1="24" y1="{y}" x2="736" y2="{y}" stroke="{LINE}" stroke-dasharray="3 4"/>'
    return s + "</svg>"


def svg_kv():
    def tok(x, y, w, fill, stroke, label="", lc=None):
        t = f'<rect x="{x}" y="{y}" width="{w}" height="34" rx="4" fill="{fill}" stroke="{stroke}"/>'
        if label: t += f'<text x="{x + w/2}" y="{y+22}" text-anchor="middle" class="q" fill="{lc or DIM}">{label}</text>'
        return t
    s = f'<svg viewBox="0 0 760 330" class="dia">'
    s += f'<defs><marker id="ak" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="{DIM}"/></marker></defs>'
    # row 1: original context
    s += f'<text x="24" y="40" class="lab">ORIGINAL CONTEXT  ·  KV CACHE</text>'
    x = 24
    for i in range(14):
        span = 4 <= i <= 9
        s += tok(x, 54, 36, "rgba(240,160,75,0.10)" if span else "none", AMBER if span else FAINT)
        x += 40
    s += tok(x + 8, 54, 120, "none", DIM, "question", INK)
    s += f'<text x="{24 + 4*40 + 118}" y="112" text-anchor="middle" class="q" fill="{AMBER}">span the question depends on</text>'
    # arrow
    s += f'<path d="M{24 + 7*40} 124V168" stroke="{DIM}" fill="none" marker-end="url(#ak)"/>'
    s += f'<text x="{24 + 7*40 + 14}" y="152" class="q">compact: replace the span\u2019s KV with the KV of its summary</text>'
    # row 2: compacted
    s += f'<text x="24" y="196" class="lab">COMPACTED  ·  SUMMARY KV IN PLACE OF THE SPAN</text>'
    x = 24
    for i in range(4):
        s += tok(x, 210, 36, "none", FAINT); x += 40
    for i in range(2):
        s += tok(x, 210, 36, "rgba(79,195,199,0.14)", TEAL); x += 40
    for i in range(4):
        s += tok(x, 210, 36, "none", FAINT); x += 40
    s += tok(x + 8, 210, 120, "none", DIM, "question", INK)
    s += f'<text x="{24 + 4*40 + 38}" y="268" text-anchor="middle" class="q" fill="{TEAL}">summary</text>'
    # result
    rx = x + 8 + 120 + 22
    s += f'<path d="M{x + 8 + 120} 227H{rx - 4}" stroke="{DIM}" fill="none" marker-end="url(#ak)"/>'
    s += f'<text x="{rx}" y="222" class="n">inference</text><text x="{rx}" y="240" class="n">still holds?</text>'
    s += f'<text x="24" y="306" class="q">KV bounds compare the summary\u2019s keys with the span\u2019s: under-cover = information lost, over-cover = claims more than the span held.</text>'
    return s + "</svg>"


def svg_race():
    rows = [("HMM", -66, 28.1), ("Representation jump", -66, 13.5), ("Wasserstein shape", 31, 1.8), ("Baseline: vol ratio", 31, 2.0)]
    t0, t1, x0, x1 = -90, 60, 250, 620
    X = lambda t: x0 + (t - t0) / (t1 - t0) * (x1 - x0)
    s = f'<svg viewBox="0 0 760 252" class="dia">'
    s += f'<text x="736" y="30" text-anchor="end" class="lab">FALSE ALARMS / DAY</text>'
    for i, (n, t, fa) in enumerate(rows):
        y = 64 + i * 40
        c = RED if fa > 5 else INK
        s += f'<line x1="24" y1="{y+20}" x2="736" y2="{y+20}" stroke="{LINE}"/>'
        s += f'<text x="24" y="{y+4}" class="n">{n}</text>'
        s += f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{LINE}"/>'
        s += f'<circle cx="{X(t)}" cy="{y}" r="6" fill="{c}"/>'
        s += f'<text x="{X(t)+12}" y="{y+4}" class="v">{"+" if t > 0 else "−"}{abs(t)} min</text>'
        s += f'<text x="736" y="{y+5}" text-anchor="end" class="big" fill="{RED if fa > 5 else INK}">{fa:.1f}</text>'
    yb = 64 + len(rows) * 40
    s += f'<line x1="{X(0)}" y1="44" x2="{X(0)}" y2="{yb-14}" stroke="{AMBER}" stroke-dasharray="4 4"/>'
    for t in [-90, -60, -30, 0, 30, 60]:
        lab = "LEG 1" if t == 0 else f'{"+" if t > 0 else "−"}{abs(t)}'
        s += f'<text x="{X(t)}" y="{yb+4}" text-anchor="middle" class="lab" {"fill=" + chr(34) + AMBER + chr(34) if t == 0 else ""}>{lab}</text>'
    return s + "</svg>"


def barcode(height=70, minh=2):
    v = json.loads((D.parent / "build" / "barcode.json").read_text())["v"]
    n, W = len(v), 760
    step = W / n
    def col(p):
        a, b = (0x26, 0x2B, 0x3A), (0xF0, 0xA0, 0x4B)
        t = p ** 1.3
        return "#%02X%02X%02X" % tuple(round(a[k] + (b[k] - a[k]) * t) for k in range(3))
    s = f'<svg viewBox="0 0 {W} {height+18}" class="barcode">'
    for i, p in enumerate(v):
        h = minh + (height - minh) * p
        s += f'<rect x="{i*step:.2f}" y="{height-h:.2f}" width="{step*0.62:.2f}" height="{h:.2f}" fill="{col(p)}"/>'
    for y in [2008, 2012, 2016, 2020, 2024]:
        x = ((y - 2007.5) * 12) * step
        s += f'<text x="{x:.1f}" y="{height+15}" text-anchor="middle" class="lab">{y}</text>'
    return s + "</svg>"


FIGS = {
    "sync": ("svg", svg_sync, "The synchronisation rule on the update-ID axis. Grey diffs are already inside the snapshot and are dropped; the amber diff bridges L+1; teal diffs chain without holes; a hole (red) invalidates the book and forces a resync."),
    "arch": ("svg", svg_arch, "Pipeline architecture. Capture runs live; refinement catches up every 15 minutes. Bronze is the only layer never rewritten, so every table below it can be rebuilt by replaying it."),
    "grafana": ("img", "grafana_full.png", "The Grafana dashboard over the whole run, 30 November to 9 December 2026: uptime, throughput, gaps, pipeline runs and lake size."),
    "hmm": ("img", "hmm_dark.png", "SPY (log scale) and the HMM's filtered P(turbulent). The dashed line marks the start of the test period; the turbulent state picks out 2008, 2011, 2020 and 2022."),
    "wk": ("img", "wk_dark.png", "Wasserstein k-means barycentres as sorted 20-day returns, with scale (left) and with scale removed, showing shape only (right)."),
    "mem": ("img", "mem_dark.png", "Test-period zoom: realized next-21-day volatility, the HAR + VIX forecast, and the forecast with analogs added, which barely moves off the baseline."),
    "score": ("svg", svg_score, "Change in out-of-sample R², test period 2016–2026. Top row: the HMM added to HAR alone. Other rows: each signal added to HAR + VIX. None is significant after correction."),
    "kv": ("svg", svg_kv, "The KV-bounds experiment. The KV entries of the span a question depends on are replaced by the KV entries of a summary, and the test asks whether the model can still make the inference."),
    "obs": ("img", "obs_dec3.png", "The observatory on BTC at 12:00 UTC on 3 December 2026. The grey cloud is the reference window; the market has moved far outside it."),
    "race": ("svg", svg_race, "First alarm relative to leg 1 of the 3 December sell-off (05:00 UTC, BTC 1-minute bars), against each detector's false-alarm rate on ordinary days."),
}

MATH = {
    "har": '''<math display="block"><mi>log</mi><mo>&#8289;</mo><msub><mi>RV</mi><mrow><mi>t</mi><mo>+</mo><mn>1</mn><mo>:</mo><mi>t</mi><mo>+</mo><mn>21</mn></mrow></msub><mo>=</mo><msub><mi>β</mi><mn>0</mn></msub><mo>+</mo><msub><mi>β</mi><mi>d</mi></msub><mi>log</mi><mo>&#8289;</mo><msubsup><mi>RV</mi><mi>t</mi><mrow><mo>(</mo><mn>5</mn><mo>)</mo></mrow></msubsup><mo>+</mo><msub><mi>β</mi><mi>w</mi></msub><mi>log</mi><mo>&#8289;</mo><msubsup><mi>RV</mi><mi>t</mi><mrow><mo>(</mo><mn>21</mn><mo>)</mo></mrow></msubsup><mo>+</mo><msub><mi>β</mi><mi>m</mi></msub><mi>log</mi><mo>&#8289;</mo><msubsup><mi>RV</mi><mi>t</mi><mrow><mo>(</mo><mn>63</mn><mo>)</mo></mrow></msubsup><mo>+</mo><mi>γ</mi><mi>log</mi><mo>&#8289;</mo><msub><mi>VIX</mi><mi>t</mi></msub><mo>+</mo><msup><mi>θ</mi><mo>⊤</mo></msup><msub><mi>x</mi><mi>t</mi></msub><mo>+</mo><msub><mi>ε</mi><mi>t</mi></msub></math>''',
    "hmm": '''<math display="block"><msub><mi>α</mi><mi>t</mi></msub><mo>(</mo><mi>j</mi><mo>)</mo><mo>=</mo><mi>p</mi><mo>(</mo><msub><mi>r</mi><mi>t</mi></msub><mo>∣</mo><msub><mi>s</mi><mi>t</mi></msub><mo>=</mo><mi>j</mi><mo>)</mo><munder><mo>∑</mo><mi>i</mi></munder><msub><mi>α</mi><mrow><mi>t</mi><mo>−</mo><mn>1</mn></mrow></msub><mo>(</mo><mi>i</mi><mo>)</mo><msub><mi>A</mi><mrow><mi>i</mi><mi>j</mi></mrow></msub><mo>,</mo><mspace width="2.5em"/><mi>P</mi><mo>(</mo><msub><mi>s</mi><mi>t</mi></msub><mo>=</mo><mi>j</mi><mo>∣</mo><msub><mi>r</mi><mrow><mn>1</mn><mo>:</mo><mi>t</mi></mrow></msub><mo>)</mo><mo>=</mo><mfrac><mrow><msub><mi>α</mi><mi>t</mi></msub><mo>(</mo><mi>j</mi><mo>)</mo></mrow><mrow><msub><mo>∑</mo><mi>k</mi></msub><msub><mi>α</mi><mi>t</mi></msub><mo>(</mo><mi>k</mi><mo>)</mo></mrow></mfrac></math>''',
    "w2": '''<math display="block"><msubsup><mi>W</mi><mn>2</mn><mn>2</mn></msubsup><mo>(</mo><mi>μ</mi><mo>,</mo><mi>ν</mi><mo>)</mo><mo>=</mo><msubsup><mo>∫</mo><mn>0</mn><mn>1</mn></msubsup><msup><mrow><mo>(</mo><msubsup><mi>F</mi><mi>μ</mi><mrow><mo>−</mo><mn>1</mn></mrow></msubsup><mo>(</mo><mi>q</mi><mo>)</mo><mo>−</mo><msubsup><mi>F</mi><mi>ν</mi><mrow><mo>−</mo><mn>1</mn></mrow></msubsup><mo>(</mo><mi>q</mi><mo>)</mo><mo>)</mo></mrow><mn>2</mn></msup><mspace width="0.2em"/><mi>d</mi><mi>q</mi><mo>≈</mo><mfrac><mn>1</mn><mi>n</mi></mfrac><munderover><mo>∑</mo><mrow><mi>k</mi><mo>=</mo><mn>1</mn></mrow><mi>n</mi></munderover><msup><mrow><mo>(</mo><msub><mi>x</mi><mrow><mo>(</mo><mi>k</mi><mo>)</mo></mrow></msub><mo>−</mo><msub><mi>y</mi><mrow><mo>(</mo><mi>k</mi><mo>)</mo></mrow></msub><mo>)</mo></mrow><mn>2</mn></msup></math>''',
}

STATS = [("6.97M", "order-book frames stored"), ("99.79%", "ingestor uptime while running"), ("0", "sequence gaps detected"), ("+0.005", "best ΔR² over HAR + VIX")]

# ---------------------------------------------------------------- markdown → html
md = (D / "report.md").read_text()
body = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])

fig_n, eq_n = [0], [0]
def fig(m):
    kind, src, cap = FIGS[m.group(1)]
    fig_n[0] += 1
    inner = src() if kind == "svg" else f'<img src="{(IMG / src).as_uri()}">'
    return f'<figure class="{kind}">{inner}<figcaption><span>FIG. {fig_n[0]:02d}</span>{html.escape(cap)}</figcaption></figure>'
def eq(m):
    eq_n[0] += 1
    return f'<div class="eq">{MATH[m.group(1)]}<span class="eqn">({eq_n[0]})</span></div>'
body = re.sub(r"<p>\{\{fig:(\w+)\}\}</p>", fig, body)
body = re.sub(r"<p>\{\{math:(\w+)\}\}</p>", eq, body)
body = body.replace("<mo>(</mo>", '<mo stretchy="false">(</mo>').replace("<mo>)</mo>", '<mo stretchy="false">)</mo>')
body = body.replace("<p>{{stats}}</p>", '<div class="stats">' + "".join(
    f'<div><div class="sv">{v}</div><div class="sl">{l}</div></div>' for v, l in STATS) + "</div>")

# chapters
toc = []
parts = re.split(r"(?=<h2>)", body)
out = []
for p in parts:
    m = re.match(r"<h2>(.*?)</h2>", p)
    if not m:
        continue
    t = m.group(1)
    nm = re.match(r"(\d+)\.\s+(.*)", t)
    if nm:
        num, title, eb = nm.group(1).zfill(2), nm.group(2), f"CHAPTER {nm.group(1).zfill(2)}"
    else:
        num, title, eb = "", t.replace("Appendix: reproducibility", "Reproducibility"), ("APPENDIX" if t.startswith("Appendix") else t.upper())
    subs = re.findall(r"<h3>(\d+\.\d+)\s+(.*?)</h3>", p)
    toc.append((num, title, subs))
    p = p[m.end():]
    p = re.sub(r"<h3>(\d+\.\d+)\s+(.*?)</h3>", r'<h3><span class="hn">\1</span>\2</h3>', p)
    head = f'<header class="ch"><div class="eb">{eb}</div>' + (f'<div class="bignum">{num}</div>' if num else "") + f'<h2>{title}</h2></header>'
    cls = "chapter refs" if title in ("References", "Reproducibility") else "chapter"
    out.append(f'<section class="{cls}">{head}{p}</section>')

toc_html = '<section class="toc"><div class="eb">CONTENTS</div><ol>'
for num, title, subs in toc:
    toc_html += f'<li><span class="tn">{num or "—"}</span><span class="tt">{title}</span>'
    if subs:
        toc_html += '<div class="ts">' + " · ".join(t for _, t in subs) + "</div>"
    toc_html += "</li>"
toc_html += "</ol></section>"

who = ""
if AUTHOR:
    who = f'<div class="who"><div class="eb">SUBMITTED BY</div><div class="author">{AUTHOR}</div>' + "".join(f'<div class="det"><a href="https://{d}">{d}</a></div>' if d.startswith("github.com") else f'<div class="det">{d}</div>' for d in DETAILS) + "</div>"
cover = f'''<section class="cover">
<div class="eb">PROJECT ELECTIVE REPORT &nbsp;·&nbsp; {DATE.upper()}</div>
<div class="rule"></div>
<h1>Detecting<br>market regimes</h1>
<p class="sub">A reconciling trader, a replayable order-book pipeline, and the regime-detection methods built on top.</p>
<div class="parts"><span><b>01</b> Reconciliation</span><span><b>02</b> Pipeline</span><span><b>03</b> Methods</span></div>
{who}
<div class="cbar">{barcode(90)}<div class="eb cap">P(TURBULENT) · SPY · ONE BAR PER MONTH, 2007–2026</div></div>
</section>'''

css = (D / "style.css").read_text()
doc = f'''<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Detecting market regimes</title><style>{css}</style></head>
<body>{cover}{toc_html}{"".join(out)}</body></html>'''
(D / "report.html").write_text(doc)
print("figures", fig_n[0], "equations", eq_n[0], "chapters", len(out))
