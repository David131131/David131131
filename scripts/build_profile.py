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
import urllib.error
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
DATA_DIR = ROOT / "data"
ART_DIR = pathlib.Path(__file__).resolve().parent / "art"
SNAPSHOT_PATH = DATA_DIR / "snapshot.json"

USER = "David131131"
METRICS_URL = "https://raw.githubusercontent.com/David131131/CSMPA/main/web/data/metrics.json"
REPOS_URL = f"https://api.github.com/users/{USER}/repos?per_page=100"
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
        "subtle": "#6f7d96",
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
        "card_edge": "rgba(255,255,255,0.13)",
        "card_sheen": "#ffffff",
        "card_sheen_op": "0.18",
        "fade_color": "#121620",
        "pill_bg": "#1a2030",
        "pill_border": "#364056",
        "csmpa_bg0": "#301d1d",
        "csmpa_bg1": "#121620",
        "csmpa_bg2": "#10141d",
        "csmpa_accent": "#ffa366",
        "csmpa_axis": "#553a37",
        "csmpa_diag": "#be896e",
        "csmpa_dot_a": "#bccee9",
        "csmpa_dot_b": "#ffaf78",
        "csmpa_curve_glow": "#ff582e",
        "csmpa_curve": "#ff965c",
        "csmpa_trace": "#fff7cc",
        "csmpa_label": "#bdacaa",
        "csmpa_area": "#ff7a3d",
        "csmpa_area_op": "0.13",
        "party_bg0": "#251e4b",
        "party_bg1": "#121620",
        "party_bg2": "#10141d",
        "party_accent": "#c7aeff",
        "desktop_bg0": "#38212c",
        "desktop_bg1": "#121620",
        "desktop_bg2": "#10141d",
        "desktop_accent": "#ff9c9e",
        "bar_track": "#1b2231",
        "bar_muted": "#465169",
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
        "subtle": "#83786d",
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
        "card_edge": "rgba(38,28,18,0.12)",
        "card_sheen": "#ffffff",
        "card_sheen_op": "0.75",
        "fade_color": "#fbf8f3",
        "pill_bg": "#f3ece1",
        "pill_border": "#d6cbbd",
        "csmpa_bg0": "#fcede3",
        "csmpa_bg1": "#fbf8f3",
        "csmpa_bg2": "#fbf8f3",
        "csmpa_accent": "#c24b16",
        "csmpa_axis": "#ccb8aa",
        "csmpa_diag": "#b07f66",
        "csmpa_dot_a": "#4a6fa5",
        "csmpa_dot_b": "#d96b34",
        "csmpa_curve_glow": "#ff7a3d",
        "csmpa_curve": "#c94c14",
        "csmpa_trace": "#ffe4b5",
        "csmpa_label": "#73635a",
        "csmpa_area": "#e06d34",
        "csmpa_area_op": "0.11",
        "party_bg0": "#efeafe",
        "party_bg1": "#fbf8f3",
        "party_bg2": "#fbf8f3",
        "party_accent": "#5b41b8",
        "desktop_bg0": "#fcecef",
        "desktop_bg1": "#fbf8f3",
        "desktop_bg2": "#fbf8f3",
        "desktop_accent": "#b63b54",
        "bar_track": "#ebe3d7",
        "bar_muted": "#aea293",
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
    snap["synced_at"] = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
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
        repos_list = json.loads(fetch_text(REPOS_URL))
        repos: dict[str, Any] = {}
        for r in repos_list:
            name = r.get("name")
            if not name:
                continue
            lic = r.get("license")
            repos[name] = {
                "stars": int(r.get("stargazers_count", 0)),
                "forks": int(r.get("forks_count", 0)),
                "license": lic.get("spdx_id") if isinstance(lic, dict) else None,
                "pushed_at": (r.get("pushed_at") or "")[:10],
            }
        snap["repos"] = repos
        print("Fetched repo metadata OK")
    except Exception as exc:  # pragma: no cover - network fallback
        errors.append(f"repos: {exc}")

    try:
        contrib_html = fetch_text(CONTRIBUTIONS_URL)
        snap["contributions"] = parse_contributions(contrib_html)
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

    phrases = [
        ("Hello, I’m Kur1ss.", 18),
        ("How do models learn?", 20),
        ("One more experiment...", 22),
    ]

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
            f'<text x="668" y="42" fill="{p["amber"]}" font-size="15.5" text-anchor="end" letter-spacing="2">予測精度</text>'
            f'<text x="668" y="62" fill="{p["muted"]}" font-size="11" class="m" text-anchor="end" letter-spacing="1.2">CSMPA ACC.</text>'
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
            f'<text x="44" y="94" fill="{p["amber"]}" font-size="14" letter-spacing="2">予測精度</text>'
            f'<text x="44" y="111" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.2">CSMPA ACC.</text>'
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
    for i, (txt, n_chars) in enumerate(phrases):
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
        f'.ty0{{transform:scaleX(1)!important}}.c0{{transform:translateX({round(phrases[0][1]*char_w)}px)!important;opacity:1!important}}'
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


