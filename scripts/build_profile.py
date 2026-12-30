#!/usr/bin/env python3
"""Generate responsive dark/light SVGs for David131131's GitHub profile.

Uses only the Python standard library so it runs anywhere (including GitHub Actions)
with zero pip installs. Run with `--fetch` to refresh `data/snapshot.json` from live
public endpoints before rendering.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import pathlib
import re
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"
SNAPSHOT_PATH = DATA_DIR / "snapshot.json"

USER = "David131131"
METRICS_URL = "https://raw.githubusercontent.com/David131131/CSMPA/main/web/data/metrics.json"
CONTRIBUTIONS_URL = f"https://github.com/users/{USER}/contributions"

MONTH_NAMES = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# 7-segment coordinates inside a 28x44 Nixie digit box
DIGIT_SEGS: dict[str, tuple[str, ...]] = {
    "0": ("a", "b", "c", "d", "e", "f"),
    "1": ("b", "c"),
    "2": ("a", "b", "g", "e", "d"),
    "3": ("a", "b", "g", "c", "d"),
    "4": ("f", "g", "b", "c"),
    "5": ("a", "f", "g", "c", "d"),
    "6": ("a", "f", "g", "e", "c", "d"),
    "7": ("a", "b", "c"),
    "8": ("a", "b", "c", "d", "e", "f", "g"),
    "9": ("a", "b", "c", "d", "f", "g"),
}

SEG_PATHS: dict[str, str] = {
    "a": "M6 4H22",
    "b": "M24 6V19",
    "c": "M24 25V38",
    "d": "M6 40H22",
    "e": "M4 25V38",
    "f": "M4 6V19",
    "g": "M6 22H22",
}

PALETTES: dict[str, dict[str, Any]] = {
    "dark": {
        "canvas": "#0d1117",
        "surface": "#10141e",
        "surface_alt": "#131825",
        "border": "#2b3344",
        "border_subtle": "#222938",
        "divider": "#2c3445",
        "grid": "#b9d5ff",
        "grid_opacity": "0.065",
        "ink": "#fff0db",
        "ink_soft": "#e7d3bc",
        "muted": "#9aa6bc",
        "subtle": "#9aa6bc",
        "amber": "#ff9a58",
        "amber_hi": "#ffbe7d",
        "amber_glow": "#ff5c10",
        "amber_line": "#ffab59",
        "teal": "#6fe5e2",
        "rose": "#ff8f99",
        "violet": "#c7aeff",
        "tube_top": "#1c1317",
        "tube_bot": "#0f0c11",
        "tube_border": "#4a332b",
        "tube_ghost": "#ff904d",
        "tube_ghost_op": "0.085",
        "tube_base": "#1e1a22",
        "tube_base_hi": "#3b2c29",
        "led": "#55d1a6",
        "card_sheen": "#ffffff",
        "card_sheen_op": "0.18",
        "heat": ["#161b26", "#4b2617", "#8c3b19", "#d96521", "#ffba70"],
        "heat_stroke": "rgba(255,255,255,0.03)",
        "crt_grid_major": "#24303d",
        "crt_grid_minor": "#16202b",
        "crt_base": "#304155",
        "crt_phos_a": "#344556",
        "crt_phos_b": "#b46b43",
        "crt_pulse_outer": "#e97431",
        "crt_pulse_glow": "#ff630f",
        "crt_pulse_mid": "#ffac56",
        "crt_pulse_core": "#fff2ce",
        "crt_tip": "#fff8e1",
        "sig_text": "#f7d7b2",
        "good": "#5eead4",
        "warn": "#ff9a58",
        "body": "#d6dce6",
    },
    "light": {
        "canvas": "#ffffff",
        "surface": "#fbf8f3",
        "surface_alt": "#f5efe6",
        "border": "#dcd3c6",
        "border_subtle": "#e5ddd1",
        "divider": "#d8cfc1",
        "grid": "#9d8d78",
        "grid_opacity": "0.11",
        "ink": "#1f1b18",
        "ink_soft": "#3a3029",
        "muted": "#61584f",
        "subtle": "#716457",
        "amber": "#c94e14",
        "amber_hi": "#a93d0b",
        "amber_glow": "#ff6a22",
        "amber_line": "#ffb466",
        "teal": "#0f766e",
        "rose": "#b83b56",
        "violet": "#5c42ba",
        "tube_top": "#2b201e",
        "tube_bot": "#191213",
        "tube_border": "#6b4d3f",
        "tube_ghost": "#ff9452",
        "tube_ghost_op": "0.095",
        "tube_base": "#3b302a",
        "tube_base_hi": "#6b574b",
        "led": "#0d9488",
        "card_sheen": "#ffffff",
        "card_sheen_op": "0.75",
        "heat": ["#ebe4da", "#f5cba8", "#e59257", "#c44e19", "#852a08"],
        "heat_stroke": "rgba(38,28,18,0.05)",
        "crt_grid_major": "#dfd5c6",
        "crt_grid_minor": "#ece4d8",
        "crt_base": "#bfb3a3",
        "crt_phos_a": "#c7b9a7",
        "crt_phos_b": "#c9622e",
        "crt_pulse_outer": "#d95b1e",
        "crt_pulse_glow": "#ff7e38",
        "crt_pulse_mid": "#c94e14",
        "crt_pulse_core": "#ffe5c4",
        "crt_tip": "#8f2c05",
        "sig_text": "#2c241d",
        "good": "#0f766e",
        "warn": "#c94e14",
        "body": "#4a423b",
    },
}

FONT_STYLE = (
    'text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans SC",Helvetica,Arial,sans-serif}'
    '.m{font-family:ui-monospace,"SFMono-Regular",Menlo,Consolas,"Liberation Mono",monospace}'
    '.tab{font-variant-numeric:tabular-nums}'
)


def esc(val: Any) -> str:
    return html.escape(str(val), quote=True)


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "David131131-ProfileBuilder/1.0 (+https://github.com/David131131)",
            "Accept": "application/json,text/html,*/*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_contributions(raw_html: str) -> dict[str, Any]:
    day_pairs = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"\s+id="(contribution-day-component-[^"]+)"', raw_html
    )
    levels = dict(
        re.findall(r'id="(contribution-day-component-[^"]+)"[^>]*data-level="([0-4])"', raw_html)
    )
    tips = dict(
        re.findall(r'for="(contribution-day-component-[^"]+)"[^>]*>([^<]+)</tool-tip>', raw_html)
    )
    days: list[dict[str, Any]] = []
    for date_str, cid in day_pairs:
        tip = tips.get(cid, "")
        m = re.match(r"(\d+)\s+contribution", tip)
        count = int(m.group(1)) if m else 0
        level = int(levels.get(cid, "0"))
        days.append({"date": date_str, "count": count, "level": level})
    days.sort(key=lambda d: d["date"])
    if not days:
        raise ValueError("No contribution cells found in GitHub HTML")
    total_m = re.search(r"([\d,]+)\s+contributions?\s+in the last year", raw_html)
    total = int(total_m.group(1).replace(",", "")) if total_m else sum(d["count"] for d in days)
    active_days = sum(1 for d in days if d["count"] > 0)
    last_30 = sum(d["count"] for d in days[-30:])
    peak_day = max(days, key=lambda d: d["count"])
    return {
        "total": total,
        "active_days": active_days,
        "last_30": last_30,
        "peak_count": peak_day["count"],
        "peak_date": peak_day["date"],
        "days": days,
    }


def load_snapshot() -> dict[str, Any]:
    if SNAPSHOT_PATH.exists():
        return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    return {}


def refresh_snapshot(prev: dict[str, Any]) -> dict[str, Any]:
    snap = json.loads(json.dumps(prev)) if prev else {}
    snap.pop("repos", None)  # Do not keep a public inventory of repositories.
    errors: list[str] = []

    try:
        metrics = json.loads(fetch_text(METRICS_URL))
        cm = metrics["current_model"]["replay"]
        prosp = metrics["prospective"]
        snap["csmpa"] = {
            "generated_at": metrics.get("generated_at", "")[:10],
            "revision": metrics["current_model"].get("revision", "bo35-committee-v1"),
            "benchmark_revision": metrics.get("benchmark_revision", "ensemble-kd-v1"),
            "replay_from": cm.get("from", "")[:7],
            "replay_until": cm.get("until", "")[:7],
            "replay_n": cm["current"]["overall"]["n"],
            "replay_acc": cm["current"]["overall"]["accuracy"],
            "replay_ll": cm["current"]["overall"]["log_loss"],
            "replay_brier": cm["current"]["overall"]["brier"],
            "equal_acc": cm["equal_weights"]["overall"]["accuracy"],
            "equal_ll": cm["equal_weights"]["overall"]["log_loss"],
            "equal_brier": cm["equal_weights"]["overall"]["brier"],
            "vrs_acc": cm["vrs"]["overall"]["accuracy"],
            "vrs_ll": cm["vrs"]["overall"]["log_loss"],
            "vrs_brier": cm["vrs"]["overall"]["brier"],
            "prev_acc": cm["previous"]["overall"]["accuracy"],
            "prev_ll": cm["previous"]["overall"]["log_loss"],
            "prev_brier": cm["previous"]["overall"]["brier"],
            "prosp_from": prosp.get("from", ""),
            "prosp_n": prosp.get("n", 0),
            "prosp_acc": prosp["model"]["accuracy"],
            "prosp_ll": prosp["model"]["log_loss"],
            "prosp_elo_ll": prosp["elo"]["log_loss"],
            "prosp_rank_acc": prosp["rank"]["accuracy"],
            "calibration": metrics.get("calibration", []),
            "calib_n": sum(b.get("n", 0) for b in metrics.get("calibration", [])),
        }
        print("Fetched CSMPA metrics OK")
    except Exception as exc:  # pragma: no cover - network fallback
        errors.append(f"metrics: {exc}")

    try:
        contrib_html = fetch_text(CONTRIBUTIONS_URL)
        snap["contributions"] = parse_contributions(contrib_html)
        snap["synced_at"] = dt.datetime.now(dt.timezone.utc).date().isoformat()
        print("Fetched contributions OK")
    except Exception as exc:  # pragma: no cover - network fallback
        errors.append(f"contributions: {exc}")

    if errors:
        print("WARN: partial fetch failures (keeping cached fields):", "; ".join(errors))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SNAPSHOT_PATH.write_text(json.dumps(snap, indent=2) + "\n", encoding="utf-8")
    return snap


def nixie_digit_svg(ch: str, p: dict[str, str], ghost: bool = True) -> str:
    parts: list[str] = []
    if ghost:
        all_d = "".join(SEG_PATHS.values())
        parts.append(
            f'<path d="{all_d}" fill="none" stroke="{p["tube_ghost"]}" '
            f'stroke-opacity="{p["tube_ghost_op"]}" stroke-width="2.1" stroke-linecap="round"/>'
        )
    segs = DIGIT_SEGS.get(ch, ())
    if segs:
        d = "".join(SEG_PATHS[s] for s in segs)
        parts.append(
            f'<path d="{d}" fill="none" stroke="{p["amber_glow"]}" stroke-width="5.6" '
            f'stroke-linecap="round" filter="url(#nixie-glow)" opacity="0.92"/>'
        )
        parts.append(
            f'<path d="{d}" fill="none" stroke="{p["amber_line"]}" stroke-width="2.55" '
            f'stroke-linecap="round"/>'
        )
        parts.append(
            f'<path d="{d}" fill="none" stroke="#fff3d6" stroke-width="0.95" '
            f'stroke-linecap="round" opacity="0.72"/>'
        )
    return "".join(parts)


def render_nixie_meter(
    primary: str,
    secondary: str,
    p: dict[str, str],
    x0: float = 0,
    y0: float = 0,
    scale: float = 1.0,
) -> str:
    """7-digit Nixie tube bank: holds primary (1.048596), rolls to secondary (0.696335), returns."""
    p_dig = primary.replace(".", "")[:7].ljust(7, "0")
    s_dig = secondary.replace(".", "")[:7].ljust(7, "0")
    # Sequence of digits inside the rolling reel (slot height = 48px)
    # Index 0: primary digit, 1: spin1, 2: spin2, 3: secondary digit, 4: spin3, 5: primary digit (wrap)
    spin_cycle = ["3", "7", "2", "5", "9", "4", "8", "1", "6", "0"]
    tubes: list[str] = []
    # Chassis bar symmetrically padded 5px on each side of tubes (0..246)
    tubes.append(
        f'<rect x="-5" y="53" width="256" height="10" rx="3" fill="{p["tube_base"]}" '
        f'stroke="{p["tube_base_hi"]}" stroke-width="0.9"/>'
    )
    x_positions = [0, 44, 78, 112, 146, 180, 214]
    for idx, tx in enumerate(x_positions):
        d_p = p_dig[idx]
        d_s = s_dig[idx]
        s1 = spin_cycle[(idx * 3 + 1) % 10]
        s2 = spin_cycle[(idx * 3 + 4) % 10]
        s3 = spin_cycle[(idx * 3 + 7) % 10]
        reel_digits = [d_p, s1, s2, d_s, s3, d_p]
        reel_svg = "".join(
            f'<g transform="translate(1 {2 + j * 48})">{nixie_digit_svg(dg, p, ghost=False)}</g>'
            for j, dg in enumerate(reel_digits)
        )
        ghost_svg = (
            f'<g transform="translate(1 2)">'
            f'<path d="{"".join(SEG_PATHS.values())}" fill="none" stroke="{p["tube_ghost"]}" '
            f'stroke-opacity="{p["tube_ghost_op"]}" stroke-width="1.9" stroke-linecap="round"/></g>'
        )
        delay = round(-idx * 0.08, 2)
        tubes.append(
            f'<g transform="translate({tx} 0)">'
            f'<rect x="0" y="0" width="32" height="56" rx="5" fill="url(#tube-bg)" '
            f'stroke="{p["tube_border"]}" stroke-width="1"/>'
            f'<path d="M5 6V49" stroke="#ffffff" stroke-opacity="0.11" stroke-width="1.5" stroke-linecap="round"/>'
            f'<g transform="translate(1 4)">'
            f'{ghost_svg}'
            f'<g clip-path="url(#nixie-win)">'
            f'<g style="animation:nixie-roll 16s ease-in-out {delay}s infinite">{reel_svg}</g>'
            f'</g></g>'
            f'<rect x="1" y="1" width="30" height="54" rx="4.2" fill="none" '
            f'stroke="#ffffff" stroke-opacity="0.06"/>'
            f'</g>'
        )
        if idx == 0:
            # Glowing decimal point between digit 0 and digit 1
            tubes.append(
                f'<circle cx="38" cy="46" r="5" fill="{p["amber_glow"]}" opacity="0.45" filter="url(#nixie-glow)"/>'
                f'<circle cx="38" cy="46" r="2.45" fill="{p["amber_line"]}"/>'
                f'<circle cx="38" cy="46" r="1.0" fill="#fff4d6"/>'
            )
    return f'<g transform="translate({x0} {y0}) scale({scale})">{"".join(tubes)}</g>'


def screw_svg(cx: float, cy: float, r: float, p: dict[str, str], angle: float = 32.0) -> str:
    """Tiny machined flathead screw for rack-mount / CRT bezels."""
    rad = math.radians(angle)
    dx, dy = math.cos(rad) * (r * 0.68), math.sin(rad) * (r * 0.68)
    return (
        f'<g opacity="0.88">'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{p["tube_base"]}" '
        f'stroke="{p["border"]}" stroke-width="0.9"/>'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * 0.72:.1f}" fill="none" '
        f'stroke="{p["card_sheen"]}" stroke-opacity="0.16" stroke-width="0.6"/>'
        f'<line x1="{cx - dx:.2f}" y1="{cy - dy:.2f}" x2="{cx + dx:.2f}" y2="{cy + dy:.2f}" '
        f'stroke="{p["subtle"]}" stroke-width="1.05" stroke-linecap="round"/>'
        f'</g>'
    )


def corner_brackets(
    x0: float, y0: float, x1: float, y1: float, size: float, color: str, sw: float = 1.4, op: float = 0.72
) -> str:
    """Crisp L-shaped drafting crop marks framing a card."""
    s = size
    return (
        f'<g fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" '
        f'stroke-linejoin="round" opacity="{op}">'
        f'<path d="M{x0:.1f} {y0 + s:.1f}V{y0:.1f}H{x0 + s:.1f}"/>'
        f'<path d="M{x1 - s:.1f} {y0:.1f}H{x1:.1f}V{y0 + s:.1f}"/>'
        f'<path d="M{x0:.1f} {y1 - s:.1f}V{y1:.1f}H{x0 + s:.1f}"/>'
        f'<path d="M{x1 - s:.1f} {y1:.1f}H{x1:.1f}V{y1 - s:.1f}"/>'
        f'</g>'
    )


def crosshair_svg(cx: float, cy: float, r: float, color: str, op: float = 0.55) -> str:
    """Tiny precision blueprint registration target."""
    arm = r * 1.9
    return (
        f'<g fill="none" stroke="{color}" stroke-width="0.9" opacity="{op}">'
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>'
        f'<path d="M{cx - arm:.1f} {cy:.1f}H{cx + arm:.1f}M{cx:.1f} {cy - arm:.1f}V{cy + arm:.1f}"/>'
        f'</g>'
    )


def v_label(x: float, y: float, text: str, color: str, size: float = 7.6, op: float = 0.62, rot: int = 90) -> str:
    """Rotated silkscreen serial label tucked along a card rail."""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}" class="m" '
        f'letter-spacing="1.4" text-anchor="middle" opacity="{op}" '
        f'transform="rotate({rot} {x:.1f} {y:.1f})">{esc(text)}</text>'
    )


def side_ruler_ticks(
    x: float, y0: float, y1: float, step: float, length: float, color: str, direction: int = 1, op: float = 0.42
) -> str:
    """Vertical caliper/vernier ticks; direction=+1 extends right, -1 extends left."""
    segs = []
    y = y0
    idx = 0
    while y <= y1 + 0.01:
        tl = length if (idx % 4 == 0) else length * 0.54
        segs.append(f"M{x:.1f} {y:.1f}H{x + direction * tl:.1f}")
        y += step
        idx += 1
    return f'<path d="{"".join(segs)}" stroke="{color}" stroke-width="0.95" opacity="{op}"/>'


def render_terminal(snap: dict[str, Any], theme: str, mobile: bool) -> str:
    p = PALETTES[theme]
    acc = snap["csmpa"]["replay_acc"]
    primary_val = "1.048596"
    secondary_val = f"{acc:.6f}"[:8]

    phrases = ["Hello, I’m Kur1ss.", "Testing CS2 forecasts.", "Building Agent Hub."]

    if not mobile:
        w, h = 960, 96
        fs = 25.5
        char_w = 15.5
        type_x, type_y = 92, 57
        divider_svg = f'<path d="M552 20V76" stroke="{p["divider"]}" stroke-width="1"/>'
        labels_svg = (
            f'<g class="lbl-a">'
            f'<text x="668" y="42" fill="{p["ink_soft"]}" font-size="16" text-anchor="end" letter-spacing="3">世界線</text>'
            f'<text x="668" y="62" fill="{p["muted"]}" font-size="11" class="m" text-anchor="end" letter-spacing="1.4">DIVERGENCE</text>'
            f'</g>'
            f'<g class="lbl-b">'
            f'<text x="668" y="42" fill="{p["amber"]}" font-size="15.5" text-anchor="end" letter-spacing="2">再現精度</text>'
            f'<text x="668" y="62" fill="{p["muted"]}" font-size="11" class="m" text-anchor="end" letter-spacing="1.2">REPLAY ACC.</text>'
            f'</g>'
        )
        meter_svg = render_nixie_meter(primary_val, secondary_val, p, x0=686, y0=17, scale=0.95)
        chev = f'<path d="M46 36l11 11-11 11m14-22 11 11-11 11" fill="none" stroke="{p["amber"]}" stroke-width="2.9" stroke-linecap="round" stroke-linejoin="round"/>'
        flanks_svg = (
            f'<rect x="1" y="1" width="24" height="{h - 2}" rx="10" fill="{p["surface_alt"]}" opacity="0.7"/>'
            f'<path d="M25 8V{h - 8}" stroke="{p["divider"]}" stroke-width="1"/>'
            f'<rect x="{w - 25}" y="1" width="24" height="{h - 2}" rx="10" fill="{p["surface_alt"]}" opacity="0.7"/>'
            f'<path d="M{w - 25} 8V{h - 8}" stroke="{p["divider"]}" stroke-width="1"/>'
            + screw_svg(13, 20, 4.4, p, 28)
            + screw_svg(13, h - 20, 4.4, p, -36)
            + screw_svg(w - 13, 20, 4.4, p, 48)
            + screw_svg(w - 13, h - 20, 4.4, p, -18)
            + f'<circle cx="13" cy="39" r="2.0" fill="{p["led"]}" opacity="0.9"/>'
            + f'<circle cx="13" cy="48" r="2.0" fill="{p["amber"]}" opacity="0.75"/>'
            + f'<circle cx="13" cy="57" r="2.0" fill="{p["subtle"]}" opacity="0.45"/>'
            + v_label(w - 13, h / 2, "FG · 004", p["muted"], size=6.8, op=0.68, rot=90)
            + corner_brackets(28, 7, w - 28, h - 7, 8, p["amber"], sw=1.2, op=0.45)
        )
    else:
        w, h = 560, 128
        fs = 22.5
        char_w = 13.7
        type_x, type_y = 66, 44
        divider_svg = f'<path d="M24 68H536" stroke="{p["divider"]}" stroke-width="1"/>'
        labels_svg = (
            f'<g class="lbl-a">'
            f'<circle cx="32" cy="98" r="3" fill="{p["led"]}"/>'
            f'<text x="44" y="94" fill="{p["ink_soft"]}" font-size="14" letter-spacing="2">世界線</text>'
            f'<text x="44" y="111" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.2">DIVERGENCE</text>'
            f'</g>'
            f'<g class="lbl-b">'
            f'<circle cx="32" cy="98" r="3" fill="{p["amber"]}"/>'
            f'<text x="44" y="94" fill="{p["amber"]}" font-size="14" letter-spacing="2">再現精度</text>'
            f'<text x="44" y="111" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.2">REPLAY ACC.</text>'
            f'</g>'
        )
        meter_svg = render_nixie_meter(primary_val, secondary_val, p, x0=354, y0=78, scale=0.71)
        chev = f'<path d="M28 26l9 9-9 9m11-18 9 9-9 9" fill="none" stroke="{p["amber"]}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
        flanks_svg = (
            f'<path d="M16 10V{h - 10}M{w - 16} 10V{h - 10}" stroke="{p["divider"]}" stroke-width="1" opacity="0.55"/>'
            + screw_svg(8.5, 22, 3.0, p, 30)
            + screw_svg(8.5, h - 22, 3.0, p, -35)
            + screw_svg(w - 8.5, 22, 3.0, p, 52)
            + screw_svg(w - 8.5, h - 22, 3.0, p, -20)
            + corner_brackets(19, 6, w - 19, h - 6, 7, p["amber"], sw=1.1, op=0.45)
        )

    clip_defs = []
    phrase_groups = []
    cursor_css = []
    for i, txt in enumerate(phrases):
        n_chars = len(txt)
        tw = round(n_chars * char_w)
        # Offset phase so phrase 0 starts fully typed & resting at t=0 (23% of 18s cycle)
        delay = round(-4.2 - i * 6.0, 2)
        clip_defs.append(
            f'<clipPath id="tp{i}"><rect x="0" y="0" width="{tw + 2}" height="74" class="ty{i}"/></clipPath>'
        )
        # Also ensure phrase 0 renders fully typed on initial paint before animations tick
        init_scale = "1" if i == 0 else "0"
        init_op = "1" if i == 0 else "0"
        init_tx = tw if i == 0 else 0
        cursor_css.append(
            f'.ty{i}{{transform:scaleX({init_scale});transform-origin:0 0;animation:type 18s steps({n_chars},end) {delay}s infinite}}'
            f'@keyframes cur{i}{{0%,1%{{transform:translateX(0)}}12%,29%{{transform:translateX({tw}px)}}33%,100%{{transform:translateX(0)}}}}'
            f'.c{i}{{transform:translateX({init_tx}px);animation:cur{i} 18s steps({n_chars},end) {delay}s infinite,show 18s linear {delay}s infinite;opacity:{init_op}}}'
        )
        phrase_groups.append(
            f'<g transform="translate({type_x} 0)">'
            f'<text x="0" y="{type_y}" fill="{p["ink"]}" font-size="{fs}" class="m" '
            f'clip-path="url(#tp{i})" textLength="{tw}" lengthAdjust="spacingAndGlyphs">{esc(txt)}</text>'
            f'<g class="c{i}"><rect x="4" y="{type_y - int(fs * 0.78)}" width="{max(9, int(fs * 0.44))}" '
            f'height="{int(fs * 0.88)}" rx="1.2" fill="{p["amber"]}" class="cursor"/></g>'
            f'</g>'
        )

    title = f"Hello, I’m Kur1ss. · Divergence {primary_val}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title">\n'
        f'<title id="title">{esc(title)}</title>\n'
        f'<style>\n{FONT_STYLE}\n'
        f'@keyframes blink{{0%,46%{{opacity:1}}54%,98%{{opacity:.16}}}}\n'
        f'@keyframes type{{0%,1%{{transform:scaleX(0)}}12%,29%{{transform:scaleX(1)}}33%,100%{{transform:scaleX(0)}}}}\n'
        f'@keyframes show{{0%,33.3%{{opacity:1}}33.34%,100%{{opacity:0}}}}\n'
        f'@keyframes nixie-roll{{'
        f'0%,50%{{transform:translateY(0)}}'
        f'53%{{transform:translateY(-48px)}}'
        f'56%{{transform:translateY(-96px)}}'
        f'59%,82%{{transform:translateY(-144px)}}'
        f'86%{{transform:translateY(-192px)}}'
        f'90%,100%{{transform:translateY(-240px)}}'
        f'}}\n'
        f'@keyframes lbl-a{{0%,52%,89%,100%{{opacity:1}}57%,84%{{opacity:0}}}}\n'
        f'@keyframes lbl-b{{0%,52%,89%,100%{{opacity:0}}57%,84%{{opacity:1}}}}\n'
        f'.cursor{{animation:blink 1.05s linear infinite}}\n'
        f'.lbl-a{{animation:lbl-a 16s ease-in-out infinite}}\n'
        f'.lbl-b{{opacity:0;animation:lbl-b 16s ease-in-out infinite}}\n'
        f'{"".join(cursor_css)}\n'
        f'@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important}}'
        f'.ty0{{transform:scaleX(1)!important}}.c0{{transform:translateX({round(len(phrases[0])*char_w)}px)!important;opacity:1!important}}'
        f'.lbl-a{{opacity:1!important}}.lbl-b{{opacity:0!important}}}}\n'
        f'</style>\n'
        f'<defs>\n'
        f'<filter id="nixie-glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="3.0"/></filter>\n'
        f'<linearGradient id="tube-bg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop stop-color="{p["tube_top"]}"/><stop offset="1" stop-color="{p["tube_bot"]}"/></linearGradient>\n'
        f'<pattern id="mesh" width="18" height="18" patternUnits="userSpaceOnUse">'
        f'<path d="M.5 18V.5H18" stroke="{p["grid"]}" stroke-opacity="{p["grid_opacity"]}" fill="none"/></pattern>\n'
        f'<clipPath id="nixie-win"><rect x="0" y="0" width="30" height="48"/></clipPath>\n'
        f'{"".join(clip_defs)}\n'
        f'</defs>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["surface"]}" stroke="{p["border"]}"/>\n'
        f'<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="11.5" fill="url(#mesh)"/>\n'
        f'<path d="M18 0.5H{w - 18}" stroke="{p["card_sheen"]}" stroke-opacity="{p["card_sheen_op"]}" stroke-width="1"/>\n'
        f'{chev}\n'
        f'{"".join(phrase_groups)}\n'
        f'{divider_svg}\n'
        f'{labels_svg}\n'
        f'{meter_svg}\n'
        f'{flanks_svg}\n'
        f'</svg>\n'
    )


# Project illustrations have no external fonts, scripts, or network dependencies.
def label(x, y, text, size, color, weight=500, *, mono=False, anchor="start", tracking=0):
    family = "m tab" if mono else "tab"
    return (f'<text x="{x}" y="{y}" fill="{color}" class="{family}" '
            f'font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" '
            f'letter-spacing="{tracking}">{esc(text)}</text>\n')


def box(x, y, width, height, fill, radius=0, attrs=""):
    return (f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="{radius}" fill="{fill}" {attrs}/>')


def stroke(d, color, size=1, attrs=""):
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{size}" '
            f'stroke-linejoin="round" stroke-linecap="round" {attrs}/>')


def group(content, attrs):
    return f'<g {attrs}>{content}</g>\n'


def panel(width, height, title, bg, tint, edge, body, css="", defs=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">
<title id="title">{esc(title)}</title>
<style>
{FONT_STYLE}
{css}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs>
<linearGradient id="pane" x2="1" y2=".18"><stop stop-color="{bg}"/><stop offset="1" stop-color="{tint}"/></linearGradient>
<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="{edge}"/></pattern>
<clipPath id="bounds"><rect x="1" y="1" width="{width-2}" height="{height-2}" rx="20"/></clipPath>
{defs}
</defs>
<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="20" fill="url(#pane)" stroke="{edge}" stroke-width="1.5"/>
<g clip-path="url(#bounds)">{body}</g>
</svg>
"""


