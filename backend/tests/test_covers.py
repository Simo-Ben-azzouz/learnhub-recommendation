from __future__ import annotations

import pytest

from app.catalog.covers import cover_etag, monogram, render_cover


def test_monogram() -> None:
    assert monogram("React 19 en pratique") == "RP"
    assert monogram("SQL analytique") == "SA"
    assert monogram("Design") == "DE"
    assert monogram("") == "LH"


def test_cover_is_deterministic_and_self_contained() -> None:
    first = render_cover(
        slug="react-19-en-pratique",
        title="React 19 en pratique",
        category_name="Développement web",
        color="#1D4E89",
    )
    second = render_cover(
        slug="react-19-en-pratique",
        title="React 19 en pratique",
        category_name="Développement web",
        color="#1D4E89",
    )
    assert first == second
    assert first.startswith("<svg")
    assert 'viewBox="0 0 1200 675"' in first
    assert "href=" not in first and "<image" not in first
    assert "<linearGradient" not in first


def test_cover_escapes_text() -> None:
    svg = render_cover(
        slug="test",
        title="Cours <script>",
        category_name="Test & co",
        color="#0F6B5C",
    )
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg


def test_cover_rejects_invalid_color() -> None:
    svg = render_cover(slug="test", title="Test", category_name="Test", color="red")
    assert "#1D4E89" in svg


def test_etag_stable() -> None:
    assert cover_etag("slug", "#000000") == cover_etag("slug", "#000000")
    assert cover_etag("slug", "#000000") != cover_etag("slug", "#111111")


@pytest.mark.parametrize("slug", ["a", "b", "c", "d", "e", "f"])
def test_cover_patterns_are_valid_svg(slug: str) -> None:
    svg = render_cover(slug=slug, title="Titre", category_name="Catégorie", color="#4A4E69")
    assert svg.count("<svg") == 1
    assert svg.rstrip().endswith("</svg>")