def render_telemetry(snap: dict[str, Any], theme: str, mobile: bool) -> str:
    p = PALETTES[theme]
    c = snap["csmpa"]
    ct = snap["contributions"]
    cells = [
        ("01 · BASE", "New York, NY", "NYU · First-year DS", p["ink"], False),
        (
            "02 · CSMPA REPLAY",
            f'{c["replay_acc"] * 100:.1f}%',
            f'{c["replay_n"]} BO3/BO5 · Brier {c["replay_brier"]:.3f}',
            p["amber"],
            False,
        ),
        (
            "03 · LIVE RECORD",
            f'{c["prosp_acc"] * 100:.1f}%',
            f'n={c["prosp_n"]} · LL {c["prosp_ll"]:.3f} vs Elo {c["prosp_elo_ll"]:.3f}',
            p["teal"],
            True,
        ),
        (
            "04 · ACTIVITY",
            f'{ct["total"]}',
            f'{ct["active_days"]} active days · {ct["last_30"]} in 30d',
            p["ink"],
            False,
        ),
    ]

    if not mobile:
        w, h = 960, 82
        pad_x = 18
        cw = (w - 2 * pad_x) / 4
        inner = []
        for i, (label, val, sub, color, pulse) in enumerate(cells):
            x = pad_x + i * cw
            if i > 0:
                inner.append(f'<path d="M{x:.1f} 16V{h - 16}" stroke="{p["divider"]}" stroke-width="1"/>')
            dot = ""
            tx = x + 20
            if pulse:
                dot = (
                    f'<circle cx="{tx + 3:.1f}" cy="22.5" r="3" fill="{p["led"]}" class="pulse-dot"/>'
                    f'<circle cx="{tx + 3:.1f}" cy="22.5" r="6" fill="none" stroke="{p["led"]}" stroke-width="1" class="pulse-ring"/>'
                )
                label_x = tx + 13
            else:
                label_x = tx
            inner.append(
                f'{dot}'
                f'<text x="{label_x:.1f}" y="26" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.2">{esc(label)}</text>'
                f'<text x="{tx:.1f}" y="53" fill="{color}" font-size="22.5" font-weight="700" class="tab">{esc(val)}</text>'
                f'<text x="{tx:.1f}" y="70" fill="{p["subtle"]}" font-size="11.0" class="m tab">{esc(sub)}</text>'
            )
        flanks = (
            side_ruler_ticks(1, 14, h - 14, 4.5, 9, p["muted"], direction=1, op=0.45)
            + side_ruler_ticks(w - 1, 14, h - 14, 4.5, 9, p["muted"], direction=-1, op=0.45)
            + f'<rect x="1" y="{h/2 - 9:.1f}" width="3.5" height="18" rx="1" fill="{p["amber"]}" opacity="0.85"/>'
            + f'<rect x="{w - 4.5}" y="{h/2 - 9:.1f}" width="3.5" height="18" rx="1" fill="{p["amber"]}" opacity="0.85"/>'
            + crosshair_svg(12, 10, 2.2, p["subtle"], op=0.45)
            + crosshair_svg(w - 12, h - 10, 2.2, p["subtle"], op=0.45)
        )
    else:
        w, h = 560, 158
        cw, ch = w / 2, h / 2
        inner = [
            f'<path d="M{cw:.1f} 14V{h - 14}" stroke="{p["divider"]}" stroke-width="1"/>',
            f'<path d="M18 {ch:.1f}H{w - 18}" stroke="{p["divider"]}" stroke-width="1"/>',
        ]
        for i, (label, val, sub, color, pulse) in enumerate(cells):
            col, row = i % 2, i // 2
            x, y = col * cw + 24, row * ch
            dot = ""
            label_x = x
            if pulse:
                dot = (
                    f'<circle cx="{x + 3:.1f}" cy="{y + 22.5:.1f}" r="3" fill="{p["led"]}" class="pulse-dot"/>'
                    f'<circle cx="{x + 3:.1f}" cy="{y + 22.5:.1f}" r="6" fill="none" stroke="{p["led"]}" stroke-width="1" class="pulse-ring"/>'
                )
                label_x = x + 13
            inner.append(
                f'{dot}'
                f'<text x="{label_x:.1f}" y="{y + 26:.1f}" fill="{p["muted"]}" font-size="10.8" class="m" letter-spacing="1.1">{esc(label)}</text>'
                f'<text x="{x:.1f}" y="{y + 52:.1f}" fill="{color}" font-size="22" font-weight="700" class="tab">{esc(val)}</text>'
                f'<text x="{x:.1f}" y="{y + 68:.1f}" fill="{p["subtle"]}" font-size="11" class="m tab">{esc(sub)}</text>'
            )
        flanks = (
            side_ruler_ticks(1, 18, h - 18, 6.0, 7, p["muted"], direction=1, op=0.40)
            + side_ruler_ticks(w - 1, 18, h - 18, 6.0, 7, p["muted"], direction=-1, op=0.40)
            + f'<rect x="1" y="{h/2 - 8:.1f}" width="3" height="16" rx="1" fill="{p["amber"]}" opacity="0.82"/>'
            + f'<rect x="{w - 4}" y="{h/2 - 8:.1f}" width="3" height="16" rx="1" fill="{p["amber"]}" opacity="0.82"/>'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title">\n'
        f'<title id="title">Lab telemetry: NYU DS, CSMPA {c["replay_acc"]*100:.1f}% replay, {c["prosp_acc"]*100:.1f}% live, {ct["total"]} contributions.</title>\n'
        f'<style>{FONT_STYLE}\n'
        f'@keyframes pring{{0%{{transform:scale(.5);opacity:.85}}100%{{transform:scale(1.85);opacity:0}}}}\n'
        f'.pulse-ring{{transform-box:fill-box;transform-origin:center;animation:pring 2.6s ease-out infinite}}\n'
        f'@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important}}.pulse-ring{{opacity:0}}}}\n'
        f'</style>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="12" fill="{p["surface"]}" stroke="{p["border"]}"/>\n'
        f'<path d="M18 0.5H{w - 18}" stroke="{p["card_sheen"]}" stroke-opacity="{p["card_sheen_op"]}" stroke-width="1"/>\n'
        f'{flanks}\n'
        f'{"".join(inner)}\n'
        f'</svg>\n'
    )