def studio_art(light):
    """Four miniature workstations on a shared pixel-art desk."""
    night, outline = "#201e46", "#40355e" if light else "#090c25"
    glass, lip = "#211e48", "#c3b5f7"
    window = "#ffbd91" if light else "#feb68f"
    s = [box(6, 4, 374, 216, outline, 11), box(10, 8, 366, 208, "#676196", 8),
         box(14, 12, 358, 200, night, 5), box(22, 20, 342, 149, "url(#sky)", 3)]
    # City at dusk. The four consoles have staggered activity cycles.
    s.append('<circle cx="269" cy="81" r="45" fill="#ffe4ae"/>')
    for y in range(87, 123, 7):
        s.append(box(222, y, 94, 2, "#ffae91"))
    for x, y, w in [(24, 56, 51), (45, 52, 22), (118, 74, 52), (137, 70, 18),
                    (284, 50, 45), (301, 46, 16), (84, 34, 43)]:
        s.append(box(x, y, w, 3, "#fff1cf", 1, 'opacity=".6"'))
    for i, (x, y) in enumerate([(43,36),(83,62),(145,47),(200,35),(224,61),(339,39)]):
        s.append(stroke(f"M{x} {y-3}v6m-3 -3h6", "#fff4ca", 2,
                        f'class="twinkle" style="animation-delay:-{i * .7}s"'))
    for layer, color in enumerate(["#8c66a1", "#57467e", "#353260"]):
        for i in range(19):
            x = 22 + i * 18
            y = 72 + layer * 20 + (17*i+13*layer) % 41
            s.append(box(x, y, 18, 165-y, color))
            if i % 3 == 1:
                s.append(box(x+5, y-5, 9, 5, color))
            for k in range(3):
                s.append(box(x+4+k*4, y+5+(i+k)%3*6, 2, 3, window if (i+k)%2 else "#c8ace5"))
    s.append(stroke("M99 75L104 34L109 75M104 27V72M97 60H111M99 48H109M96 74L111 57M97 57L112 74", "#604272", 2))
    s.append(box(102,24,4,4,"#ffebba",1,'class="twinkle"'))
    for x in (22, 188, 356):
        s.extend([box(x, 20, 8, 140, glass),box(x+6, 20, 2, 140, "#78639b")])
    s.extend([box(22, 148, 342, 18, "#4e4779"), box(22, 154, 342, 31, "#8c76ab"),
              box(22, 154, 342, 4, "#edb4bb"), box(22, 184, 342, 5, "#5c4b83")])
    for i, (x, color, base) in enumerate([(42,"#ffad78","#a46079"),(121,"#83e7dd","#467886"),
                                         (200,"#c7b5ff","#7263a6"),(279,"#89bfff","#535995")]):
        console = [box(-2,47,67,7,night,3),box(21,32,21,16,outline,1),box(24,35,15,12,base),
                   box(11,44,41,6,outline,2),box(14,44,35,3,color,1),
                   box(-2,-2,67,44,outline,5),box(1,1,61,38,base,3),box(1,1,61,34,color,3),
                   box(5,5,53,26,night,2),box(8,7,47,21,"#29284b")]
        if i < 2:
            console += [stroke("M22 17l6 6 12-12",color,4)]
        else:
            console += [stroke("M14 12l6 5-6 5",color,2.5),box(25,20,14,2,color),
                        box(41,12,5,10,color,0,'class="twinkle"')]
        console += [box(51,33,5,2,"#fff9d7"),box(6,55,51,8,outline,2),box(7,54,49,6,lip,1)]
        for k in range(7):
            console.append(box(9+k*6,55,4,3,"#615889",0,f'class="key" style="animation-delay:-{(k+i)*.38:.2f}s"'))
        console += [box(61,54,7,8,"#f0d8fa",2),box(62,57,5,1,outline)]
        s.append(group("".join(console),f'transform="translate({x} 111)"'))
        s.append(stroke(f"M{x+31} 190v10H193",base,2.4))
        s.append(stroke(f"M{x+31} 190v10H193",color,2.8,
                         f'pathLength="100" stroke-dasharray="14 150" class="packet" style="animation-delay:-{i*.64}s"'))
    s += [box(183,194,20,13,"#aa8af9",3),box(187,197,12,7,"#fff2cb",2,'class="twinkle"')]
    return "".join(s)


