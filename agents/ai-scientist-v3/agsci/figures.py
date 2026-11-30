"""Paper figures as vector PDF (for LaTeX) and SVG (for preview), standard library only.

The runtime image has no matplotlib, so this module draws a few fixed chart forms from one list of
drawing operations: the search trajectory, the ablation comparison and the sealed final evaluation.
Palette: categorical slots 1-2 of the reference palette (blue #2a78d6, orange #eb6834; validated for CVD
separation and contrast on white), recessive grid and axes, legend plus direct labels.
"""
from __future__ import annotations

import math
from pathlib import Path

BLUE, ORANGE = "#2a78d6", "#eb6834"
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
FONT = 7.5


def _rgb(hex_color: str) -> tuple[float, float, float]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Canvas:
    def __init__(self, width: float, height: float):
        self.w, self.h, self.ops = width, height, []

    def line(self, x1, y1, x2, y2, color=INK2, width=1.0, dash=None):
        self.ops.append(("line", x1, y1, x2, y2, color, width, dash))

    def polyline(self, pts, color, width=2.0, dash=None):
        for (a, b), (c, d) in zip(pts, pts[1:]):
            self.line(a, b, c, d, color, width, dash)

    def circle(self, x, y, r, fill=None, stroke=None, width=1.0):
        self.ops.append(("circle", x, y, r, fill, stroke, width))

    def rect(self, x, y, w, h, fill=None, stroke=None, width=1.0):
        self.ops.append(("rect", x, y, w, h, fill, stroke, width))

    def text(self, x, y, s, size=FONT, anchor="start", color=INK2, rotate=0):
        self.ops.append(("text", x, y, str(s), size, anchor, color, rotate))

    # ------------------------------------------------------------------ SVG
    def svg(self) -> str:
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w:.0f} {self.h:.0f}" '
               f'width="{self.w * 2:.0f}" height="{self.h * 2:.0f}" font-family="Helvetica, Arial, sans-serif">',
               f'<rect width="{self.w:.0f}" height="{self.h:.0f}" fill="#ffffff"/>']
        for op in self.ops:
            kind = op[0]
            if kind == "line":
                _, x1, y1, x2, y2, c, wd, dash = op
                d = f' stroke-dasharray="{dash[0]} {dash[1]}"' if dash else ""
                out.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" '
                           f'stroke-width="{wd}" stroke-linecap="round"{d}/>')
            elif kind == "circle":
                _, x, y, r, fill, stroke, wd = op
                out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{fill or "none"}" '
                           f'stroke="{stroke or "none"}" stroke-width="{wd}"/>')
            elif kind == "rect":
                _, x, y, w, h, fill, stroke, wd = op
                out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="1.5" '
                           f'fill="{fill or "none"}" stroke="{stroke or "none"}" stroke-width="{wd}"/>')
            else:
                _, x, y, s, size, anchor, c, rot = op
                esc = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                tr = f' transform="rotate({rot} {x:.2f} {y:.2f})"' if rot else ""
                out.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size}" fill="{c}" '
                           f'text-anchor="{ {"start": "start", "middle": "middle", "end": "end"}[anchor] }"{tr}>{esc}</text>')
        out.append("</svg>")
        return "\n".join(out)

    # ------------------------------------------------------------------ PDF
    def pdf(self) -> bytes:
        H = self.h
        cs = ["1 1 1 rg", f"0 0 {self.w:.2f} {H:.2f} re f"]
        for op in self.ops:
            kind = op[0]
            if kind == "line":
                _, x1, y1, x2, y2, c, wd, dash = op
                r, g, b = _rgb(c)
                cs += [f"{r:.3f} {g:.3f} {b:.3f} RG", f"{wd} w", "1 J",
                       f"[{dash[0]} {dash[1]}] 0 d" if dash else "[] 0 d",
                       f"{x1:.2f} {H - y1:.2f} m {x2:.2f} {H - y2:.2f} l S"]
            elif kind == "circle":
                _, x, y, rad, fill, stroke, wd = op
                k = 0.5523 * rad
                cy = H - y
                path = (f"{x + rad:.2f} {cy:.2f} m {x + rad:.2f} {cy + k:.2f} {x + k:.2f} {cy + rad:.2f} {x:.2f} {cy + rad:.2f} c "
                        f"{x - k:.2f} {cy + rad:.2f} {x - rad:.2f} {cy + k:.2f} {x - rad:.2f} {cy:.2f} c "
                        f"{x - rad:.2f} {cy - k:.2f} {x - k:.2f} {cy - rad:.2f} {x:.2f} {cy - rad:.2f} c "
                        f"{x + k:.2f} {cy - rad:.2f} {x + rad:.2f} {cy - k:.2f} {x + rad:.2f} {cy:.2f} c")
                cs += self._paint(path, fill, stroke, wd)
            elif kind == "rect":
                _, x, y, w, h, fill, stroke, wd = op
                cs += self._paint(f"{x:.2f} {H - y - h:.2f} {w:.2f} {h:.2f} re", fill, stroke, wd)
            else:
                _, x, y, s, size, anchor, c, rot = op
                r, g, b = _rgb(c)
                width = _text_width(s, size)
                if rot:
                    ang = math.radians(-rot)
                    dx = {"start": 0, "middle": -width / 2, "end": -width}[anchor]
                    ca, sa = math.cos(ang), math.sin(ang)
                    tx, ty = x + dx * ca, H - y + dx * sa
                    cs += [f"{r:.3f} {g:.3f} {b:.3f} rg", "BT", f"/F1 {size} Tf",
                           f"{ca:.4f} {sa:.4f} {-sa:.4f} {ca:.4f} {tx:.2f} {ty:.2f} Tm", f"({_pdf_escape(s)}) Tj", "ET"]
                else:
                    dx = {"start": 0, "middle": -width / 2, "end": -width}[anchor]
                    cs += [f"{r:.3f} {g:.3f} {b:.3f} rg", "BT", f"/F1 {size} Tf", f"{x + dx:.2f} {H - y:.2f} Td",
                           f"({_pdf_escape(s)}) Tj", "ET"]
        stream = "\n".join(cs).encode("latin-1", "replace")
        objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
                b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.w:.2f} {H:.2f}] /Contents 4 0 R "
                f"/Resources << /Font << /F1 5 0 R >> >> >>".encode(),
                b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
                b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"]
        out = bytearray(b"%PDF-1.4\n")
        offsets = []
        for i, body in enumerate(objs, 1):
            offsets.append(len(out))
            out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
        xref = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
        for off in offsets:
            out += f"{off:010d} 00000 n \n".encode()
        out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
        return bytes(out)

    @staticmethod
    def _paint(path, fill, stroke, wd):
        ops = []
        if fill:
            r, g, b = _rgb(fill)
            ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg")
        if stroke:
            r, g, b = _rgb(stroke)
            ops += [f"{r:.3f} {g:.3f} {b:.3f} RG", f"{wd} w", "[] 0 d"]
        ops.append(path + (" B" if fill and stroke else " f" if fill else " S"))
        return ops

    def save(self, stem: Path) -> list[Path]:
        stem = Path(stem)
        stem.parent.mkdir(parents=True, exist_ok=True)
        stem.with_suffix(".pdf").write_bytes(self.pdf())
        stem.with_suffix(".svg").write_text(self.svg(), encoding="utf-8")
        return [stem.with_suffix(".pdf"), stem.with_suffix(".svg")]


