from __future__ import annotations

from string import Template

from ..config import resource_path

DARK = {
    "bg": "#16181d",
    "panel": "#1e2128",
    "input": "#14161b",
    "row_alt": "#1a1d23",
    "button": "#2a2e38",
    "button_hover": "#343947",
    "border": "#3a3f4d",
    "text": "#e6e8ee",
    "muted": "#98a0b3",
    "accent": "#6c8cff",
    "accent_hover": "#8aa3ff",
    "accent_text": "#0d1020",
    "danger": "#ff6b6b",
    "mark_after": "92, 214, 140",
}

LIGHT = {
    "bg": "#f3f5f9",
    "panel": "#ffffff",
    "input": "#ffffff",
    "row_alt": "#f0f3fa",
    "button": "#e8ecf4",
    "button_hover": "#dde3f0",
    "border": "#c9d0e0",
    "text": "#1d2230",
    "muted": "#5d667c",
    "accent": "#3558e0",
    "accent_hover": "#4b6af0",
    "accent_text": "#ffffff",
    "danger": "#d63a3a",
    "mark_after": "30, 150, 80",
}


def palette(dark: bool) -> dict[str, str]:
    return DARK if dark else LIGHT


def build_stylesheet(dark: bool) -> str:
    template = Template(resource_path("styles", "base.qss").read_text(encoding="utf-8"))
    return template.substitute(palette(dark))