def render_hub(snap, theme, mobile):
    light = theme == "light"
    w,h = (560, 400) if mobile else (960, 274)
    body = "#19172f" if light else "#fcf8ff"
    muted = "#504869" if light else "#d0c9e9"
    accent = "#6746b9" if light else "#c9afff"
    bg,tint,edge = (("#fcfaff","#e9dffc","#cbc0e7") if light else
                    ("#181728","#2d2352","#514477"))
    s = [box(0,0,w,h,"url(#dots)",0,'opacity=".48"')]
    if mobile:
        s += [label(24,39,"01   /   DEVELOPER TOOLS",18,accent,700,mono=True,tracking=1.1),
              label(24,104,"Agent Hub",58,body,750,tracking=-2.3),
              label(25,144,"TypeScript  ·  React  ·  Electron",20,muted,mono=True)]
        pos = "translate(86 157) scale(1)"
    else:
        s += [label(35,46,"01   /   DEVELOPER TOOLS",16,accent,700,mono=True,tracking=1.8),
              label(32,123,"Agent Hub",66,body,760,tracking=-2.8),
              label(36,169,"A desktop studio for coding agents.",25,muted),
              label(36,235,"TypeScript  ·  React  ·  Electron",19,accent,600,mono=True)]
        pos = "translate(510 24)"
    s += [group(studio_art(light),f'transform="{pos}"'),
          stroke(f"M{w-46} 46l20-20m-17 0h17v17",accent,2.8)]
    defs = ('<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#7257bd"/>'
            '<stop offset=".42" stop-color="#ed92ad"/><stop offset=".72" stop-color="#ffb771"/>'
            '<stop offset="1" stop-color="#ffdb97"/></linearGradient>')
    css = """
@keyframes twinkle{0%,100%{opacity:1}50%{opacity:.26}}
@keyframes key{0%,30%,70%,100%{fill:#615889}51%{fill:#fff}}
@keyframes packet{from{stroke-dashoffset:14}to{stroke-dashoffset:-150}}
.twinkle{animation:twinkle 2.6s ease-in-out infinite}
.key{animation:key 3s steps(2,end) infinite}
.packet{animation:packet 3.4s linear infinite}
"""
    return panel(w,h,"Agent Hub · A desktop studio for coding agents",bg,tint,edge,"".join(s),css,defs)