def _pdf_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _text_width(s: str, size: float) -> float:
    return sum(0.28 if ch in "il.,:;|!'" else 0.33 if ch in " ftrj()-" else 0.72 if ch in "mwMW" else 0.56
               for ch in s) * size


def _ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    if hi <= lo:
        hi = lo + (abs(lo) or 1.0) * 0.1
    raw = (hi - lo) / max(n - 1, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw), default=raw)
    start = math.floor(lo / step) * step
    ticks, t = [], start
    while t <= hi + step * 0.5:
        ticks.append(round(t, 10))
        t += step
    return ticks


def _fmt(v: float) -> str:
    return f"{v:.3g}" if abs(v) < 1000 else f"{v:.0f}"


def _frame(c: Canvas, x0, y0, x1, y1, ylo, yhi, ylabel, xlabel=None):
    ticks = _ticks(ylo, yhi)
    ylo, yhi = min(ticks[0], ylo), max(ticks[-1], yhi)

    def Y(v):
        return y1 - (v - ylo) / (yhi - ylo) * (y1 - y0)

    for t in ticks:
        c.line(x0, Y(t), x1, Y(t), GRID, 0.5)
        c.text(x0 - 4, Y(t) + 2.5, _fmt(t), anchor="end", color=MUTED)
    c.line(x0, y1, x1, y1, AXIS, 0.8)
    c.text(12, (y0 + y1) / 2, ylabel, anchor="middle", color=INK2, rotate=-90)
    if xlabel:
        c.text((x0 + x1) / 2, y1 + 22, xlabel, anchor="middle", color=INK2)
    return Y