def csmpa_art_svg(p: dict[str, str]) -> str:
    dots = [
        (31, 128, 2.0, "a"), (36, 146, 2.0, "b"), (41, 118, 2.0, "b"), (46, 106, 2.7, "a"),
        (51, 140, 2.7, "b"), (56, 136, 2.0, "b"), (61, 101, 1.5, "a"), (66, 109, 2.0, "b"),
        (71, 146, 2.7, "b"), (76, 119, 2.0, "a"), (81, 148, 2.7, "b"), (86, 143, 2.0, "b"),
        (91, 131, 2.7, "a"), (96, 136, 2.0, "b"), (101, 96, 2.7, "b"), (106, 89, 1.5, "a"),
        (111, 136, 1.5, "b"), (116, 89, 2.7, "b"), (121, 111, 2.7, "a"), (126, 123, 2.7, "b"),
        (131, 80, 2.0, "b"), (136, 96, 1.5, "a"), (141, 112, 2.7, "b"), (146, 90, 1.5, "b"),
        (151, 64, 2.0, "a"), (156, 45, 2.7, "b"), (161, 89, 2.0, "b"), (166, 72, 2.7, "a"),
        (171, 37, 2.7, "b"), (176, 77, 2.0, "b"), (181, 76, 2.7, "a"), (186, 43, 1.5, "b"),
        (191, 48, 2.0, "b"), (196, 56, 1.5, "a"), (201, 67, 2.7, "b"), (206, 41, 1.5, "b"),
        (211, 48, 2.0, "a"), (216, 55, 1.5, "b"), (221, 73, 2.0, "b"),
    ]
    dots_svg = "".join(
        f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{p["csmpa_dot_a"] if k=="a" else p["csmpa_dot_b"]}" opacity="0.68"/>'
        for cx, cy, r, k in dots
    )
    return (
        f'<rect x="0" y="0" width="298" height="188" fill="url(#mesh)"/>'
        f'<path d="M24 38V148H267M24 114H260M24 78H260M85 34V148M145 34V148M205 34V148" '
        f'fill="none" stroke="{p["csmpa_axis"]}" stroke-width="1"/>'
        f'<path d="M24 134L249 32" fill="none" stroke="{p["csmpa_diag"]}" stroke-width="1.35" stroke-dasharray="5 6"/>'
        f'<path d="M25 129 C88 129 107 122 133 91 S175 46 236 46 L236 148 L25 148 Z" '
        f'fill="url(#csmpa-area)"/>'
        f'{dots_svg}'
        f'<path d="M25 129 C88 129 107 122 133 91 S175 46 236 46" fill="none" '
        f'stroke="{p["csmpa_curve_glow"]}" stroke-width="7" filter="url(#glow)" opacity="0.58"/>'
        f'<path d="M25 129 C88 129 107 122 133 91 S175 46 236 46" fill="none" '
        f'stroke="{p["csmpa_curve"]}" stroke-width="3" stroke-linecap="round"/>'
        f'<path d="M25 129 C88 129 107 122 133 91 S175 46 236 46" fill="none" '
        f'stroke="{p["csmpa_trace"]}" stroke-width="2.6" stroke-linecap="round" class="trace"/>'
        f'<circle cx="236" cy="46" r="14" fill="none" stroke="{p["csmpa_curve"]}" class="ping"/>'
        f'<circle cx="236" cy="46" r="5" fill="#ffe8b8" stroke="{p["csmpa_curve_glow"]}" stroke-width="2"/>'
        f'<text x="25" y="27" fill="{p["csmpa_accent"]}" font-size="14" class="m" font-weight="600">P(win)</text>'
        f'<text x="266" y="167" fill="{p["csmpa_label"]}" font-size="13" class="m" text-anchor="end">Δ Elo</text>'
    )


