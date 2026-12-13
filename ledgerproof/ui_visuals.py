"""Visual vocabulary for the Streamlit UI: icons, merchant/bank avatars, currency chips (UI layer only).

Icons are inline SVG (Lucide-style, 24px grid, 2px stroke) so the page needs no external assets.
Avatars are brand-coloured monograms, not copied trademarks.
"""

from __future__ import annotations

import hashlib
import html
import re

_P = {
    "duplicate": '<rect x="8" y="8" width="14" height="14" rx="2"/><path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>',
    "missing": '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><path d="M14 2v6h6"/>'
               '<path d="m9.5 12.5 5 5"/><path d="m14.5 12.5-5 5"/>',
    "unpaid": '<circle cx="12" cy="12" r="10"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 18V6"/>',
    "quarantine": '<circle cx="12" cy="11.9" r="2"/><path d="M6.7 3.4c-.9 2.5 0 5.2 2.2 6.7C6.5 9 3.7 9.6 2 11.6"/>'
                  '<path d="m8.9 10.1 1.4.8"/><path d="M17.3 3.4c.9 2.5 0 5.2-2.2 6.7 2.4-1.2 5.2-.6 6.9 1.5"/>'
                  '<path d="m15.1 10.1-1.4.8"/><path d="M16.7 20.8c-2.6-.4-4.6-2.6-4.7-5.3-.2 2.6-2.1 4.8-4.7 5.2"/>'
                  '<path d="M12 13.9v1.6"/><path d="M13.5 5.4c-1-.2-2-.2-3 0"/><path d="M17 16.4c.7-.7 1.2-1.6 1.5-2.5"/>'
                  '<path d="M5.5 13.9c.3.9.8 1.8 1.5 2.5"/>',
    "matched": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "list": '<path d="M8 6h13"/><path d="M8 12h13"/><path d="M8 18h13"/><path d="M3 6h.01"/><path d="M3 12h.01"/><path d="M3 18h.01"/>',
    "internal": '<path d="M8 3 4 7l4 4"/><path d="M4 7h16"/><path d="m16 21 4-4-4-4"/><path d="M20 17H4"/>',
    "python": '<path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/>',
    "claude": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 3v4"/><path d="M17 5h4"/>',
    "verifier": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10"/><path d="m9 12 2 2 4-4"/>',
    "bank": '<path d="M3 22h18"/><path d="M6 18v-7"/><path d="M10 18v-7"/><path d="M14 18v-7"/><path d="M18 18v-7"/><path d="M12 2l8 5H4z"/>',
    "email": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 5L2 7"/>',
    "doc": '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h6"/>',
    "ocr": '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/>'
           '<path d="M7 21H5a2 2 0 0 1-2-2v-2"/><path d="M7 12h10"/>',
    "alert": '<path d="m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/>',
    "person": '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
}

# issue kind -> (icon, colour, tint)
ISSUE_STYLE = {
    "duplicate_charge": ("duplicate", "#DC2626", "#FEE2E2"),
    "missing_document": ("missing", "#B45309", "#FEF3C7"),
    "unmatched_income": ("missing", "#0F766E", "#CCFBF1"),
    "no_closing_document": ("missing", "#B45309", "#FEF3C7"),
    "unpaid_document": ("unpaid", "#1F7AE0", "#DBEAFE"),
    "quarantine": ("quarantine", "#DC2626", "#FEE2E2"),
}


def icon(name: str, size: int = 18, color: str = "currentColor", stroke: float = 2) -> str:
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{stroke}" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_P.get(name, _P["doc"])}</svg>')


def tile(name: str, color: str, tint: str, size: int = 40) -> str:
    """Rounded square with an icon — the issue / agent badge."""
    return (f'<span class="lp-tile" style="width:{size}px;height:{size}px;background:{tint};color:{color}">'
            f'{icon(name, int(size * 0.5), color)}</span>')


