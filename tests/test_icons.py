import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_icons_share_a_soft_outline():
    css = (ROOT / "app/static/style.css").read_text()
    rule = re.search(r"\.icon\s*\{([^}]+)\}", css).group(1)
    assert "stroke-width: 1.75;" in rule
    assert "stroke-linecap: round;" in rule
    assert "stroke-linejoin: round;" in rule
    assert "stroke: currentColor;" in rule


def test_literal_icon_references_resolve_to_unique_symbols():
    source = (ROOT / "app/templates/_icons.html").read_text()
    source = re.sub(r"\{#.*?#\}", "", source, flags=re.S)
    sprite = ET.fromstring(source[source.index("<svg"):source.index("</svg>") + 6])
    symbols = sprite.findall("{http://www.w3.org/2000/svg}symbol")
    ids = [symbol.attrib["id"] for symbol in symbols]
    assert len(ids) == len(set(ids))
    assert all(symbol.attrib["viewBox"] == "0 0 24 24" for symbol in symbols)
    for template in (ROOT / "app/templates").rglob("*.html"):
        for name in re.findall(r"\bicon\(\s*[\"']([a-z-]+)[\"']", template.read_text()):
            assert f"i-{name}" in ids, (template.name, name)