def render_project_card(
    kind: str,
    snap: dict[str, Any],
    theme: str,
    mobile: bool,
) -> str:
    p = PALETTES[theme]
    c = snap["csmpa"]
    pet_stars = snap.get("repos", {}).get("makise-kurisu-desktop-pet", {}).get("stars", 7)
    pet_lic = snap.get("repos", {}).get("makise-kurisu-desktop-pet", {}).get("license") or "MIT"

    if kind == "csmpa":
        accent = p["csmpa_accent"]
        bg0, bg1, bg2 = p["csmpa_bg0"], p["csmpa_bg1"], p["csmpa_bg2"]
        kicker_d = "FUTURE GADGET #001   /   MATCH PREDICTION"
        kicker_m = "GADGET #001  /  PREDICTION"
        title = "CSMPA"
        desc_d = "Pre-match CS2 win probabilities, Major Pick’Em, and live model audits."
        desc_m = "Pre-match CS2 odds, Pick’Em & live audits."
        stack = "Python  /  SQLite  /  5-model ensemble  /  Vite"
        badge = f'{c["replay_acc"]*100:.1f}%  ·  {c["prosp_n"]} LIVE'
        art = csmpa_art_svg(p)
        extra_css = (
            ".trace{stroke-dasharray:115 500;animation:trace 5.6s linear infinite}"
            "@keyframes trace{from{stroke-dashoffset:115}to{stroke-dashoffset:-400}}"
            ".ping{transform-origin:236px 46px;animation:ping 3s ease-out infinite}"
            "@keyframes ping{from{transform:scale(.3);opacity:.85}to{transform:scale(1.65);opacity:0}}"
        )
        extra_defs = (
            f'<linearGradient id="csmpa-area" x1="0" y1="0" x2="0" y2="1">'
            f'<stop stop-color="{p["csmpa_area"]}" stop-opacity="{p["csmpa_area_op"]}"/>'
            f'<stop offset="1" stop-color="{p["csmpa_area"]}" stop-opacity="0"/></linearGradient>'
        )
        aria = f"CSMPA — {desc_d}"
    elif kind == "party":
        accent = p["party_accent"]
        bg0, bg1, bg2 = p["party_bg0"], p["party_bg1"], p["party_bg2"]
        kicker_d = "FUTURE GADGET #002   /   MULTIPLAYER ARCADE"
        kicker_m = "GADGET #002  /  ARCADE"
        title = "PartyGame"
        desc_d = "Eight pixel-art multiplayer mini-games with room codes and solo bots."
        desc_m = "Eight pixel-art mini-games for 2–8 players."
        stack = "Canvas  /  Node.js  /  WebSockets"
        badge = "8 GAMES  ·  2–8P"
        raw_party = (ART_DIR / "party_scene.svgfrag").read_text(encoding="utf-8")
        if theme == "light":
            # Frame the night skyline inside a crisp retro arcade screen window
            art = (
                f'<clipPath id="arcade-win"><rect x="14" y="16" width="268" height="156" rx="12"/></clipPath>'
                f'<g clip-path="url(#arcade-win)">'
                f'<rect x="14" y="16" width="268" height="156" fill="#231c46"/>'
                f'<g transform="translate(8 6) scale(0.96)">{raw_party}</g>'
                f'</g>'
                f'<rect x="14" y="16" width="268" height="156" rx="12" fill="none" stroke="#9e8ce0" stroke-width="2"/>'
            )
        else:
            art = f'<g transform="translate(0 4)">{raw_party}</g>'
        extra_css = (
            "@keyframes bounce{0%,40%,100%{transform:translateY(0)}55%{transform:translateY(-18px);animation-timing-function:ease-in}"
            "70%{transform:translateY(0)}75%{transform:translateY(-4px)}80%{transform:translateY(0)}}"
            "@keyframes twinkle{0%,100%{opacity:.24}50%{opacity:1}}"
        )
        extra_defs = ""
        aria = f"PartyGame — {desc_d}"
    else:
        accent = p["desktop_accent"]
        bg0, bg1, bg2 = p["desktop_bg0"], p["desktop_bg1"], p["desktop_bg2"]
        kicker_d = "FUTURE GADGET #003   /   DESKTOP COMPANION"
        kicker_m = "GADGET #003  /  DESKTOP"
        title = "Makise Kurisu Desktop Pet"
        desc_d = "She flinches when my coding agent hits an error."
        desc_m = "She flinches when my coding agent hits an error."
        stack = "Electron  /  JavaScript  /  DSH plugin  /  macOS + Win"
        badge = f"★ {pet_stars}  ·  {pet_lic}"
        raw_desktop = (ART_DIR / "desktop_scene.svgfrag").read_text(encoding="utf-8")
        if theme == "light":
            raw_desktop = (
                raw_desktop.replace('stroke="#ffdfcb"', 'stroke="#c96f62"')
                .replace('stroke="#66414d"', 'stroke="#c4948e"')
                .replace('fill="#ffdbad"', 'fill="#f4e0c8"')
                .replace('fill="#f0b792"', 'fill="#e2be9e"')
            )
        art = f'<g transform="translate(4 6)">{raw_desktop}</g>'
        extra_css = (
            "@keyframes love{0%,20%,38%,100%{transform:scale(1)}12%,28%{transform:scale(1.16)}}"
            ".love{transform-origin:113px 81px;animation:love 3.7s ease-in-out infinite}"
            "@keyframes steam{0%{opacity:0;transform:translateY(8px)}50%{opacity:.82}100%{opacity:0;transform:translateY(-11px)}}"
        )
        extra_defs = ""
        aria = f"{title} — {desc_d}"

    pill_w = max(112, len(badge) * 7.2 + 24)
    if not mobile:
        w, h = 960, 188
        pill_x = 868 - pill_w
        fade_svg = (
            "" if (theme == "light" and kind in ("party", "desktop"))
            else f'<rect x="208" y="0" width="96" height="{h}" fill="url(#fade)"/>'
        )
        # Bespoke left/right flank motifs per Future Gadget
        rail_sep = f'<path d="M{w - 30} 18V{h - 18}" stroke="{p["divider"]}" stroke-width="1" opacity="0.55"/>'
        if kind == "csmpa":
            flanks = (
                rail_sep
                + corner_brackets(8, 8, w - 36, h - 8, 9, accent, sw=1.35, op=0.58)
                + side_ruler_ticks(w - 30, 30, h - 30, 6.4, 5, accent, direction=-1, op=0.45)
                + v_label(w - 15, h / 2, "FG-001 · P(WIN)", accent, size=7.2, op=0.68, rot=90)
                + crosshair_svg(15, h / 2, 2.5, accent, op=0.32)
            )
        elif kind == "party":
            flanks = (
                rail_sep
                + corner_brackets(8, 8, w - 36, h - 8, 9, accent, sw=1.35, op=0.58)
                + f'<g fill="{accent}" opacity="0.65">'
                + f'<rect x="{w - 20}" y="20" width="4" height="4"/><rect x="{w - 15}" y="25" width="4" height="4"/>'
                + f'<rect x="{w - 20}" y="30" width="4" height="4" fill="{p["teal"]}"/>'
                + f'<rect x="{w - 20}" y="{h - 32}" width="4" height="4" fill="{p["teal"]}"/>'
                + f'<rect x="{w - 15}" y="{h - 27}" width="4" height="4"/>'
                + f'<rect x="{w - 20}" y="{h - 22}" width="4" height="4"/>'
                + f'</g>'
                + f'<path d="M12 36h4m-2-2v4M12 {h - 36}h4m-2-2v4" stroke="{p["teal"]}" stroke-width="1.3" opacity="0.58"/>'
                + v_label(w - 15, h / 2, "FG-002 · ARCADE", accent, size=7.2, op=0.68, rot=90)
            )
        else:
            vents = "".join(
                f'<rect x="{w - 23}" y="{22 + i * 7}" width="16" height="2.4" rx="1.2" fill="{accent}" opacity="0.34"/>'
                for i in range(4)
            )
            mini_heart = (
                f'<path transform="translate({w - 21} {h - 35}) scale(0.72)" fill="{accent}" opacity="0.72" '
                f'd="M3 0h3v3h3v3h3V3h3V0h3v3h3v6h-3v3h-3v3h-3v3H9v-3H6v-3H3V9H0V3h3Z"/>'
            )
            flanks = (
                rail_sep
                + corner_brackets(8, 8, w - 36, h - 8, 9, accent, sw=1.35, op=0.58)
                + vents
                + mini_heart
                + f'<circle cx="15" cy="{h - 18}" r="2.2" fill="{p["led"]}" opacity="0.75"/>'
                + v_label(w - 15, h / 2 + 4, "FG-003 · LAB", accent, size=7.2, op=0.68, rot=90)
            )
        body_svg = (
            f'{art}'
            f'{fade_svg}'
            f'<text x="314" y="40" fill="{accent}" font-size="12.5" class="m" letter-spacing="1.7" font-weight="600">{esc(kicker_d)}</text>'
            f'<rect x="{pill_x:.1f}" y="22" width="{pill_w:.1f}" height="24" rx="12" fill="{p["pill_bg"]}" stroke="{p["pill_border"]}" stroke-width="1"/>'
            f'<text x="{pill_x + pill_w / 2:.1f}" y="38" fill="{p["ink_soft"]}" font-size="11" class="m tab" text-anchor="middle" font-weight="600">{esc(badge)}</text>'
            f'<text x="313" y="86" fill="{p["ink"]}" font-size="33" font-weight="700">{esc(title)}</text>'
            f'<text x="314" y="121" fill="{p["body"]}" font-size="19.5">{esc(desc_d)}</text>'
            f'<text x="314" y="159" fill="{accent}" font-size="14.8" class="m">{esc(stack)}</text>'
            f'<path d="M887 42l16-16m-14 0h14v14" fill="none" stroke="{accent}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
            f'{flanks}'
        )
    else:
        w, h = 560, 246
        mpill_w = max(98, len(badge) * 6.5 + 20)
        mpill_x = w - mpill_w - 20
        m_title = "Kurisu Desktop Pet" if kind == "desktop" else title
        art_scale = 0.56 if kind == "csmpa" else 0.53
        art_x = 374 if kind == "csmpa" else 382
        art_y = 35 if kind == "csmpa" else 38
        flanks = (
            corner_brackets(7, 7, w - 7, h - 7, 8, accent, sw=1.2, op=0.52)
            + f'<rect x="1" y="{h/2 - 12:.1f}" width="2.8" height="24" rx="1" fill="{accent}" opacity="0.6"/>'
            + f'<rect x="{w - 3.8}" y="{h/2 - 12:.1f}" width="2.8" height="24" rx="1" fill="{accent}" opacity="0.6"/>'
        )
        body_svg = (
            f'<g transform="translate({art_x} {art_y}) scale({art_scale})">{art}</g>'
            f'<rect x="0" y="132" width="{w}" height="{h - 132}" fill="{p["surface"]}"/>'
            f'<path d="M0 132H{w}" stroke="{p["border_subtle"]}" stroke-width="1"/>'
            f'<rect x="0" y="0" width="356" height="132" fill="url(#mfade)"/>'
            f'<text x="22" y="34" fill="{accent}" font-size="11.5" class="m" letter-spacing="1.4" font-weight="600">{esc(kicker_m)}</text>'
            f'<text x="22" y="92" fill="{p["ink"]}" font-size="31" font-weight="700">{esc(m_title)}</text>'
            f'<rect x="{mpill_x:.1f}" y="17" width="{mpill_w:.1f}" height="22" rx="11" fill="{p["pill_bg"]}" stroke="{p["pill_border"]}" stroke-width="1"/>'
            f'<text x="{mpill_x + mpill_w / 2:.1f}" y="32" fill="{p["ink_soft"]}" font-size="10" class="m tab" text-anchor="middle" font-weight="600">{esc(badge)}</text>'
            f'<text x="22" y="172" fill="{p["body"]}" font-size="18">{esc(desc_m)}</text>'
            f'<text x="22" y="210" fill="{accent}" font-size="13.5" class="m">{esc(stack)}</text>'
            f'{flanks}'
        )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title">\n'
        f'<title id="title">{esc(aria)}</title>\n'
        f'<style>{FONT_STYLE}\n{extra_css}\n'
        f'@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important}}}}\n'
        f'</style>\n'
        f'<defs>\n'
        f'<filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="3.4"/></filter>\n'
        f'<pattern id="mesh" width="18" height="18" patternUnits="userSpaceOnUse">'
        f'<path d="M.5 18V.5H18" stroke="{p["grid"]}" stroke-opacity="{p["grid_opacity"]}" fill="none"/></pattern>\n'
        f'<linearGradient id="bg"><stop stop-color="{bg0}"/><stop offset=".54" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient>\n'
        f'<linearGradient id="fade"><stop stop-color="{bg1}" stop-opacity="0"/><stop offset="1" stop-color="{bg1}"/></linearGradient>\n'
        f'<linearGradient id="mfade"><stop offset=".75" stop-color="{bg1}"/><stop offset="1" stop-color="{bg1}" stop-opacity="0"/></linearGradient>\n'
        f'<linearGradient id="top-accent" x1="0" y1="0" x2="1" y2="0">'
        f'<stop stop-color="{accent}" stop-opacity="0.75"/><stop offset="0.38" stop-color="{accent}" stop-opacity="0.15"/>'
        f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></linearGradient>\n'
        f'<clipPath id="card"><rect x="0" y="0" width="{w}" height="{h}" rx="14"/></clipPath>\n'
        f'{extra_defs}\n'
        f'</defs>\n'
        f'<g clip-path="url(#card)">\n'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="14" fill="url(#bg)"/>\n'
        f'{body_svg}\n'
        f'<path d="M16 1H{w - 16}" stroke="url(#top-accent)" stroke-width="2"/>\n'
        f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="13.5" fill="none" stroke="{p["card_edge"]}" stroke-width="1.5"/>\n'
        f'</g>\n'
        f'</svg>\n'
    )