def accuracy(value):
    return f"{value:.1%}" if value is not None else "—"


def render_csmpa(snap, theme, mobile):
    c = snap["csmpa"]
    light = theme == "light"
    w,h = (560,400) if mobile else (960,274)
    body = "#301f17" if light else "#fff3db"
    muted = "#624632" if light else "#e8d6c9"
    accent = "#a14013" if light else "#ffb77e"
    bg,tint,edge = (("#fffaf2","#ffdfca","#e2baa1") if light else
                    ("#1d1921","#48262a","#754539"))
    s = [box(0,0,w,h,"url(#dots)",0,'opacity=".43"')]
    if mobile:
        s += [label(24,39,"02   /   APPLIED ML",18,accent,700,mono=True,tracking=1.1),
              label(24,104,"CSMPA",58,body,750,tracking=-2.3),
              label(25,144,"Python  ·  SQLite  ·  Logistic regression",20,muted,mono=True)]
        pos = "translate(86 157) scale(1)"
    else:
        s += [label(35,46,"02   /   APPLIED ML",16,accent,700,mono=True,tracking=1.8),
              label(32,123,"CSMPA",66,body,760,tracking=-2.8),
              label(36,169,"How predictable is a CS2 match?",25,muted),
              label(36,235,"Python  ·  SQLite  ·  Logistic regression",18,accent,600,mono=True)]
        pos = "translate(510 24)"
    b = [box(6,4,374,216,"#271f29",12),box(10,8,366,207,"#83605b",9),
         box(13,11,360,201,"#201d29",7),box(21,19,344,185,"#110f1a",4),
         label(34,43,"MATCH ACCURACY",15,"#ffbf8e",700,mono=True,tracking=1.2),
         label(351,43,c['generated_at'],14,"#c4ac9e",500,mono=True,anchor="end"),
         stroke("M33 55H351","#5c4042"),
         stroke("M33 55H351","#ffb879",2,'class="scan" pathLength="100" stroke-dasharray="16 130"')]
    for i,(name,key,color) in enumerate([("Replay","replay","#ffb875"),("Pre-match","prosp","#86e4ce")]):
        y = 66 + 68*i
        b.extend([label(33,y+20,name,20,"#fff0db",650),
                  label(33,y+42,f'{c[key+"_n"]:,} matches',15,"#c8babb",mono=True)])
        digits = accuracy(c[key+"_acc"]).replace('100.0%', '100%').rjust(5)
        for j,digit in enumerate(digits):
            x = 162+39*j
            b += [box(x,y,35,53,"#2b2732",4),box(x,y,35,26,"#38313b",4),
                  label(x+17.5,y+38,digit,34,color,700,mono=True,anchor="middle"),
                  stroke(f"M{x} {y+26.5}h35","#100c15",1.4,'opacity=".74"')]
    s += [group("".join(b),f'transform="{pos}"'),
          stroke(f"M{w-46} 46l20-20m-17 0h17v17",accent,2.8)]
    return panel(w,h,"CSMPA · Replay and pre-match accuracy",bg,tint,edge,"".join(s),
                 "@keyframes scan{from{stroke-dashoffset:16}to{stroke-dashoffset:-130}}.scan{animation:scan 5.8s linear infinite}")


