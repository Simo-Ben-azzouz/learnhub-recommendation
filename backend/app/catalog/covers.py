from __future__ import annotations

import hashlib
import html
import unicodedata

WIDTH = 1200
HEIGHT = 675


def _fold(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char))


def monogram(title: str) -> str:
    words = [word for word in _fold(title).replace("-", " ").split() if len(word) > 2]
    if not words:
        cleaned = "".join(char for char in _fold(title) if char.isalnum())
        return (cleaned[:2] or "LH").upper()
    if len(words) == 1:
        return words[0][:2].upper()
    return (words[0][0] + words[1][0]).upper()


def _pattern(index: int) -> str:
    if index == 0:
        return (
            '<circle cx="1010" cy="150" r="240" fill="#ffffff" opacity="0.10"/>'
            '<circle cx="1010" cy="150" r="150" fill="none" stroke="#ffffff" stroke-width="2" opacity="0.25"/>'
            '<circle cx="150" cy="620" r="210" fill="none" stroke="#ffffff" stroke-width="2" opacity="0.18"/>'
        )
    if index == 1:
        return (
            '<rect x="760" y="-80" width="120" height="900" fill="#ffffff" opacity="0.08" transform="rotate(18 820 340)"/>'
            '<rect x="940" y="-80" width="36" height="900" fill="#ffffff" opacity="0.16" transform="rotate(18 958 340)"/>'
            '<rect x="620" y="-80" width="18" height="900" fill="#ffffff" opacity="0.12" transform="rotate(18 629 340)"/>'
        )
    if index == 2:
        return (
            '<g fill="#ffffff" opacity="0.10">'
            '<rect x="820" y="90" width="120" height="120"/>'
            '<rect x="960" y="90" width="120" height="120"/>'
            '<rect x="820" y="230" width="120" height="120"/>'
            '<rect x="960" y="230" width="120" height="120"/>'
            "</g>"
            '<rect x="820" y="370" width="260" height="8" fill="#ffffff" opacity="0.28"/>'
        )
    return (
        '<circle cx="980" cy="330" r="300" fill="none" stroke="#ffffff" stroke-width="2" opacity="0.16"/>'
        '<circle cx="980" cy="330" r="220" fill="none" stroke="#ffffff" stroke-width="2" opacity="0.20"/>'
        '<circle cx="980" cy="330" r="140" fill="#ffffff" opacity="0.08"/>'
    )


def render_cover(*, slug: str, title: str, category_name: str, color: str) -> str:
    """Couverture SVG déterministe : aucune dépendance réseau, aucun dégradé."""
    digest = hashlib.sha256(slug.encode("utf-8")).digest()
    pattern = _pattern(digest[0] % 4)
    initials = html.escape(monogram(title))
    label = html.escape(category_name.upper())
    safe_color = color if color.startswith("#") and len(color) == 7 else "#1D4E89"

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" aria-label="{html.escape(title)}">'
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="{safe_color}"/>'
        f"{pattern}"
        '<rect x="64" y="88" width="56" height="6" fill="#ffffff" opacity="0.9"/>'
        f'<text x="64" y="140" fill="#ffffff" opacity="0.82" font-family="Inter, ui-sans-serif, system-ui, sans-serif" '
        f'font-size="24" letter-spacing="4">{label}</text>'
        f'<text x="64" y="430" fill="#ffffff" font-family="Inter, ui-sans-serif, system-ui, sans-serif" '
        f'font-size="230" font-weight="700" letter-spacing="-6">{initials}</text>'
        '<text x="64" y="596" fill="#ffffff" opacity="0.72" font-family="Inter, ui-sans-serif, system-ui, sans-serif" '
        'font-size="24" letter-spacing="2">LEARNHUB</text>'
        "</svg>"
    )


def cover_etag(slug: str, color: str) -> str:
    return '"' + hashlib.sha256(f"{slug}:{color}".encode()).hexdigest()[:16] + '"'