def render_lab_notes(snap: dict[str, Any], theme: str, mobile: bool) -> str:
    p = PALETTES[theme]
    c = snap["csmpa"]
    bins = c.get("calibration", [])

    def chart_svg(ox: float, oy: float, cw: float, ch: float) -> str:
        # Domain 0.50 -> 1.00 on both axes
        def sx(v: float) -> float:
            return ox + (v - 0.48) / 0.52 * cw

        def sy(v: float) -> float:
            return oy + ch - (v - 0.48) / 0.52 * ch

        parts = []
        # Gridlines
        for t in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0):
            gx, gy = sx(t), sy(t)
            parts.append(
                f'<path d="M{ox:.1f} {gy:.1f}H{ox + cw:.1f}" stroke="{p["border_subtle"]}" stroke-width="1"/>'
                f'<path d="M{gx:.1f} {oy:.1f}V{oy + ch:.1f}" stroke="{p["border_subtle"]}" stroke-width="1" opacity="0.65"/>'
            )
            if t in (0.5, 0.7, 0.9, 1.0):
                parts.append(
                    f'<text x="{ox - 7:.1f}" y="{gy + 3.5:.1f}" fill="{p["subtle"]}" font-size="9.5" class="m tab" text-anchor="end">{t:.1f}</text>'
                    f'<text x="{gx:.1f}" y="{oy + ch + 14:.1f}" fill="{p["subtle"]}" font-size="9.5" class="m tab" text-anchor="middle">{t:.1f}</text>'
                )
        # Ideal diagonal y = x
        parts.append(
            f'<path d="M{sx(0.5):.1f} {sy(0.5):.1f}L{sx(1.0):.1f} {sy(1.0):.1f}" '
            f'stroke="{p["muted"]}" stroke-width="1.25" stroke-dasharray="4 4" opacity="0.8"/>'
        )
        pts = []
        worst = None
        for b in bins:
            px, py = sx(b["predicted"]), sy(b["actual"])
            iy = sy(b["predicted"])
            gap = b["actual"] - b["predicted"]
            if worst is None or abs(gap) > abs(worst["actual"] - worst["predicted"]):
                worst = b
            col = p["warn"] if gap < 0 else p["teal"]
            r = max(3.6, min(7.2, math.sqrt(max(1, b["n"])) * 0.45))
            pts.append((px, py, col, r, b))
            # Residual connector
            parts.append(
                f'<line x1="{px:.1f}" y1="{iy:.1f}" x2="{px:.1f}" y2="{py:.1f}" '
                f'stroke="{col}" stroke-width="2" opacity="0.65"/>'
            )
        if pts:
            poly = " ".join(f"{x:.1f},{y:.1f}" for x, y, *_ in pts)
            parts.append(
                f'<polyline points="{poly}" fill="none" stroke="{p["amber"]}" stroke-width="2" opacity="0.9"/>'
            )
        for px, py, col, r, b in pts:
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r + 2.4:.1f}" fill="{col}" opacity="0.18"/>'
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" fill="{col}" stroke="{p["surface"]}" stroke-width="1.4"/>'
            )
            ly = py - r - 6 if b["actual"] >= b["predicted"] else py + r + 11
            parts.append(
                f'<text x="{px:.1f}" y="{ly:.1f}" fill="{p["muted"]}" font-size="9" class="m tab" text-anchor="middle">n={b["n"]}</text>'
            )
        if worst:
            parts.append(
                f'<text x="{ox:.1f}" y="{oy + ch + 30:.1f}" fill="{p["amber"]}" font-size="10.2" class="m tab">'
                f'Largest gap ({worst["bin_low"]:.1f}–{worst["bin_high"]:.1f}): '
                f'{worst["predicted"]*100:.1f}% pred vs {worst["actual"]*100:.1f}% actual (n={worst["n"]})</text>'
            )
        parts.append(
            f'<text x="{ox + cw:.1f}" y="{oy - 8:.1f}" fill="{p["subtle"]}" font-size="9.5" class="m" text-anchor="end">observed vs predicted</text>'
        )
        return "".join(parts)

    def scoreboard_svg(ox: float, oy: float, sw: float) -> str:
        rows = [
            (c["revision"], c["replay_acc"], c["replay_ll"], c["replay_brier"], True),
            ("Equal weights", c["equal_acc"], c["equal_ll"], c["equal_brier"], False),
            ("VRS baseline", c["vrs_acc"], c["vrs_ll"], c["vrs_brier"], False),
            ("Previous model", c["prev_acc"], c["prev_ll"], c["prev_brier"], False),
        ]
        # Scale bar explicitly on [0.60, 0.72] so differences are legible & honest
        bar_min, bar_max = 0.60, 0.72
        bar_x = ox + 132
        bar_w = max(80, sw - 280)
        parts = [
            f'<text x="{ox:.1f}" y="{oy:.1f}" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.1">'
            f'BO3/BO5 REPLAY  ·  n={c["replay_n"]}</text>',
            f'<text x="{ox + sw - 92:.1f}" y="{oy:.1f}" fill="{p["subtle"]}" font-size="9.5" class="m" text-anchor="end">ACC</text>',
            f'<text x="{ox + sw - 46:.1f}" y="{oy:.1f}" fill="{p["subtle"]}" font-size="9.5" class="m" text-anchor="end">LL</text>',
            f'<text x="{ox + sw:.1f}" y="{oy:.1f}" fill="{p["subtle"]}" font-size="9.5" class="m" text-anchor="end">BRIER</text>',
        ]
        for i, (name, acc, ll, brier, hi) in enumerate(rows):
            ry = oy + 26 + i * 28
            frac = max(0.05, min(1.0, (acc - bar_min) / (bar_max - bar_min)))
            bw = bar_w * frac
            col = p["amber"] if hi else p["bar_muted"]
            tcol = p["ink"] if hi else p["body"]
            parts.append(
                f'<text x="{ox:.1f}" y="{ry:.1f}" fill="{tcol}" font-size="11.5" '
                f'font-weight="{"700" if hi else "500"}" class="m">{esc(name)}</text>'
                f'<rect x="{bar_x:.1f}" y="{ry - 9:.1f}" width="{bar_w:.1f}" height="10" rx="5" fill="{p["bar_track"]}"/>'
                f'<rect x="{bar_x:.1f}" y="{ry - 9:.1f}" width="{bw:.1f}" height="10" rx="5" fill="{col}"/>'
                f'<text x="{ox + sw - 92:.1f}" y="{ry:.1f}" fill="{p["amber"] if hi else p["ink_soft"]}" font-size="11" class="m tab" text-anchor="end" font-weight="{"700" if hi else "400"}">{acc*100:.1f}%</text>'
                f'<text x="{ox + sw - 46:.1f}" y="{ry:.1f}" fill="{p["muted"]}" font-size="10.8" class="m tab" text-anchor="end">{ll:.3f}</text>'
                f'<text x="{ox + sw:.1f}" y="{ry:.1f}" fill="{p["muted"]}" font-size="10.8" class="m tab" text-anchor="end">{brier:.3f}</text>'
            )
        axis_y = oy + 26 + 4 * 28 - 10
        parts.append(
            f'<text x="{bar_x:.1f}" y="{axis_y:.1f}" fill="{p["subtle"]}" font-size="9" class="m tab">60%</text>'
            f'<text x="{bar_x + bar_w:.1f}" y="{axis_y:.1f}" fill="{p["subtle"]}" font-size="9" class="m tab" text-anchor="end">72% scale</text>'
        )
        foot_y = axis_y + 22
        parts.append(
            f'<path d="M{ox:.1f} {foot_y - 12:.1f}H{ox + sw:.1f}" stroke="{p["border_subtle"]}" stroke-width="1"/>'
            f'<text x="{ox:.1f}" y="{foot_y + 5:.1f}" fill="{p["muted"]}" font-size="10.0" class="m tab">'
            f'Live (since {esc(c["prosp_from"])}, n={c["prosp_n"]}): '
            f'<tspan fill="{p["teal"]}" font-weight="600">{c["prosp_acc"]*100:.1f}%</tspan> acc · '
            f'LL {c["prosp_ll"]:.3f} vs Elo {c["prosp_elo_ll"]:.3f}</text>'
        )
        return "".join(parts)

    if not mobile:
        w, h = 960, 236
        header = (
            f'<text x="34" y="29" fill="{p["amber"]}" font-size="11.2" class="m" letter-spacing="1.6" font-weight="600">'
            f'RESEARCH SNAPSHOT   ·   CSMPA EVALUATION</text>'
            f'<text x="{w - 34}" y="29" fill="{p["subtle"]}" font-size="10.5" class="m tab" text-anchor="end">'
            f'synced {esc(c["generated_at"])}</text>'
            f'<path d="M18 44H{w - 18}" stroke="{p["border_subtle"]}" stroke-width="1"/>'
        )
        left = (
            f'<text x="34" y="68" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.1">'
            f'CALIBRATION  ·  n={c["calib_n"]} ({esc(c["benchmark_revision"])})</text>'
            + chart_svg(66, 80, 380, 112)
        )
        sep = f'<path d="M478 58V218" stroke="{p["divider"]}" stroke-width="1"/>'
        right = scoreboard_svg(502, 68, 422)
        flanks = (
            side_ruler_ticks(1, 56, h - 22, 5.5, 4.5, p["muted"], direction=1, op=0.40)
            + side_ruler_ticks(w - 1, 56, h - 22, 5.5, 4.5, p["muted"], direction=-1, op=0.40)
            + crosshair_svg(15, 22, 2.6, p["amber"], op=0.58)
            + crosshair_svg(w - 15, 22, 2.6, p["amber"], op=0.58)
            + crosshair_svg(15, h - 16, 2.6, p["muted"], op=0.45)
            + crosshair_svg(w - 15, h - 16, 2.6, p["muted"], op=0.45)
            + v_label(16.5, 134, "OBS · CAL", p["muted"], size=6.6, op=0.58, rot=-90)
            + v_label(w - 16.5, 134, "REV · 2026", p["muted"], size=6.6, op=0.58, rot=90)
        )
        body = header + left + sep + right + flanks
    else:
        w, h = 560, 422
        header = (
            f'<text x="26" y="28" fill="{p["amber"]}" font-size="11" class="m" letter-spacing="1.4" font-weight="600">'
            f'RESEARCH SNAPSHOT · CSMPA</text>'
            f'<text x="{w - 26}" y="28" fill="{p["subtle"]}" font-size="10" class="m tab" text-anchor="end">'
            f'{esc(c["generated_at"])}</text>'
            f'<path d="M14 42H{w - 14}" stroke="{p["border_subtle"]}" stroke-width="1"/>'
        )
        top = (
            f'<text x="26" y="65" fill="{p["muted"]}" font-size="10.5" class="m" letter-spacing="1.1">'
            f'CALIBRATION  ·  n={c["calib_n"]} ({esc(c["benchmark_revision"])})</text>'
            + chart_svg(56, 78, 472, 118)
        )
        sep = f'<path d="M26 238H{w - 26}" stroke="{p["divider"]}" stroke-width="1"/>'
        bottom = scoreboard_svg(26, 262, 508)
        flanks = (
            side_ruler_ticks(1, 56, h - 22, 9.0, 5, p["muted"], direction=1, op=0.35)
            + side_ruler_ticks(w - 1, 56, h - 22, 9.0, 5, p["muted"], direction=-1, op=0.35)
            + crosshair_svg(12, 22, 2.2, p["amber"], op=0.52)
            + crosshair_svg(w - 12, 22, 2.2, p["amber"], op=0.52)
            + crosshair_svg(12, h - 14, 2.2, p["muted"], op=0.4)
            + crosshair_svg(w - 12, h - 14, 2.2, p["muted"], op=0.4)
        )
        body = header + top + sep + bottom + flanks

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title">\n'
        f'<title id="title">CSMPA calibration diagram (n={c["calib_n"]}) and BO3/BO5 replay benchmark (n={c["replay_n"]}).</title>\n'
        f'<style>{FONT_STYLE}</style>\n'
        f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="14" fill="{p["surface"]}" stroke="{p["border"]}"/>\n'
        f'<path d="M18 0.5H{w - 18}" stroke="{p["card_sheen"]}" stroke-opacity="{p["card_sheen_op"]}" stroke-width="1"/>\n'
        f'{body}\n'
        f'</svg>\n'
    )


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
            f'<text x="34" y="29" fill="{p["amber"]}" font-size="11.2" class="m" letter-spacing="1.6" font-weight="600">'
            f'WORLD-LINE ACTIVITY   ·   LAST 12 MONTHS</text>'
            f'<text x="{w - 34}" y="29" fill="{p["ink_soft"]}" font-size="11" class="m tab" text-anchor="end">'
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
            f'<text x="28" y="28" fill="{p["amber"]}" font-size="10.8" class="m" letter-spacing="1.3" font-weight="600">'
            f'ACTIVITY · 26 WEEKS</text>'
            f'<text x="{w - 28}" y="28" fill="{p["ink_soft"]}" font-size="10.5" class="m tab" text-anchor="end">'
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
                    f'<text x="{col_x:.1f}" y="{oy - 8}" fill="{p["muted"]}" font-size="9.5" class="m">'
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
        f'<text x="{lx_end - 110}" y="{ly}" fill="{p["subtle"]}" font-size="9.5" class="m" text-anchor="end">Less</text>'
        f'{"".join(swatches)}'
        f'<text x="{lx_end}" y="{ly}" fill="{p["subtle"]}" font-size="9.5" class="m" text-anchor="end">More</text>'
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
            f'<text x="280" y="88" class="m" font-size="15.5" letter-spacing="0.6" fill="{p["sig_text"]}" text-anchor="middle">'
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
        f'<title id="title">El Psy Kongroo. — oscilloscope trace modulated by last 60 days of commits.</title>\n'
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