def render_lab_notes(snap, theme, mobile):
    """A reliability plot and matched-cohort scores, with no shared denominator."""
    p,c = PALETTES[theme], snap["csmpa"]
    ink, muted, accent, rule = p["ink"],p["muted"],p["amber_hi"],p["divider"]
    w,h = (560,776) if mobile else (960,394)
    s = [label(28,36,"MODEL CHECKS",18,accent,700,mono=True,tracking=1.4),
         label(w-28,36,c["generated_at"],16,muted,mono=True,anchor="end"),
         stroke(f"M26 54H{w-26}",rule)]
    chart = [label(0,21,"Calibration",23,ink,700),
             label(0,46,f'{c["benchmark_revision"]}  ·  n={c["calib_n"]}',15,muted,mono=True)]
    # Include all observations even when an observed win rate falls below 50%.
    bins = c.get("calibration", [])
    low = min([.5] + [math.floor(10*min(b["actual"], b["predicted"]))/10 for b in bins])
    def px(rate):
        return 52 + 312*(rate-low)/(1-low)
    def py(rate):
        return 245 - 154*(rate-low)/(1-low)
    for i in range(6):
        rate = low+(1-low)*i/5
        x,y = px(rate),py(rate)
        chart += [stroke(f"M52 {y:.1f}H364M{x:.1f} 91V245",rule,1,'opacity=".68"'),
                  label(45,round(y)+5,f'{rate:.0%}',14,muted,mono=True,anchor="end"),
                  label(round(x),266,f'{rate:.0%}',14,muted,mono=True,anchor="middle")]
    chart += [label(0,76,"Observed wins",15,muted),label(208,292,"Predicted win probability",16,muted,anchor="middle"),
              stroke("M52 245L364 91",muted,1.6,'stroke-dasharray="4 5"')]
    line = " ".join(f'{px(b["predicted"]):.1f},{py(b["actual"]):.1f}' for b in bins)
    if line:
        chart.append(f'<polyline points="{line}" fill="none" stroke="{accent}" stroke-width="2.6"/>')
    for b in bins:
        x,y = px(b["predicted"]),py(b["actual"])
        r = max(4,min(8,math.sqrt(b["n"])*.55))
        chart.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{accent}" stroke="{p["surface"]}" stroke-width="1.6"/>')
    rows = [("Current","replay"),("Equal weights","equal"),("VRS","vrs"),("Previous","prev")]
    score = [label(0,21,"BO3 / BO5 replay",23,ink,700),
             label(0,46,f'{c["revision"]}  ·  n={c["replay_n"]}',15,muted,mono=True)]
    for x,head in [(235,"Accuracy"),(328,"Log loss"),(407,"Brier")]:
        score.append(label(x,85,head,15,muted,600,mono=True,anchor="end"))
    for i,(name,key) in enumerate(rows):
        y=119+i*34
        color = accent if i==0 else ink
        score += [stroke(f"M0 {y-23}H407",rule),label(0,y,name,17,color,600)]
        for x,val in [(235,accuracy(c[key+"_acc"])),(328,f'{c[key+"_ll"]:.3f}'),(407,f'{c[key+"_brier"]:.3f}')]:
            score.append(label(x,y,val,17,color,600,mono=True,anchor="end"))
    score += [stroke("M0 237H407",rule),
              label(0,265,f'Pre-match log loss  ·  n={c["prosp_n"]}',16,muted,600),
              label(0,291,f'Model  {c["prosp_ll"]:.3f}     /     Elo  {c["prosp_elo_ll"]:.3f}'
                    if None not in (c["prosp_ll"],c["prosp_elo_ll"]) else "Awaiting results",18,p["teal"],700,mono=True)]
    if mobile:
        s += [group("".join(chart),'transform="translate(56 74) scale(1.16)"'),
              group("".join(score),'transform="translate(39 422) scale(1.16)"')]
    else:
        s += [group("".join(chart),'transform="translate(36 74)"'),
              stroke("M461 78V365",rule),
              group("".join(score),'transform="translate(505 74)"')]
    return panel(w,h,"CSMPA · Calibration, replay benchmarks and prospective log loss",
                 p["surface"],p["surface"],p["border"],"".join(s))