def _legend(c: Canvas, x, y, entries):
    for label, color, kind in entries:
        if kind == "line":
            c.line(x, y - 2.5, x + 12, y - 2.5, color, 2.0)
        elif kind == "dash":
            c.line(x, y - 2.5, x + 12, y - 2.5, color, 1.0, (3, 2))
        elif kind == "hollow":
            c.circle(x + 6, y - 2.5, 3, None, color, 1.0)
        else:
            c.circle(x + 6, y - 2.5, 3, color, "#ffffff", 0.8)
        c.text(x + 16, y, label, color=INK2)
        x += 16 + _text_width(label, FONT) + 12


# ---------------------------------------------------------------------- chart forms
def search_trajectory(attempts: list[dict], baseline: float, stem: Path) -> list[Path]:
    """Score of every scored configuration by search step, the running best, and the baseline."""
    c = Canvas(400, 230)
    x0, y0, x1, y1 = 52, 34, 388, 192
    scored = [a for a in attempts if a.get("score") is not None and a.get("correct")]
    values = [a["score"] for a in scored] + [baseline]
    lo, hi = min(values), max(values)
    pad = (hi - lo) * 0.08 or abs(hi) * 0.05 or 0.1
    Y = _frame(c, x0, y0, x1, y1, lo - pad, hi + pad, "Search score", "Search step")
    n = max([a.get("cycle", 0) for a in attempts] + [1])

    def X(cyc):
        return x0 + 10 + (cyc - 0.5) / n * (x1 - x0 - 20)

    for k in range(1, n + 1):
        if n <= 20 or k % max(1, n // 10) == 0:
            c.text(X(k), y1 + 11, str(k), anchor="middle", color=MUTED)
    c.line(x0, Y(baseline), x1, Y(baseline), MUTED, 1.0, (3, 2))
    c.text(x1, Y(baseline) - 4, "baseline", anchor="end", color=MUTED)
    best, pts = baseline, [(x0, Y(baseline))]
    for a in sorted(attempts, key=lambda r: r.get("cycle", 0)):
        if a.get("promoted"):
            pts += [(X(a["cycle"]), Y(best)), (X(a["cycle"]), Y(a["score"]))]
            best = a["score"]
    pts.append((x1, Y(best)))
    c.polyline(pts, ORANGE, 2.0)
    for a in attempts:
        if a.get("score") is None or not a.get("correct"):
            c.circle(X(a.get("cycle", 1)), y1 - 4, 3, None, MUTED, 1.0)
        elif a.get("promoted"):
            c.circle(X(a["cycle"]), Y(a["score"]), 4, ORANGE, "#ffffff", 1.0)
        else:
            c.circle(X(a["cycle"]), Y(a["score"]), 4, BLUE, "#ffffff", 1.0)
    _legend(c, x0, 18, [("evaluated configuration", BLUE, "dot"), ("new best", ORANGE, "dot"),
                        ("running best", ORANGE, "line"), ("failed or rejected", MUTED, "hollow")])
    return c.save(stem)


def ablation_comparison(rows: list[dict], stem: Path) -> list[Path]:
    """Mean +- one standard deviation over replication seeds, best method highlighted."""
    rows = [r for r in rows if r.get("mean") is not None]
    if not rows:
        return []
    h = 46 + 22 * len(rows)
    c = Canvas(400, h + 30)
    label_w = 150
    x0, x1 = label_w, 388
    lo = min(r["mean"] - (r.get("std") or 0) for r in rows)
    hi = max(r["mean"] + (r.get("std") or 0) for r in rows)
    pad = (hi - lo) * 0.1 or abs(hi) * 0.05 or 0.1
    ticks = _ticks(lo - pad, hi + pad)
    lo, hi = ticks[0], ticks[-1]

    def X(v):
        return x0 + (v - lo) / (hi - lo) * (x1 - x0)

    top, bottom = 30, 30 + 22 * len(rows)
    for t in ticks:
        c.line(X(t), top - 6, X(t), bottom, GRID, 0.5)
        c.text(X(t), bottom + 11, _fmt(t), anchor="middle", color=MUTED)
    c.text((x0 + x1) / 2, bottom + 25, "Mean score over replication seeds (bar: one standard deviation)",
           anchor="middle", color=INK2)
    best = next((r for r in rows if r["variant_id"] == "best"), None)
    if best:
        c.line(X(best["mean"]), top - 6, X(best["mean"]), bottom, ORANGE, 1.0, (3, 2))
    for i, r in enumerate(rows):
        y = top + 11 + 22 * i
        color = ORANGE if r["variant_id"] == "best" else BLUE
        name = r.get("title") or r["variant_id"]
        name = name if len(name) <= 30 else name[:29] + "..."
        c.text(x0 - 8, y + 2.5, name, anchor="end", color=INK)
        sd = r.get("std") or 0.0
        c.line(X(r["mean"] - sd), y, X(r["mean"] + sd), y, color, 2.0)
        c.circle(X(r["mean"]), y, 4, color, "#ffffff", 1.0)
    _legend(c, x0, 14, [("method found by search", ORANGE, "dot"), ("baseline or variant", BLUE, "dot")])
    return c.save(stem)


def final_evaluation(programs: dict, stem: Path, labels: dict, ylabel: str = "Final score") -> list[Path]:
    """Per-seed sealed final scores (dots) and their means (ticks) for each evaluated method."""
    order = [k for k in ("baseline", "best") if k in programs]
    vals = [v for k in order for v in (programs[k].get("per_seed") or {}).values() if v is not None]
    if not vals:
        return []
    c = Canvas(300, 210)
    x0, y0, x1, y1 = 52, 30, 288, 176
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.1 or abs(hi) * 0.05 or 0.1
    Y = _frame(c, x0, y0, x1, y1, lo - pad, hi + pad, ylabel)
    for i, k in enumerate(order):
        cx = x0 + (i + 0.5) / len(order) * (x1 - x0)
        color = ORANGE if k == "best" else BLUE
        seeds = [v for v in (programs[k].get("per_seed") or {}).values() if v is not None]
        for j, v in enumerate(seeds):
            c.circle(cx - 14 + 28 * (j + 0.5) / max(len(seeds), 1), Y(v), 3.5, color, "#ffffff", 0.8)
        if programs[k].get("mean") is not None:
            c.line(cx - 22, Y(programs[k]["mean"]), cx + 22, Y(programs[k]["mean"]), INK, 1.5)
        c.text(cx, y1 + 12, labels.get(k, k), anchor="middle", color=INK)
    _legend(c, x0, 14, [("baseline run", BLUE, "dot"), ("found-method run", ORANGE, "dot"), ("mean", INK, "line")])
    return c.save(stem)
