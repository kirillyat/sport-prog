"""Спецификация в docs/spec — источник правды о поведении портала.

Требование ссылается на тест, который его проверяет. Тест переименовали или
удалили, а спеку забыли — ссылка ведёт в никуда, и требование остаётся без
проверки, хотя выглядит проверенным. Здесь ловится именно это.
"""

from __future__ import annotations

import ast
import re
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "docs" / "spec"

# Начало требования: «- **SCR-3** …», снятое — «- ~~**SCR-9**~~ …».
ITEM = re.compile(r"^- (~~)?\*\*([A-Z]{3}-\d+)\*\*(~~)?")
CHECK = re.compile(r"^\s+Проверка: (.+)$")
NODE = re.compile(r"`(tests/[\w/]+\.py)::(\w+)`")


def _domain_files() -> list[Path]:
    # changes/ — черновики: там законно ссылаться на тесты, которых ещё нет.
    return sorted(p for p in SPEC.glob("*.md") if p.name != "index.md")


def _requirements(path: Path) -> list[tuple[str, bool, list[str]]]:
    """(номер, снято ли, строки требования) — без примеров в блоках кода."""
    items: list[tuple[str, bool, list[str]]] = []
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        head = ITEM.match(line)
        if head:
            items.append((head.group(2), bool(head.group(1)), [line]))
        elif items and line.startswith("  "):
            items[-1][2].append(line)
        elif line.strip():
            # Абзац или заголовок закрывает требование: продолжение без
            # отступа уже не его.
            items.append(("", True, []))
    return [item for item in items if item[0]]


@cache
def _tests_in(relative: str) -> frozenset[str]:
    path = ROOT / relative
    if not path.is_file():
        return frozenset()
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return frozenset(
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and node.name.startswith("test_")
    )


def test_every_spec_file_is_listed_in_the_index():
    """Файл, которого нет в оглавлении, не прочтёт ни человек, ни агент."""
    index = (SPEC / "index.md").read_text(encoding="utf-8")
    for path in _domain_files():
        assert f"]({path.name})" in index, path.name


def test_requirement_numbers_are_unique_and_match_their_file():
    """По номеру требование ищут в коммитах: два SCR-7 — это ни одного."""
    prefixes: dict[str, str] = {}
    seen: set[str] = set()
    for path in _domain_files():
        for number, _, _ in _requirements(path):
            assert number not in seen, f"{path.name}: {number} уже есть"
            seen.add(number)
            prefix = number.split("-")[0]
            owner = prefixes.setdefault(prefix, path.name)
            assert owner == path.name, f"{number} в {path.name}, а префикс живёт в {owner}"
    assert seen, "в docs/spec не нашлось ни одного требования"


def test_every_requirement_says_how_it_is_checked():
    """Без строки «Проверка» не понять, держится правило или только написано."""
    for path in _domain_files():
        for number, withdrawn, lines in _requirements(path):
            if withdrawn:
                continue
            checks = [m.group(1) for line in lines if (m := CHECK.match(line))]
            assert checks, f"{path.name}: у {number} нет строки «Проверка:»"
            assert any(NODE.search(c) or "вручную" in c for c in checks), (
                f"{path.name}: {number} — проверка ни тестом, ни «вручную — …»"
            )


def test_every_referenced_test_exists():
    """Переименовал тест — поправь спеку, иначе требование висит без проверки."""
    for path in _domain_files():
        for number, _, lines in _requirements(path):
            for line in lines:
                for file, name in NODE.findall(line):
                    assert (ROOT / file).is_file(), f"{path.name}: {number} → нет файла {file}"
                    assert name in _tests_in(file), f"{path.name}: {number} → нет {file}::{name}"
