from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .markov import MarkovError, Rule, parse_rules, format_rules

FORMAT_VERSION = 1


class ProjectFormatError(MarkovError):
    pass


def project_to_dict(name: str, input_text: str, rules: list[Rule], alphabet: str = "") -> dict[str, Any]:
    return {
        "format": "markov-lab",
        "version": FORMAT_VERSION,
        "name": name,
        "alphabet": alphabet,
        "input": input_text,
        "rules": [
            {"pattern": r.pattern, "replacement": r.replacement, "terminal": r.terminal}
            for r in rules
        ],
    }


def project_from_dict(data: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict) or data.get("format") != "markov-lab":
        raise ProjectFormatError("Файл не является проектом Markov Lab")
    if data.get("version") != FORMAT_VERSION:
        raise ProjectFormatError(f"Неподдерживаемая версия формата: {data.get('version')}")
    try:
        rules = [
            Rule(str(item["pattern"]), str(item["replacement"]), bool(item.get("terminal", False)))
            for item in data["rules"]
        ]
        return {
            "name": str(data["name"]),
            "alphabet": str(data.get("alphabet", "")),
            "input": str(data["input"]),
            "rules": rules,
        }
    except (KeyError, TypeError) as exc:
        raise ProjectFormatError(f"Повреждённая структура файла: {exc}") from exc


def save_project(path: Path, name: str, input_text: str, rules: list[Rule], alphabet: str = "") -> None:
    payload = project_to_dict(name, input_text, rules, alphabet)
    Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_project(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProjectFormatError(f"Некорректный JSON: {exc}") from exc
    return project_from_dict(data)


def rules_to_text(rules: list[Rule]) -> str:
    return format_rules(rules)


def rules_from_text(text: str) -> list[Rule]:
    return parse_rules(text)