# substring (upper-case) -> (label, background, foreground)
_BRANDS = [
    ("KASPI", ("K", "#F14635", "#fff")), ("HALYK", ("H", "#00805F", "#fff")), ("FREEDOM", ("F", "#47B04B", "#fff")),
    ("PAYONEER", ("P", "#FF4800", "#fff")), ("UPWORK", ("Up", "#14A800", "#fff")), ("FIGMA", ("F", "#A259FF", "#fff")),
    ("AWS", ("aws", "#232F3E", "#FF9900")), ("AMAZON", ("aws", "#232F3E", "#FF9900")), ("GOOGLE", ("G", "#4285F4", "#fff")),
    ("YANDEX", ("Я", "#FC3F1D", "#fff")), ("STRIPE", ("S", "#635BFF", "#fff")), ("WISE", ("W", "#9FE870", "#163300")),
    ("APPLE", ("", "#000000", "#fff")), ("UBER", ("U", "#000000", "#fff")),
]
_PALETTE = ["#1F7AE0", "#0EA5E9", "#8B5CF6", "#EC4899", "#14B8A6", "#F59E0B", "#64748B", "#6366F1"]


def avatar(description: str, size: int = 34) -> str:
    """Brand-coloured monogram for a bank line / merchant."""
    d = str(description or "")
    up = d.upper()
    s = f"width:{size}px;height:{size}px;font-size:{int(size * 0.38)}px"
    for key, (label, bg, fg) in _BRANDS:
        if key in up:
            return f'<span class="lp-av" style="{s};background:{bg};color:{fg}">{html.escape(label)}</span>'
    low = d.lower()
    if any(w in low for w in ("комисси", "commission", "fee", "банк")):
        return f'<span class="lp-av" style="{s};background:#E5E7EB;color:#374151">{icon("bank", int(size * .5), "#374151")}</span>'
    if any(w in low for w in ("перевод", "депозит", "transfer", "deposit")):
        return f'<span class="lp-av" style="{s};background:#E5E7EB;color:#374151">{icon("internal", int(size * .5), "#374151")}</span>'
    m = re.search(r'"+([^"]+)"', d)
    name = m.group(1) if m else re.sub(r"^(ТОО|ИП|TOO|LLP|LLC)\s+", "", d, flags=re.I)
    words = [w for w in re.split(r"[\s*._\-]+", name) if w and w[0].isalnum()]
    label = "".join(w[0] for w in words[:2]).upper() or "•"
    bg = _PALETTE[int(hashlib.md5(name.encode("utf-8")).hexdigest(), 16) % len(_PALETTE)]
    return f'<span class="lp-av" style="{s};background:{bg};color:#fff">{html.escape(label)}</span>'


_CUR = {"KZT": ("₸", "#DBEAFE", "#1D4ED8"), "USD": ("$", "#DCFCE7", "#15803D"), "EUR": ("€", "#EDE9FE", "#6D28D9"),
        "RUB": ("₽", "#FEF3C7", "#B45309"), "GBP": ("£", "#FCE7F3", "#BE185D"), "CNY": ("¥", "#FEE2E2", "#B91C1C")}


def cur_chip(code: str) -> str:
    sym, bg, fg = _CUR.get(str(code or "").upper(), ("¤", "#F3F4F6", "#374151"))
    return (f'<span class="lp-cur" style="background:{bg};color:{fg}"><b>{html.escape(sym)}</b>'
            f'{html.escape(str(code or "").upper())}</span>')


def src_icon(file: str, locator: str = "") -> str:
    f = str(file).lower().replace("\\", "/")
    if f.endswith((".csv", ".xlsx", ".xlsm")) or (f.endswith(".txt") and "/" not in f):
        return icon("bank", 14)
    if f.endswith(".eml") or "emails/" in f:
        return icon("email", 14)
    return icon("ocr" if "ocr" in str(locator).lower() else "doc", 14)


def is_ocr(locator: str) -> bool:
    return "ocr" in str(locator or "").lower()