def render_activity(snap: dict[str, Any], theme: str, mobile: bool) -> str:
    p = PALETTES[theme]
    ct = snap["contributions"]
    all_days = ct["days"]
    heat = p["heat"]

    weeks_to_show = 26 if mobile else 53
    # Build Sunday-aligned week columns
    parsed = [(dt.date.fromisoformat(d["date"]), d["count"], d["level"]) for d in all_days]
    # Align start to Sunday
    first_date = parsed[0][0]
    days_since_sun = (first_date.weekday() + 1) % 7
    grid_start = first_date - dt.timedelta(days=days_since_sun)
    by_date = {d: (cnt, lvl) for d, cnt, lvl in parsed}
    last_date = parsed[-1][0]
    total_weeks = ((last_date - grid_start).days // 7) + 1
    start_week = max(0, total_weeks - weeks_to_show)

    if not mobile:
        w, h = 960, 202
        cell, gap = 12.6, 3.5
        ox, oy = 62, 54
        header = (
            f'<text x="34" y="29" fill="{p["amber"]}" font-size="14" class="m" letter-spacing="1.4" font-weight="600">'
            f'ACTIVITY   /   12 MONTHS</text>'
            f'<text x="{w - 34}" y="29" fill="{p["ink_soft"]}" font-size="13.5" class="m tab" text-anchor="end">'
            f'{ct["total"]} contributions  ·  {ct["active_days"]} active days  ·  peak {ct["peak_count"]}/day</text>'
        )
        foot_left = f'Synced {esc(snap.get("synced_at", ""))} UTC  ·  GitHub public contributions'
        sprockets = "".join(
            f'<rect x="9" y="{24 + i * 22}" width="7" height="10" rx="2.2" fill="{p["canvas"]}" stroke="{p["border"]}" stroke-width="0.9"/>'
            f'<rect x="{w - 16}" y="{24 + i * 22}" width="7" height="10" rx="2.2" fill="{p["canvas"]}" stroke="{p["border"]}" stroke-width="0.9"/>'
            for i in range(7)
        )
        flanks = (
            sprockets
            + f'<path d="M24 14V{h - 14}M{w - 24} 14V{h - 14}" stroke="{p["divider"]}" stroke-width="0.9" stroke-dasharray="2 4" opacity="0.65"/>'
        )
    else:
        w, h = 560, 222
        cell, gap = 14.8, 3.6
        ox, oy = 42, 54
        header = (
            f'<text x="28" y="28" fill="{p["amber"]}" font-size="17" class="m" letter-spacing="1.3" font-weight="600">'
            f'ACTIVITY · 26 WEEKS</text>'
            f'<text x="{w - 28}" y="28" fill="{p["ink_soft"]}" font-size="16" class="m tab" text-anchor="end">'
            f'{ct["total"]}/yr · peak {ct["peak_count"]}/d</text>'
        )
        foot_left = f'Synced {esc(snap.get("synced_at", ""))} UTC'
        sprockets = "".join(
            f'<rect x="7" y="{28 + i * 28}" width="6" height="9" rx="2" fill="{p["canvas"]}" stroke="{p["border"]}" stroke-width="0.85"/>'
            f'<rect x="{w - 13}" y="{28 + i * 28}" width="6" height="9" rx="2" fill="{p["canvas"]}" stroke="{p["border"]}" stroke-width="0.85"/>'
            for i in range(6)
        )
        flanks = (
            sprockets
            + f'<path d="M20 14V{h - 14}M{w - 20} 14V{h - 14}" stroke="{p["divider"]}" stroke-width="0.9" stroke-dasharray="2 4" opacity="0.6"/>'
        )

    step = cell + gap
    rects = []
    month_labels = []
    last_label_x = -999.0
    prev_month = None
    for wi, wk in enumerate(range(start_week, total_weeks)):
        col_x = ox + wi * step
        wk_start = grid_start + dt.timedelta(days=wk * 7)
        # Month label on first appearance of a month
        for dow in range(7):
            cur = wk_start + dt.timedelta(days=dow)
            if cur > last_date:
                continue
            if dow == 0 and cur.month != prev_month and (col_x - last_label_x) >= 34:
                month_labels.append(
                    f'<text x="{col_x:.1f}" y="{oy - 8}" fill="{p["muted"]}" font-size="12.5" class="m">'
                    f'{MONTH_NAMES[cur.month]}</text>'
                )
                last_label_x = col_x
                prev_month = cur.month
            elif prev_month is None and cur.month != prev_month:
                prev_month = cur.month
            cnt, lvl = by_date.get(cur, (0, 0))
            lvl = max(0, min(4, lvl))
            cy = oy + dow * step
            cls = f' class="pk"' if lvl == 4 else ""
            delay_attr = f' style="animation-delay:{-(wi % 7) * 0.45:.2f}s"' if lvl == 4 else ""
            rects.append(
                f'<rect x="{col_x:.1f}" y="{cy:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2.6" '
                f'fill="{heat[lvl]}" stroke="{p["heat_stroke"]}" stroke-width="0.6"{cls}{delay_attr}>'
                f'<title>{cur.isoformat()}: {cnt} contributions</title></rect>'
            )

    day_ticks = ""
    if not mobile:
        for dow, lbl in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
            day_ticks += (
                f'<text x="{ox - 8}" y="{oy + dow * step + cell * 0.78:.1f}" fill="{p["subtle"]}" '
                f'font-size="9.5" class="m" text-anchor="end">{lbl}</text>'
            )

    # Bottom legend with clear separation below the Saturday row
    ly = h - 15
    lx_end = w - (34 if not mobile else 28)
    swatches = []
    for i, hc in enumerate(heat):
        sx = lx_end - 44 - (4 - i) * 14
        swatches.append(f'<rect x="{sx}" y="{ly - 9}" width="10" height="10" rx="2" fill="{hc}"/>')
    legend = (
        f'<text x="{lx_end - 110}" y="{ly}" fill="{p["subtle"]}" font-size="12" class="m" text-anchor="end">Less</text>'
        f'{"".join(swatches)}'
        f'<text x="{lx_end}" y="{ly}" fill="{p["subtle"]}" font-size="12" class="m" text-anchor="end">More</text>'
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title">\n'
        f'<title id="title">GitHub contribution heatmap: {ct["total"]} contributions in the last year.</title>\n'
        f'<style>{FONT_STYLE}\n'
        f'@keyframes pk{{0%,100%{{opacity:1}}50%{{opacity:.72}}}}\n'
        f'.pk{{animation:pk 3.8s ease-in-out infinite}}\n'
        f'@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important}}}}\n'
        f'</style>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{p["surface"]}" stroke="{p["border"]}"/>\n'
        f'<path d="M18 0.5H{w - 18}" stroke="{p["card_sheen"]}" stroke-opacity="{p["card_sheen_op"]}" stroke-width="1"/>\n'
        f'{flanks}\n'
        f'{header}\n'
        f'{"".join(month_labels)}\n'
        f'{day_ticks}\n'
        f'{"".join(rects)}\n'
        f'<text x="{34 if not mobile else 28}" y="{ly}" fill="{p["subtle"]}" font-size="9.5" class="m">{foot_left}</text>\n'
        f'{legend}\n'
        f'</svg>\n'
    )


def build_wave_path(days: list[dict[str, Any]], x_start: float, x_end: float, mid_y: float, max_amp: float) -> str:
    """Build a crisp oscilloscope waveform whose peaks reflect real last-60-day contributions."""
    window = days[-60:]
    if not window:
        return f"M{x_start:.1f} {mid_y:.1f}H{x_end:.1f}"
    max_c = max(max(d["count"] for d in window), 1)
    n = len(window)
    dx = (x_end - x_start) / (n - 1)
    pts: list[tuple[float, float]] = []
    for i, d in enumerate(window):
        x = x_start + i * dx
        c = d["count"]
        # Quiet days keep a delicate baseline carrier; active days produce crisp ECG/oscilloscope excursions
        sign = 1 if (i % 2 == 0) else -1
        if c == 0:
            amp = 1.6 * math.sin(i * 1.15)
        else:
            amp = sign * max(6.5, math.sqrt(c / max_c) * max_amp)
        pts.append((x, mid_y - amp))

    segs = [f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"]
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        cx = (x0 + x1) * 0.5
        segs.append(f"C{cx:.1f} {y0:.1f} {cx:.1f} {y1:.1f} {x1:.1f} {y1:.1f}")
    return " ".join(segs)


def render_signal(snap: dict[str, Any], theme: str, mobile: bool) -> str:
    p = PALETTES[theme]
    days = snap["contributions"]["days"]
    synced = snap.get("synced_at", "")

    if not mobile:
        w, h = 960, 82
        wave_d = build_wave_path(days, 42, 676, 41, 29)
        grid_w = 668
        grid_x = 26
        mid_line = '<path d="M42 41H676" stroke="{}" stroke-dasharray="1 5"/>'.format(p["crt_base"])
        right_svg = (
            f'<path d="M708 20V62" stroke="{p["divider"]}"/>'
            f'<text x="734" y="42" class="m" font-size="18.5" letter-spacing="0.4" fill="{p["sig_text"]}">El Psy Kongroo.</text>'
            f'<text x="734" y="59" class="m" font-size="9.5" letter-spacing="1.2" fill="{p["subtle"]}">60D SIGNAL · {esc(synced)}</text>'
        )
        grid_y = 17
        flanks = (
            f'<rect x="1" y="1" width="22" height="{h - 2}" rx="10" fill="{p["surface_alt"]}" opacity="0.7"/>'
            f'<path d="M23 8V{h - 8}" stroke="{p["divider"]}" stroke-width="1"/>'
            f'<rect x="{w - 23}" y="1" width="22" height="{h - 2}" rx="10" fill="{p["surface_alt"]}" opacity="0.7"/>'
            f'<path d="M{w - 23} 8V{h - 8}" stroke="{p["divider"]}" stroke-width="1"/>'
            + screw_svg(12, 18, 3.8, p, 24)
            + screw_svg(12, h - 18, 3.8, p, -42)
            + screw_svg(w - 12, 18, 3.8, p, 60)
            + screw_svg(w - 12, h - 18, 3.8, p, -16)
            + v_label(12, h / 2, "CH-1", p["subtle"], size=6.2, op=0.65, rot=-90)
            + v_label(w - 12, h / 2, "EPK", p["amber"], size=6.2, op=0.72, rot=90)
            + corner_brackets(27, 7, w - 27, h - 7, 7, p["amber"], sw=1.15, op=0.42)
        )
    else:
        w, h = 560, 102
        wave_d = build_wave_path(days, 30, 530, 36, 22)
        grid_w = 524
        grid_x = 18
        mid_line = '<path d="M30 36H530" stroke="{}" stroke-dasharray="1 5"/>'.format(p["crt_base"])
        right_svg = (
            f'<path d="M24 66H536" stroke="{p["divider"]}" stroke-width="1"/>'
            f'<text x="280" y="88" class="m" font-size="20" letter-spacing="0.6" fill="{p["sig_text"]}" text-anchor="middle">'
            f'El Psy Kongroo.   <tspan fill="{p["subtle"]}" font-size="10.5">·  60D SIGNAL</tspan></text>'
        )
        grid_y = 12
        flanks = (
            screw_svg(10, 18, 2.8, p, 22)
            + screw_svg(10, h - 18, 2.8, p, -40)
            + screw_svg(w - 10, 18, 2.8, p, 52)
            + screw_svg(w - 10, h - 18, 2.8, p, -18)
            + corner_brackets(19, 6, w - 19, h - 6, 7, p["amber"], sw=1.1, op=0.42)
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="title">\n'
        f'<title id="title">El Psy Kongroo. — oscilloscope trace modulated by last 60 days of GitHub contributions.</title>\n'
        f'<style>{FONT_STYLE}\n'
        f'.pulse{{stroke-dashoffset:-443;animation:sweep 6.2s linear infinite}}\n'
        f'.tip{{stroke-dashoffset:-547;animation:tip 6.2s linear infinite}}\n'
        f'@keyframes sweep{{from{{stroke-dashoffset:108}}to{{stroke-dashoffset:-1004}}}}\n'
        f'@keyframes tip{{from{{stroke-dashoffset:4}}to{{stroke-dashoffset:-1108}}}}\n'
        f'@media (prefers-reduced-motion:reduce){{.pulse,.tip{{animation:none}}}}\n'
        f'</style>\n'
        f'<defs>\n'
        f'<pattern id="crt-grid" width="48" height="48" y="{grid_y}" patternUnits="userSpaceOnUse">'
        f'<path d="M0 .5H48M.5 0V48" stroke="{p["crt_grid_major"]}"/>'
        f'<path d="M0 12.5H48M0 24.5H48M0 36.5H48M12.5 0V48M24.5 0V48M36.5 0V48" stroke="{p["crt_grid_minor"]}"/>'
        f'</pattern>\n'
        f'<linearGradient id="vg" x2="0" y2="1">'
        f'<stop stop-color="{p["surface"]}"/><stop offset=".5" stop-color="{p["surface"]}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{p["surface"]}"/></linearGradient>\n'
        f'<linearGradient id="hg">'
        f'<stop stop-color="{p["surface"]}"/><stop offset=".12" stop-color="{p["surface"]}" stop-opacity="0"/>'
        f'<stop offset=".86" stop-color="{p["surface"]}" stop-opacity="0"/><stop offset="1" stop-color="{p["surface"]}"/></linearGradient>\n'
        f'<linearGradient id="phosphor">'
        f'<stop stop-color="{p["crt_phos_a"]}"/><stop offset=".52" stop-color="{p["crt_phos_b"]}"/>'
        f'<stop offset="1" stop-color="{p["crt_phos_a"]}"/></linearGradient>\n'
        f'<filter id="bloom" filterUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}">'
        f'<feGaussianBlur stdDeviation="3.0"/></filter>\n'
        f'<path id="wave" pathLength="1000" d="{wave_d}"/>\n'
        f'</defs>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["surface"]}" stroke="{p["border"]}"/>\n'
        f'<g transform="translate({grid_x} 1)">'
        f'<rect width="{grid_w}" height="{h - 16 if mobile else h - 2}" fill="url(#crt-grid)"/>'
        f'<rect width="{grid_w}" height="{h - 16 if mobile else h - 2}" fill="url(#vg)"/>'
        f'<rect width="{grid_w}" height="{h - 16 if mobile else h - 2}" fill="url(#hg)"/>'
        f'</g>\n'
        f'{mid_line}\n'
        f'<g fill="none" stroke-linejoin="round" stroke-linecap="round">\n'
        f'<use xlink:href="#wave" stroke="url(#phosphor)" stroke-width="1.5"/>\n'
        f'<g class="pulse">'
        f'<use xlink:href="#wave" stroke="{p["crt_pulse_outer"]}" stroke-opacity="0.72" stroke-width="1.7" stroke-dasharray="104 1200"/>'
        f'<use xlink:href="#wave" stroke="{p["crt_pulse_glow"]}" stroke-width="6" stroke-dasharray="0 78 26 1200" filter="url(#bloom)"/>'
        f'<use xlink:href="#wave" stroke="{p["crt_pulse_mid"]}" stroke-width="2" stroke-dasharray="0 58 46 1200"/>'
        f'<use xlink:href="#wave" stroke="{p["crt_pulse_core"]}" stroke-width="1.9" stroke-dasharray="0 91 13 1200"/>'
        f'</g>\n'
        f'<use xlink:href="#wave" class="tip" stroke="{p["crt_tip"]}" stroke-width="3.8" stroke-dasharray=".2 1200"/>\n'
        f'</g>\n'
        f'{right_svg}\n'
        f'{flanks}\n'
        f'</svg>\n'
    )


def asset_name(base: str, theme: str, mobile: bool) -> str:
    suffix = ("-sm" if mobile else "") + ("-light" if theme == "light" else "")
    return f"{base}{suffix}.svg"


def generate_all(snap: dict[str, Any]) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "lab-console": render_terminal,
        "agent-hub": render_hub,
        "csmpa-scoreboard": render_csmpa,
        "calibration": render_lab_notes,
        "contributions": render_activity,
        "oscilloscope": render_signal,
    }
    count = 0
    for name, fn in builders.items():
        for theme in ("dark", "light"):
            for mobile in (False, True):
                out = ASSETS_DIR / asset_name(name, theme, mobile)
                out.write_text(fn(snap, theme, mobile), encoding="utf-8")
                count += 1
    print(f"Rendered {count} SVG assets into {ASSETS_DIR}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="Refresh data/snapshot.json from live APIs first")
    args = parser.parse_args()

    snap = load_snapshot()
    if args.fetch or not snap:
        snap = refresh_snapshot(snap)
    generate_all(snap)


if __name__ == "__main__":
    main()