def render_heading(kind: str, snap: dict[str, Any], theme: str, mobile: bool) -> str:
    """Full-width blueprint section divider connecting both left and right profile edges."""
    p = PALETTES[theme]
    if kind == "projects":
        en, jp, tag = "Projects", "未来ガジェット研究所", "INDEX // 001–003"
        tag_m = "001–003"
        rule_x = 264 if not mobile else 258
    else:
        en, jp, tag = "Lab Notes", "実験記録", "EXP // LIVE SYNC"
        tag_m = "LIVE SYNC"
        rule_x = 204 if not mobile else 198

    w, h = (560, 40) if mobile else (960, 40)
    mid_y = 21
    right_lbl = tag_m if mobile else tag
    tag_w = max(84, len(right_lbl) * 7.0 + 18) if not mobile else max(68, len(right_lbl) * 6.8 + 14)
    tag_x = w - 26 - tag_w
    line_end = tag_x - 12
    title_fs = 21 if not mobile else 20
    jp_x = (118 if kind == "projects" else 136) if not mobile else (112 if kind == "projects" else 130)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-labelledby="title">\n'
        f'<title id="title">{esc(en)} — {esc(jp)}</title>\n'
        f'<style>{FONT_STYLE}</style>\n'
        f'<rect x="4" y="{mid_y - 4.5:.1f}" width="9" height="9" rx="1.5" fill="{p["amber"]}" transform="rotate(45 8.5 {mid_y})"/>\n'
        f'<text x="22" y="{mid_y + 7}" fill="{p["ink"]}" font-size="{title_fs}" font-weight="700">{esc(en)}</text>\n'
        f'<text x="{jp_x}" y="{mid_y + 6}" fill="{p["muted"]}" font-size="11.5" class="m">{esc(jp)}</text>\n'
        f'<path d="M{rule_x} {mid_y}H{line_end:.1f}" stroke="{p["divider"]}" stroke-width="1"/>\n'
        f'<path d="M{rule_x + 4} {mid_y - 4}H{rule_x + 36}" stroke="{p["amber"]}" stroke-width="1.4" opacity="0.65"/>\n'
        f'<rect x="{tag_x:.1f}" y="{mid_y - 10}" width="{tag_w:.1f}" height="20" rx="4" '
        f'fill="{p["surface"]}" stroke="{p["border"]}" stroke-width="1"/>\n'
        f'<text x="{tag_x + tag_w / 2:.1f}" y="{mid_y + 3.5}" fill="{p["amber"]}" font-size="9.5" '
        f'class="m" letter-spacing="1.0" text-anchor="middle" font-weight="600">{esc(right_lbl)}</text>\n'
        + crosshair_svg(w - 11, mid_y, 2.8, p["muted"], op=0.65)
        + "\n</svg>\n"
    )


def asset_name(base: str, theme: str, mobile: bool) -> str:
    suffix = ("-sm" if mobile else "") + ("-light" if theme == "light" else "")
    return f"{base}{suffix}.svg"


def generate_all(snap: dict[str, Any]) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "terminal": render_terminal,
        "telemetry": render_telemetry,
        "heading-projects": lambda s, t, m: render_heading("projects", s, t, m),
        "heading-lab": lambda s, t, m: render_heading("lab", s, t, m),
        "csmpa": lambda s, t, m: render_project_card("csmpa", s, t, m),
        "party": lambda s, t, m: render_project_card("party", s, t, m),
        "desktop": lambda s, t, m: render_project_card("desktop", s, t, m),
        "lab-notes": render_lab_notes,
        "activity": render_activity,
        "signal": render_signal,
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
