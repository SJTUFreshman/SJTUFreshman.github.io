#!/usr/bin/env python3
"""Build the EduKai, WenKai and Lanmi webfont subsets used by the static site.

The page sources are scanned as text instead of parsing only visible DOM text.
That deliberately keeps characters contained in JavaScript/i18n strings, CSS
generated content, and templates that become visible at runtime. The default
Life page also contributes its referenced first-party CSS and JavaScript files.
Lazy-loaded map JSON contributes its localized labels and regional descriptions;
those strings are not present in the HTML or JavaScript bundles.

Run from anywhere:

    python scripts/build-edukai-subset.py
    python scripts/build-edukai-subset.py --check

Update or verify only the homepage subsets after changing homepage copy:

    python scripts/build-edukai-subset.py --home
    python scripts/build-edukai-subset.py --home --check

Additional generated pages can be included with one or more ``--page`` options.
Passing ``--page`` replaces the default index.html/life.html/observatory.html list.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

try:
    from fontTools import subset
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont
    from fontTools.ttLib import woff2 as fonttools_woff2
except ImportError as exc:  # pragma: no cover - only reached without build deps
    raise SystemExit(
        "fontTools with WOFF2 support is required. "
        "Install it with: python -m pip install 'fonttools[woff]'"
    ) from exc


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FONT = REPO_ROOT / "fonts" / "edukai-5.0.woff2"
DEFAULT_OUTPUT = REPO_ROOT / "fonts" / "edukai-site-subset.woff2"
WENKAI_SOURCE = REPO_ROOT / ".render-work" / "LXGWWenKai-Regular.ttf"
WENKAI_OUTPUT = REPO_ROOT / "fonts" / "wenkai-site-subset.woff2"
WENKAI_URL = "https://github.com/lxgw/LxgwWenKai/releases/download/v1.530/LXGWWenKai-Regular.ttf"
WENKAI_SHA256 = "2d73eea94ad808999d90c0000c239a84a33b09d4bc6ab6c5b8bbf1eda8a7fc8b"
LANMI_SOURCE = REPO_ROOT / ".render-work" / "LANMI_yujian2_jianfan.ttf"
LANMI_OUTPUT = REPO_ROOT / "fonts" / "lanmi-site-subset.woff2"
LANMI_URL = "https://down-99.zhaozi.org/download/9/9/994564c835872e6704691738983a393a?filename=LANMI_yujian2_jianfan.ttf"
LANMI_SHA256 = "9d179a554aa3604dd8064c36b4dd40ebecec1109e9cd4eb5862c4932b74410dc"
NOM_SOURCE = REPO_ROOT / ".render-work" / "NomNaTong-Regular.ttf"
NOM_OUTPUT = REPO_ROOT / "fonts" / "nom-atlas-subset.woff2"
NOM_URL = "https://github.com/nomfoundation/font/releases/download/v5.20/NomNaTong-Regular.ttf"
NOM_SHA256 = "67a1a68a85566275bbbf72b3501714bbe24628e74f1762ea812a5bd3a8d606e1"
PLAN_SOURCE = REPO_ROOT / ".render-work" / "PlangothicP1-Regular.ttf"
PLAN_OUTPUT = REPO_ROOT / "fonts" / "atlas-rare-han.woff2"
PLAN_URL = "https://github.com/Losketch/Plangothic-Project/releases/download/V2.9.5795/PlangothicP1-Regular.ttf"
PLAN_SHA256 = "322a96735fd2ee13bb58337e338d891eda3c3a8231f866222e684c9a4b1b5833"
DEFAULT_PAGES = (REPO_ROOT / "index.html", REPO_ROOT / "life.html", REPO_ROOT / "observatory.html")

LIFE_PAGE = REPO_ROOT / 'life.html'
LIFE_SOURCE_ROOTS = (
    (REPO_ROOT / 'assets' / 'life' / 'styles').resolve(),
    (REPO_ROOT / 'assets' / 'life' / 'scripts').resolve(),
    (REPO_ROOT / 'assets' / 'life' / 'observatory').resolve(),
)
LIFE_DATA_ROOTS = (
    REPO_ROOT / 'assets' / 'maps' / 'relief',
    REPO_ROOT / 'assets' / 'maps' / 'regions',
    REPO_ROOT / 'assets' / 'maps' / 'administrative',
    REPO_ROOT / 'assets' / 'maps' / 'settlements',
    REPO_ROOT / 'assets' / 'maps' / 'hierarchy',
    REPO_ROOT / 'assets' / 'maps' / 'encyclopedia',
    REPO_ROOT / 'assets' / 'maps' / 'world-atlas',
)

# Space is needed even if a future page happens to contain no literal spaces.
ALWAYS_KEEP = {0x20}


def text_codepoints(text: str) -> set[int]:
    decoded = unescape(text)
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match[1], 16)), decoded)
    return {ord(char) for char in decoded if char not in "\r\n\t"}


def is_cjk(codepoint: int) -> bool:
    return any(start <= codepoint <= end for start, end in (
        (0x2E80, 0x9FFF), (0xAC00, 0xD7AF), (0xF900, 0xFAFF),
        (0xFE10, 0xFE1F), (0xFE30, 0xFE4F), (0xFF00, 0xFFEF), (0x20000, 0x323AF),
    ))


def resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else REPO_ROOT / path


def blank_cjk_codepoints(font: TTFont, codepoints: set[int]) -> set[int]:
    glyphs = font.getGlyphSet()
    blank = set()
    for codepoint, name in (font.getBestCmap() or {}).items():
        if codepoint not in codepoints or not is_cjk(codepoint) or chr(codepoint).isspace():
            continue
        pen = BoundsPen(glyphs)
        glyphs[name].draw(pen)
        if pen.bounds is None:
            blank.add(codepoint)
    return blank


class LifeSourceReferenceParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.references: list[tuple[str, str]] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        self._record_reference(tag, attrs)

    def handle_startendtag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        self._record_reference(tag, attrs)

    def _record_reference(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        values = {name.casefold(): value for name, value in attrs if value}
        reference = None
        expected_suffix = None
        if tag.casefold() == 'link':
            reference = values.get('href')
            expected_suffix = '.css'
        elif tag.casefold() == 'script':
            reference = values.get('src')
            expected_suffix = '.js'
        if reference and expected_suffix:
            self.references.append((reference, expected_suffix))


def referenced_life_sources(page: Path, text: str) -> list[Path]:
    if page.resolve() not in {LIFE_PAGE.resolve(), (REPO_ROOT / 'observatory.html').resolve()}:
        return []

    parser = LifeSourceReferenceParser()
    parser.feed(text)
    parser.close()

    sources: list[Path] = []
    seen: set[Path] = set()
    for reference, expected_suffix in parser.references:
        try:
            parsed = urlsplit(reference)
        except ValueError:
            continue
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue

        reference_path = unquote(parsed.path)
        try:
            candidate = (
                REPO_ROOT / reference_path.lstrip('/\\')
                if reference_path.startswith(('/', '\\'))
                else page.parent / reference_path
            ).resolve()
        except OSError:
            continue
        if candidate.suffix.casefold() != expected_suffix:
            continue
        if not any(candidate.is_relative_to(root) for root in LIFE_SOURCE_ROOTS):
            continue
        if candidate not in seen:
            sources.append(candidate)
            seen.add(candidate)
    return sources


def collect_codepoints(pages: list[Path]) -> set[int]:
    codepoints = set(ALWAYS_KEEP)
    scanned_life_sources: set[Path] = set()
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise SystemExit(f"Page source does not exist: {page}") from exc
        except UnicodeDecodeError as exc:
            raise SystemExit(f"Page source is not valid UTF-8: {page}") from exc

        # CR/LF/TAB control layout but do not need font glyphs. Other Unicode
        # format and combining characters are retained when the font supports
        # them (for example variation selectors).
        codepoints.update(text_codepoints(text))
        for source in referenced_life_sources(page, text):
            if source in scanned_life_sources:
                continue
            scanned_life_sources.add(source)
            try:
                source_text = source.read_text(encoding='utf-8')
            except FileNotFoundError as exc:
                raise SystemExit(
                    f'Referenced Life source does not exist: {source}'
                ) from exc
            except UnicodeDecodeError as exc:
                raise SystemExit(
                    f'Referenced Life source is not valid UTF-8: {source}'
                ) from exc
            codepoints.update(text_codepoints(source_text))
    if any(page.resolve() in {LIFE_PAGE.resolve(), (REPO_ROOT / 'observatory.html').resolve()} for page in pages):
        # Maps are fetched lazily, so the HTML reference parser cannot see
        # their names. Scan shipped data, not the much larger render archive.
        for data_root in LIFE_DATA_ROOTS:
            for source in sorted(data_root.rglob('*.json')):
                data = json.loads(source.read_text(encoding='utf-8'))
                codepoints.update(text_codepoints(json.dumps(data, ensure_ascii=False)))
    if any(page.resolve() in {path.resolve() for path in DEFAULT_PAGES} for page in pages):
        content = json.loads((REPO_ROOT / 'site_content.json').read_text(encoding='utf-8'))
        codepoints.update(text_codepoints(json.dumps(content, ensure_ascii=False)))
        for collection in content.get('life', {}).get('reading', {}).get('collections', []):
            for field in ('articles_file', 'translations_file'):
                if not collection.get(field):
                    continue
                source = (REPO_ROOT / collection[field]).resolve()
                if not source.is_relative_to(REPO_ROOT.resolve()) or source.suffix != '.json':
                    raise SystemExit(f'Invalid reading font source: {source}')
                data = json.loads(source.read_text(encoding='utf-8'))
                codepoints.update(text_codepoints(json.dumps(data, ensure_ascii=False)))
    return codepoints


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def format_bytes(size: int) -> str:
    units = ("B", "KiB", "MiB", "GiB")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.2f} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def build_subset(
    input_font: Path,
    output_font: Path,
    pages: list[Path],
    brotli_quality: int,
    cjk_only: bool = False,
    family_name: str | None = None,
    codepoints: set[int] | None = None,
) -> None:
    if not input_font.is_file():
        raise SystemExit(f"Source font does not exist: {input_font}")
    if input_font.resolve() == output_font.resolve():
        raise SystemExit("Refusing to overwrite the source font; choose another --output.")

    requested = collect_codepoints(pages) if codepoints is None else set(codepoints)
    if cjk_only:
        requested = {codepoint for codepoint in requested if is_cjk(codepoint)}
    source_size = input_font.stat().st_size

    print("Collecting source glyphs...", flush=True)
    source = TTFont(input_font, recalcTimestamp=False, lazy=False)
    if family_name:
        names = {1: family_name, 2: "Regular", 3: family_name + " Regular 1.530", 4: family_name + " Regular", 6: family_name.replace(" ", "") + "-Regular", 16: family_name, 17: "Regular"}
        for record in source["name"].names:
            if record.nameID in names:
                record.string = names[record.nameID].encode(record.getEncoding())
    source_cmap = set((source.getBestCmap() or {}).keys()) - blank_cjk_codepoints(source, requested)
    supported = requested & source_cmap
    missing = requested - source_cmap
    original_glyph_count = len(source.getGlyphOrder())

    if not supported:
        source.close()
        raise SystemExit("None of the collected page characters exist in the source font.")

    options = subset.Options()
    options.flavor = "woff2"
    options.hinting = True
    options.recalc_bounds = False
    options.recalc_timestamp = False
    options.canonical_order = True
    options.drop_tables.append("FFTM")

    print(
        f"Subsetting {len(supported):,} supported code points...",
        flush=True,
    )
    subsetter = subset.Subsetter(options=options)
    subsetter.populate(unicodes=supported)
    subsetter.subset(source)

    output_font.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output_font.stem}-",
            suffix=output_font.suffix,
            dir=output_font.parent,
            delete=False,
        ) as temporary:
            temporary_name = temporary.name

        temporary_path = Path(temporary_name)
        source.flavor = "woff2"
        print(
            f"Encoding WOFF2 (Brotli quality {brotli_quality})...",
            flush=True,
        )

        # fontTools exposes WOFF2 output but not Brotli quality through TTFont.
        # Its internal writer otherwise uses Brotli's very slow quality-11
        # default. Quality 9 is deterministic, produces nearly the same webfont
        # size, and keeps routine site rebuilds practical.
        original_brotli_compress = fonttools_woff2.brotli.compress

        def compress_woff2(data: bytes, mode: int) -> bytes:
            return original_brotli_compress(
                data,
                mode=mode,
                quality=brotli_quality,
            )

        fonttools_woff2.brotli.compress = compress_woff2
        try:
            source.save(temporary_path, reorderTables=True)
        finally:
            fonttools_woff2.brotli.compress = original_brotli_compress
        source.close()

        # Reopen before replacing the public artifact so a failed/corrupt build
        # can never destroy the last good subset.
        check = TTFont(temporary_path, recalcTimestamp=False, lazy=False)
        output_cmap = set((check.getBestCmap() or {}).keys())
        output_glyph_count = len(check.getGlyphOrder())
        check.close()
        lost = supported - output_cmap
        if lost:
            preview = ", ".join(f"U+{value:04X}" for value in sorted(lost)[:8])
            raise RuntimeError(f"Subset validation lost {len(lost)} characters: {preview}")

        os.replace(temporary_path, output_font)
        temporary_name = None
    finally:
        source.close()
        if temporary_name is not None:
            Path(temporary_name).unlink(missing_ok=True)

    output_size = output_font.stat().st_size
    reduction = 100 * (1 - output_size / source_size)
    print(f"{output_font.name} built successfully")
    print("Pages:")
    for page in pages:
        try:
            label = page.resolve().relative_to(REPO_ROOT)
        except ValueError:
            label = page.resolve()
        print(f"  - {label}")
    print(f"Collected Unicode code points: {len(requested):,}")
    print(f"Supported code points retained: {len(supported):,}")
    print(f"Unsupported code points skipped: {len(missing):,}")
    print(f"Glyphs: {original_glyph_count:,} -> {output_glyph_count:,}")
    print(
        f"Size: {format_bytes(source_size)} -> {format_bytes(output_size)} "
        f"({reduction:.1f}% smaller)"
    )
    print(f"Output: {output_font}")
    print(f"SHA-256: {sha256(output_font)}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate the site's EduKai, WenKai and Lanmi WOFF2 subsets, or subset a supplied font."
    )
    parser.add_argument(
        "--check", action="store_true", help="Check that the published subsets cover every current CJK character."
    )
    parser.add_argument(
        "--home", action="store_true", help="Build or check only the homepage fonts and inline unicode ranges."
    )
    parser.add_argument(
        "--font",
        default=str(DEFAULT_FONT),
        help="source EduKai font (default: fonts/edukai-5.0.woff2)",
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_OUTPUT),
        help="generated WOFF2 path (default: fonts/edukai-site-subset.woff2)",
    )
    parser.add_argument(
        "--page",
        action="append",
        dest="pages",
        help=(
            "UTF-8 page/template source to scan; repeat as needed. "
            "Defaults to index.html, life.html and observatory.html."
        ),
    )
    parser.add_argument(
        "--brotli-quality",
        type=int,
        choices=range(0, 12),
        default=9,
        metavar="0..11",
        help="WOFF2 Brotli quality (default: 9; 11 is smaller but much slower)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.home:
        build_home_subsets(args.brotli_quality, check_only=args.check)
        return 0
    pages = (
        [resolve_path(value) for value in args.pages]
        if args.pages
        else list(DEFAULT_PAGES)
    )
    # The lazy atlas corpus is shared by every face. Read it once so all
    # generated subsets and the final audit use the same text snapshot.
    requested = collect_codepoints(pages)
    if args.check:
        validate_coverage(pages, requested)
        if not args.pages:
            build_home_subsets(args.brotli_quality, check_only=True)
        return 0
    build_subset(
        resolve_path(args.font),
        resolve_path(args.output),
        pages,
        args.brotli_quality,
        codepoints=requested,
    )
    if resolve_path(args.font) == DEFAULT_FONT and resolve_path(args.output) == DEFAULT_OUTPUT:
        WENKAI_SOURCE.parent.mkdir(parents=True, exist_ok=True)
        if not WENKAI_SOURCE.is_file():
            subprocess.run(["curl.exe" if os.name == "nt" else "curl", "--fail", "--location", "--retry", "2", "--output", str(WENKAI_SOURCE), WENKAI_URL], check=True)
        if sha256(WENKAI_SOURCE) != WENKAI_SHA256:
            raise SystemExit("WenKai source checksum mismatch; remove the cached download and retry.")
        build_subset(WENKAI_SOURCE, WENKAI_OUTPUT, pages, args.brotli_quality, cjk_only=True, family_name="Site WenKai", codepoints=requested)
        if not LANMI_SOURCE.is_file():
            subprocess.run(["curl.exe" if os.name == "nt" else "curl", "--fail", "--location", "--retry", "2", "--output", str(LANMI_SOURCE), LANMI_URL], check=True)
        if sha256(LANMI_SOURCE) != LANMI_SHA256:
            raise SystemExit("Lanmi source checksum mismatch; supply the documented LANMI_yujian2_jianfan.ttf version.")
        build_subset(LANMI_SOURCE, LANMI_OUTPUT, pages, args.brotli_quality, cjk_only=True, codepoints=requested)
        if not NOM_SOURCE.is_file():
            subprocess.run(["curl.exe" if os.name == "nt" else "curl", "--fail", "--location", "--retry", "2", "--output", str(NOM_SOURCE), NOM_URL], check=True)
        if sha256(NOM_SOURCE) != NOM_SHA256:
            raise SystemExit("The Nôm source checksum does not match release v5.20.")
        build_subset(NOM_SOURCE, NOM_OUTPUT, pages, args.brotli_quality, cjk_only=True, codepoints={0x22102,0x23DF7,0x24176,0x3171E})
        if not PLAN_SOURCE.is_file():
            subprocess.run(["curl.exe" if os.name=="nt" else "curl","--fail","--location","--retry","2","--output",str(PLAN_SOURCE),PLAN_URL],check=True)
        if sha256(PLAN_SOURCE)!=PLAN_SHA256:raise SystemExit("Plangothic source checksum mismatch.")
        build_subset(PLAN_SOURCE,PLAN_OUTPUT,pages,args.brotli_quality,cjk_only=True,family_name="Atlas Rare Han",codepoints={0x2AE29})
        update_site_font_versions()
        validate_coverage(pages, requested)
        if not args.pages:
            build_home_subsets(args.brotli_quality)
    return 0


def update_site_font_versions() -> None:
    """Invalidate cached fonts whenever a newly added map name adds glyphs."""
    path = REPO_ROOT / 'assets/life/styles/01-foundation-sky.css'
    text = path.read_text(encoding='utf-8')
    for output in (DEFAULT_OUTPUT, WENKAI_OUTPUT, LANMI_OUTPUT, NOM_OUTPUT, PLAN_OUTPUT):
        pattern = r'(' + re.escape(output.name) + r'\?v=)[^\x27\")\s]+'
        text, count = re.subn(pattern, lambda match: match[1] + sha256(output)[:12], text)
        if count != 1:
            raise SystemExit(f'Expected one site font URL for {output.name}; found {count}.')
    path.write_text(text, encoding='utf-8')


def collect_home_codepoints(*, ui_only: bool = False) -> set[int]:
    page = REPO_ROOT / "index.html"
    text = page.read_text(encoding="utf-8")
    if ui_only:
        # The display face is only used for labels. Keep paper abstracts and
        # other long-form text in the body face and its WenKai fallback.
        translation_block = re.search(r"const i18n = (\{.*?\});", text, re.S)
        translations = json.loads(translation_block.group(1))
        requested = text_codepoints("简繁" + text[translation_block.end():])
        for data in translations.values():
            for key, value in data.items():
                if key.startswith(("nav_", "title_", "life_card_", "journal_", "cap_")) or key in {
                    "all", "mobile", "benchmark", "reasoning", "multi", "equal", "corresponding", "lead", "hero_name",
                    "other_name", "hero_location", "news_read", "grant", "patent", "software",
                }:
                    requested.update(text_codepoints(value))
    else:
        requested = text_codepoints(text)
    parser = LifeSourceReferenceParser()
    parser.feed(text)
    parser.close()
    sources = {REPO_ROOT / "assets/pet-summon.js"}
    for reference, suffix in parser.references:
        parsed = urlsplit(reference)
        if parsed.scheme or parsed.netloc or not parsed.path:
            continue
        source = (REPO_ROOT / unquote(parsed.path).lstrip("/\\")).resolve()
        if source.is_relative_to(REPO_ROOT.resolve()) and source.suffix == suffix:
            sources.add(source)
    for source in sources:
        requested.update(text_codepoints(source.read_text(encoding="utf-8")))
    return {codepoint for codepoint in requested if is_cjk(codepoint)}


def font_unicode_range(codepoints: set[int]) -> str:
    ranges = []
    for codepoint in sorted(codepoints):
        if ranges and codepoint == ranges[-1][1] + 1:
            ranges[-1][1] = codepoint
        else:
            ranges.append([codepoint, codepoint])
    return ", ".join(
        f"U+{start:X}" if start == end else f"U+{start:X}-{end:X}"
        for start, end in ranges
    )


def home_font_face(family: str, output: Path, codepoints: set[int]) -> str:
    adjustment = "            size-adjust: 120%;\n" if family == "Lanmi Kai" else ""
    return (
        "        @font-face {\n"
        f"            font-family: '{family}';\n"
        f"            src: url('fonts/{output.name}?v={sha256(output)[:12]}') format('woff2');\n"
        f"{adjustment}"
        "            font-weight: 400;\n"
        "            font-style: normal;\n"
        "            font-display: swap;\n"
        f"            unicode-range: {font_unicode_range(codepoints)};\n"
        "        }"
    )


def build_home_subsets(brotli_quality: int, check_only: bool = False) -> None:
    requested = collect_home_codepoints()
    page = REPO_ROOT / "index.html"
    document = page.read_text(encoding="utf-8")
    faces = (
        ("EduKai", DEFAULT_FONT, REPO_ROOT / "fonts/edukai-home-subset.woff2"),
        ("Lanmi Kai", LANMI_SOURCE, REPO_ROOT / "fonts/lanmi-home-subset.woff2"),
        ("Site WenKai", WENKAI_SOURCE, REPO_ROOT / "fonts/wenkai-home-subset.woff2"),
    )
    coverage = {}
    for family, source, output in faces:
        if not check_only:
            if source in (LANMI_SOURCE, WENKAI_SOURCE):
                expected, url = (LANMI_SHA256, LANMI_URL) if source == LANMI_SOURCE else (WENKAI_SHA256, WENKAI_URL)
                source.parent.mkdir(parents=True, exist_ok=True)
                if not source.is_file():
                    subprocess.run(["curl.exe" if os.name == "nt" else "curl", "--fail", "--location", "--retry", "2", "--output", str(source), url], check=True)
                if sha256(source) != expected:
                    raise SystemExit(f"Source checksum mismatch: {source}")
            needed = requested
            if family == "Lanmi Kai":
                needed = collect_home_codepoints(ui_only=True)
            build_subset(source, output, [page], brotli_quality, cjk_only=True,
                         family_name=family if family == "Site WenKai" else None, codepoints=needed)
        with TTFont(output) as font:
            coverage[family] = set(font.getBestCmap())
            if blank_cjk_codepoints(font, coverage[family]):
                raise SystemExit(f"{output.name} has blank CJK mappings.")
        if coverage[family] - requested:
            raise SystemExit(f"{output.name} contains characters outside the homepage; rebuild with --home.")
        face = home_font_face(family, output, coverage[family])
        pattern = r"        @font-face \{\s+font-family: '" + re.escape(family) + r"';[^}]+\}"
        matches = list(re.finditer(pattern, document))
        if len(matches) != 1:
            raise SystemExit(f"Expected one homepage declaration for {family}.")
        if check_only and matches[0].group() != face:
            raise SystemExit(f"Homepage {family} declaration is stale; rebuild with --home.")
        document = re.sub(pattern, lambda match: face, document)
    for family in ("EduKai", "Lanmi Kai"):
        missing = requested - (coverage[family] | coverage["Site WenKai"])
        if missing:
            preview = " ".join(f"{chr(value)} (U+{value:04X})" for value in sorted(missing))
            raise SystemExit(
                f"Homepage {family}: missing characters: {preview}. "
                "Run `python scripts/build-edukai-subset.py --home` and commit the regenerated subsets."
            )
    body_missing = requested - coverage["Site WenKai"]
    if body_missing:
        preview = " ".join(f"{chr(value)} (U+{value:04X})" for value in sorted(body_missing))
        raise SystemExit(f"Homepage WenKai body is missing characters: {preview}.")
    if not check_only:
        page.write_text(document, encoding="utf-8")
    total = sum(output.stat().st_size for _, _, output in faces)
    print(f"Homepage coverage passed: {len(requested)} CJK characters; {format_bytes(total)} across three fonts.")


def validate_coverage(pages: list[Path], codepoints: set[int] | None = None) -> None:
    requested = {codepoint for codepoint in (collect_codepoints(pages) if codepoints is None else codepoints) if is_cjk(codepoint)}
    with TTFont(WENKAI_OUTPUT) as font:
        blank = blank_cjk_codepoints(font, requested)
        if blank:
            raise SystemExit(f"WenKai contains {len(blank)} blank CJK mappings; rebuild the font subsets.")
        fallback = set(font.getBestCmap())
    for font_file in (NOM_OUTPUT,PLAN_OUTPUT):
        with TTFont(font_file) as font:
            fallback.update(set(font.getBestCmap()) - blank_cjk_codepoints(font, requested))
    for label, path in (("Body", DEFAULT_OUTPUT), ("UI", LANMI_OUTPUT)):
        with TTFont(path) as font:
            blank = blank_cjk_codepoints(font, requested)
            if blank:
                preview = " ".join(f"U+{value:04X}" for value in sorted(blank))
                raise SystemExit(f"{label}: blank CJK mappings block font fallback: {preview}; rebuild the subsets.")
            coverage = set(font.getBestCmap()) | fallback
        missing = requested - coverage
        if missing:
            preview = " ".join(f"{chr(value)} (U+{value:04X})" for value in sorted(missing))
            raise SystemExit(
                f"{label}: missing {len(missing)} CJK characters: {preview}. "
                "Run `python scripts/build-edukai-subset.py` and commit the regenerated subsets."
            )
        print(f"{label} CJK coverage passed: {len(requested):,} unique characters; no missing glyphs.")


if __name__ == "__main__":
    sys.exit(main())
