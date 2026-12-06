from __future__ import annotations

from html import escape
from typing import Optional

from ..core.markov import Step

EMPTY_WORD_HTML = "<span style='opacity:0.6'>ε (пустое слово)</span>"


def _span(text: str, rgb: str, alpha: float) -> str:
    if not text:
        return ""
    return (
        f"<span style='background-color: rgba({rgb}, {alpha:.2f});'>"
        f"{escape(text)}</span>"
    )


def render_word_html(
    word: str,
    step: Optional[Step],
    mark_rgb: str,
    alpha: float = 1.0,
    font_pt: int = 22,
) -> str:
    if step is None:
        body = escape(word) if word else EMPTY_WORD_HTML
    else:
        start = step.position
        end = start + len(step.replacement)
        body = (
            escape(word[:start])
            + _span(word[start:end], mark_rgb, max(0.0, min(alpha, 1.0)))
            + escape(word[end:])
        )
        if not word:
            body = EMPTY_WORD_HTML
    return (
        f"<p style=\"white-space: pre-wrap; font-family: 'DejaVu Sans Mono', "
        f"'Consolas', monospace; font-size: {font_pt}pt;\">{body}</p>"
    )


def describe_step(step: Step, total: int) -> str:
    kind = "заключительная" if step.terminal else "обычная"
    old = step.pattern if step.pattern else "ε"
    new = step.replacement if step.replacement else "ε"
    return (
        f"Шаг {step.number} из {total}: правило №{step.rule_index + 1} ({kind}), "
        f"«{old}» → «{new}», позиция {step.position + 1}"
    )
