from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import unicodedata
from datetime import date as calendar_date
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent
CONTENT_FILE = ROOT / "site_content.json"
USERBOX_TEMPLATES_FILE = ROOT / "assets/life/userboxes/templates.json"
LANGS = ("en", "zh-CN", "zh-TW")
THOUGHT_COLLAPSE_CHARS = 700
MONTH_NAMES = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)
GALAXY_STREAMS = ("gallery", "shelf", "thoughts")
AUTO_MOMENT_PREFIX = "__auto__"
STAR_CONTENT_BUDGET = 48
STAR_TEXT_COLUMNS = 42
CONSTELLATION_HIP_ORDER = {
    "gallery": (746, 3179, 4427, 6686, 8886),
    "footprints": (54061, 53910, 58001, 59774, 62956, 65378, 67301),
    "shelf": (91262, 91971, 92420, 93194, 92791),
    "thoughts": (102098, 100453, 95947, 97165, 102488),
    "friends": (36850, 37826, 32246, 35550, 30343, 31681),
    "profile": (26207, 27989, 24436, 25336, 27366, 26311, 26727, 25930),
    "wine": (56633, 55282, 53740, 55705, 54682, 55687, 57283, 58188),
    "wishlist": (101958, 102532, 102281, 101769, 101421),
}
CONSTELLATION_HIPS = {
    stream: set(hips)
    for stream, hips in CONSTELLATION_HIP_ORDER.items()
}


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def lang_value(mapping: dict[str, Any], lang: str) -> str:
    if not isinstance(mapping, dict):
        return "" if mapping is None else str(mapping)
    return str(mapping.get(lang) or mapping.get("en") or "")


def key_for(prefix: str, item: dict[str, Any], index: int, suffix: str = "") -> str:
    base = str(item.get("id") or f"{prefix}_{index + 1}")
    return f"{base}_{suffix}" if suffix else base


def json_js(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=4)


def format_moment_date(moment: dict[str, Any], lang: str) -> str:
    custom = lang_value(moment.get("date_label", {}), lang)
    if custom:
        return custom

    value = str(moment.get("date") or "").strip()
    match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", value)
    if not match:
        return {"en": "Undated", "zh-CN": "未标日期", "zh-TW": "未標日期"}[lang]

    year, month_text, day_text = match.groups()
    if not month_text:
        return year

    month = int(month_text)
    if not 1 <= month <= 12:
        return value
    if lang == "en":
        return f"{MONTH_NAMES[month]} {int(day_text)}, {year}" if day_text else f"{MONTH_NAMES[month]} {year}"
    suffix = f"{year}年{month}月"
    return f"{suffix}{int(day_text)}日" if day_text else suffix


def moment_sort_key(moment: dict[str, Any]) -> tuple[int, str]:
    date = str(moment.get("date") or "")
    # Python's sort is stable, so equal/undated moments retain the editor's
    # explicit up/down order instead of being silently reordered by ID.
    return (1 if not date else 0, date)


def star_binding(content: dict[str, Any], stream: str, entry_id: str) -> int | None:
    value = content.get("life", {}).get("star_bindings", {}).get(stream, {}).get(entry_id)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def validate_content(
    content: dict[str, Any],
    *,
    require_star_bindings: bool = True,
) -> None:
    """Reject ambiguous IDs and broken galaxy references before writing HTML."""
    errors: list[str] = []
    home = content.get("home", {})
    life = content.get("life", {})
    errors.extend(validate_reading(content))

    collections = (
        ("home.news", home.get("news", [])),
        ("home.publications", home.get("publications", [])),
        ("home.projects", home.get("projects", [])),
        ("home.gallery", home.get("gallery", [])),
        ("life.profile.userboxes", life.get("profile", {}).get("userboxes", [])),
        ("life.wine.entries", life.get("wine", {}).get("entries", [])),
        ("life.wishlist.entries", life.get("wishlist", {}).get("entries", [])),
        ("life.reading.collections", life.get("reading", {}).get("collections", [])),
        ("life.gallery", life.get("gallery", [])),
        ("life.shelf", life.get("shelf", [])),
        ("life.thoughts", life.get("thoughts", [])),
        ("life.friends", life.get("friends", [])),
        ("life.moments", life.get("moments", [])),
    )
    for label, items in collections:
        seen: set[str] = set()
        for index, item in enumerate(items):
            raw_id = item.get("id") if isinstance(item, dict) else None
            item_id = str(raw_id or "").strip()
            if not item_id:
                errors.append(f"{label}[{index}] 缺少非空 ID")
            elif isinstance(raw_id, str) and raw_id != item_id:
                errors.append(f"{label}[{index}] 的 ID 不能含首尾空格：{raw_id!r}")
            elif item_id in seen:
                errors.append(f"{label} 含有重复 ID：{item_id}")
            else:
                seen.add(item_id)

    item_ids_by_stream = {
        stream: {
            str(item.get("id")).strip()
            for item in life.get(stream, [])
            if isinstance(item, dict) and str(item.get("id") or "").strip()
        }
        for stream in GALAXY_STREAMS
    }
    referenced_by: dict[tuple[str, str], str] = {}

    for index, moment in enumerate(life.get("moments", [])):
        if not isinstance(moment, dict):
            errors.append(f"life.moments[{index}] 必须是对象")
            continue

        moment_id = str(moment.get("id") or f"#{index + 1}").strip()
        if moment_id.startswith(AUTO_MOMENT_PREFIX):
            errors.append(
                f"银河时刻 {moment_id} 使用了保留前缀 {AUTO_MOMENT_PREFIX}"
            )
        raw_stream = str(moment.get("stream") or "")
        stream = raw_stream.strip()
        if raw_stream != stream:
            errors.append(f"银河时刻 {moment_id} 的 stream 不能含首尾空格")
        if stream not in GALAXY_STREAMS:
            errors.append(
                f"银河时刻 {moment_id} 的 stream 必须是 gallery、shelf 或 thoughts"
            )
            continue

        raw_item_ids = moment.get("item_ids")
        if not isinstance(raw_item_ids, list) or not raw_item_ids:
            errors.append(f"银河时刻 {moment_id} 至少要引用一个 {stream} 条目")
            continue

        local_seen: set[str] = set()
        for raw_item_id in raw_item_ids:
            raw_item_text = str(raw_item_id)
            item_id = raw_item_text.strip()
            if not item_id:
                errors.append(f"银河时刻 {moment_id} 含有空的条目 ID")
                continue
            if raw_item_text != item_id:
                errors.append(f"银河时刻 {moment_id} 的条目 ID 不能含首尾空格：{raw_item_text!r}")
                continue
            if item_id in local_seen:
                errors.append(f"银河时刻 {moment_id} 重复引用了 {item_id}")
                continue
            local_seen.add(item_id)
            if item_id not in item_ids_by_stream[stream]:
                errors.append(f"银河时刻 {moment_id} 引用了不存在的 {stream} 条目：{item_id}")
                continue
            reference_key = (stream, item_id)
            if reference_key in referenced_by:
                errors.append(
                    f"{stream} 条目 {item_id} 同时被银河时刻 "
                    f"{referenced_by[reference_key]} 和 {moment_id} 引用"
                )
            else:
                referenced_by[reference_key] = moment_id

        raw_date_value = str(moment.get("date") or "")
        date_value = raw_date_value.strip()
        if raw_date_value != date_value:
            errors.append(f"银河时刻 {moment_id} 的日期不能含首尾空格")
        if date_value:
            match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", date_value)
            if not match:
                errors.append(
                    f"银河时刻 {moment_id} 的日期必须是 YYYY、YYYY-MM 或 YYYY-MM-DD"
                )
            else:
                year_text, month_text, day_text = match.groups()
                try:
                    calendar_date(
                        int(year_text),
                        int(month_text or 1),
                        int(day_text or 1),
                    )
                except ValueError:
                    errors.append(f"银河时刻 {moment_id} 的日期无效：{date_value}")

        prominence = moment.get("prominence", 1)
        try:
            prominence_number = float(prominence)
        except (TypeError, ValueError):
            prominence_number = 0
        if prominence_number not in (1, 2, 3):
            errors.append(f"银河时刻 {moment_id} 的 prominence 必须是 1、2 或 3")

    countries_seen: set[str] = set()
    for index, country in enumerate(life.get("footprints", {}).get("visited_countries", [])):
        map_name = str(country.get("map_name") or "").strip() if isinstance(country, dict) else ""
        if not map_name:
            errors.append(f"life.footprints.visited_countries[{index}] 缺少 GeoJSON map_name")
        elif map_name in countries_seen:
            errors.append(f"到访国家和地区含有重复 map_name：{map_name}")
        else:
            countries_seen.add(map_name)

    if not errors:
        expected_entries = {
            stream: set(entry_ids)
            for stream, entry_ids in star_entry_ids(content).items()
        }
        bindings = life.get("star_bindings", {})
        if not isinstance(bindings, dict):
            errors.append("life.star_bindings 必须是对象")
            bindings = {}
        unknown_streams = sorted(set(bindings) - set(expected_entries))
        for stream in unknown_streams:
            errors.append(f"life.star_bindings 含有未知板块：{stream}")
        for stream, expected_ids in expected_entries.items():
            stream_bindings = bindings.get(stream, {})
            if not isinstance(stream_bindings, dict):
                errors.append(f"life.star_bindings.{stream} 必须是对象")
                continue
            for entry_id in sorted(expected_ids):
                hip = stream_bindings.get(entry_id)
                if hip is None and require_star_bindings:
                    errors.append(f"{stream} 条目 {entry_id} 尚未绑定星座恒星")
                elif hip is not None and (
                    not isinstance(hip, int)
                    or isinstance(hip, bool)
                    or hip not in CONSTELLATION_HIPS[stream]
                ):
                    errors.append(f"{stream} 条目 {entry_id} 绑定了不属于该星座的 HIP：{hip}")
            if require_star_bindings:
                for entry_id in stream_bindings:
                    if entry_id not in expected_ids:
                        errors.append(f"life.star_bindings.{stream} 含有悬空条目：{entry_id}")

            if not require_star_bindings:
                for entry_id, hip in stream_bindings.items():
                    if entry_id in expected_ids:
                        continue
                    if (
                        not isinstance(hip, int)
                        or isinstance(hip, bool)
                        or hip not in CONSTELLATION_HIPS[stream]
                    ):
                        errors.append(
                            f"life.star_bindings.{stream} 的悬空条目 "
                            f"{entry_id} 含有非法 HIP：{hip}"
                        )

    if errors:
        raise ValueError("内容数据校验失败：\n- " + "\n- ".join(errors))


def resolved_moments(content: dict[str, Any], stream: str) -> list[dict[str, Any]]:
    life = content["life"]
    items = list(life.get(stream, []))
    by_id = {str(item.get("id")): item for item in items if item.get("id")}
    moments: list[dict[str, Any]] = []
    referenced: set[str] = set()

    for raw in life.get("moments", []):
        if raw.get("stream") != stream:
            continue
        item_ids = [str(item_id) for item_id in raw.get("item_ids", [])]
        resolved = [by_id[item_id] for item_id in item_ids if item_id in by_id]
        if not resolved:
            continue
        moment = dict(raw)
        moment["_items"] = resolved
        moments.append(moment)
        referenced.update(item_id for item_id in item_ids if item_id in by_id)

    unreferenced = [item for item in items if str(item.get("id")) not in referenced]
    if unreferenced:
        fallback_copy = {
            "gallery": {
                "en": "More photographs",
                "zh-CN": "更多光影",
                "zh-TW": "更多光影",
            },
            "shelf": {
                "en": "More from the shelf",
                "zh-CN": "更多书影",
                "zh-TW": "更多書影",
            },
            "thoughts": {
                "en": "More thoughts",
                "zh-CN": "更多随笔",
                "zh-TW": "更多隨筆",
            },
        }[stream]
        for item in unreferenced:
            item_id = str(item.get("id"))
            moments.append(
                {
                    "id": f"{AUTO_MOMENT_PREFIX}{stream}__{item_id}",
                    "stream": stream,
                    "date": "",
                    "date_label": {
                        "en": "Undated",
                        "zh-CN": "未标日期",
                        "zh-TW": "未標日期",
                    },
                    "location": {},
                    "summary": fallback_copy,
                    "item_ids": [item_id],
                    "prominence": 1,
                    "_items": [item],
                }
            )

    return sorted(moments, key=moment_sort_key)


def star_entry_ids(content: dict[str, Any]) -> dict[str, list[str]]:
    """Return selectable Life entries in the same stable order used by the page."""
    return {
        "gallery": [
            str(moment["id"])
            for moment in resolved_moments(content, "gallery")
        ],
        "footprints": ["footprints-map"],
        "shelf": [
            str(moment["id"])
            for moment in resolved_moments(content, "shelf")
        ],
        "thoughts": [
            str(moment["id"])
            for moment in resolved_moments(content, "thoughts")
        ],
        "friends": [
            str(friend["id"])
            for friend in content["life"].get("friends", [])
        ],
        "profile": [],
        "wine": [],
        "wishlist": [],
    }


def display_columns(value: Any) -> int:
    """Approximate rendered text width in a narrow Life content panel."""
    text = html.unescape(re.sub(r"<[^>]*>", "", str(value or "")))
    return sum(
        2 if unicodedata.east_asian_width(character) in {"W", "F", "A"} else 1
        for character in text
    )


def text_lines(value: Any) -> int:
    """Estimate wrapped lines, taking the longest localized variant."""
    if isinstance(value, dict):
        variants = [value.get(lang, "") for lang in LANGS]
        return max((text_lines(variant) for variant in variants), default=1)
    physical_lines = str(value or "").splitlines() or [""]
    return sum(
        max(1, (display_columns(line) + STAR_TEXT_COLUMNS - 1) // STAR_TEXT_COLUMNS)
        for line in physical_lines
    )


def moment_header_weight(moment: dict[str, Any]) -> int:
    date_lines = max(text_lines(format_moment_date(moment, lang)) for lang in LANGS)
    return (
        4
        + date_lines
        + text_lines(moment.get("location", {}))
        + text_lines(moment.get("summary", {}))
    )


def star_entry_weights(content: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Estimate fully expanded content height in consistent panel-line units."""
    life = content["life"]
    weights: dict[str, dict[str, int]] = {
        stream: {}
        for stream in CONSTELLATION_HIP_ORDER
    }

    for stream in GALAXY_STREAMS:
        for moment in resolved_moments(content, stream):
            entry_id = str(moment["id"])
            weight = moment_header_weight(moment)
            items = moment.get("_items", [])
            if stream == "gallery":
                weight += max(1, len(items)) * 13
            elif stream == "shelf":
                weight += sum(
                    4
                    + text_lines(item.get("title", ""))
                    + text_lines(item.get("comment", {}))
                    for item in items
                )
            else:
                weight += sum(
                    4
                    + text_lines(item.get("date", {}))
                    + text_lines(item.get("text", {}))
                    for item in items
                )
            weights[stream][entry_id] = max(1, weight)

    weights["footprints"]["footprints-map"] = STAR_CONTENT_BUDGET
    for friend in life.get("friends", []):
        entry_id = str(friend.get("id") or "")
        weights["friends"][entry_id] = 5 + text_lines(friend.get("label", ""))
    return weights


def assign_missing_star_bindings(content: dict[str, Any]) -> bool:
    """Fill one real star until its expanded content becomes too long.

    Existing valid bindings remain stable. New entries follow rendered order,
    continue on the current star while its estimated full height stays within
    the soft budget, then advance along the constellation's real-star path.
    """
    life = content.setdefault("life", {})
    existing = life.get("star_bindings", {})
    if not isinstance(existing, dict):
        existing = {}

    weights = star_entry_weights(content)
    rebuilt: dict[str, dict[str, int]] = {}
    for stream, entry_ids in star_entry_ids(content).items():
        path = CONSTELLATION_HIP_ORDER[stream]
        old_stream = existing.get(stream, {})
        if not isinstance(old_stream, dict):
            old_stream = {}

        loads = {hip: 0 for hip in path}
        stream_bindings: dict[str, int] = {}
        for entry_id in entry_ids:
            hip = old_stream.get(entry_id)
            if isinstance(hip, int) and not isinstance(hip, bool) and hip in loads:
                stream_bindings[entry_id] = hip
                loads[hip] += weights[stream].get(entry_id, 1)

        cursor = 0
        for entry_id in entry_ids:
            if entry_id in stream_bindings:
                cursor = path.index(stream_bindings[entry_id])
                continue
            weight = weights[stream].get(entry_id, 1)
            hip = path[cursor]
            if loads[hip] and loads[hip] + weight > STAR_CONTENT_BUDGET:
                candidates = [
                    path[(cursor + offset) % len(path)]
                    for offset in range(1, len(path) + 1)
                ]
                fitting = [
                    candidate
                    for candidate in candidates
                    if loads[candidate] == 0
                    or loads[candidate] + weight <= STAR_CONTENT_BUDGET
                ]
                if fitting:
                    hip = fitting[0]
                else:
                    distance = {candidate: index for index, candidate in enumerate(candidates)}
                    hip = min(candidates, key=lambda candidate: (loads[candidate], distance[candidate]))
                cursor = path.index(hip)
            stream_bindings[entry_id] = hip
            loads[hip] += weight

        rebuilt[stream] = stream_bindings

    changed = life.get("star_bindings") != rebuilt
    life["star_bindings"] = rebuilt
    return changed


def moment_seed(moment_id: str) -> int:
    return int(hashlib.sha1(moment_id.encode("utf-8")).hexdigest()[:8], 16)


def load_content(root: Path = ROOT, *, resolve_external: bool = True) -> dict[str, Any]:
    content = json.loads((root / "site_content.json").read_text(encoding="utf-8"))
    # Narrow updates can use the authored JSON without loading unrelated archives.
    # Full-site and Life generation retain external article resolution by default.
    if not resolve_external:
        return content
    for collection in content.get("life", {}).get("reading", {}).get("collections", []):
        if not collection.get("articles_file"):
            continue
        article_path = (root / collection["articles_file"]).resolve()
        if not article_path.is_relative_to(root.resolve()) or article_path.suffix != ".json":
            raise ValueError("拾文文章文件必须是站点目录内的 JSON 文件")
        articles = json.loads(article_path.read_text(encoding="utf-8"))
        if not isinstance(articles, list):
            raise ValueError("拾文文章文件必须包含文章数组")
        collection["articles"] = articles
        if collection.get("translations_file"):
            translation_path = (root / collection["translations_file"]).resolve()
            if not translation_path.is_relative_to(root.resolve()) or translation_path.suffix != ".json":
                raise ValueError("拾文译文文件必须是站点目录内的 JSON 文件")
            translations = json.loads(translation_path.read_text(encoding="utf-8"))
            if not isinstance(translations, dict) or set(translations) != {article["id"] for article in articles}:
                raise ValueError("拾文译文必须与原文文章 ID 一一对应")
            for article in articles:
                article["translations"] = translations[article["id"]]
    return content


def plain_html_text(value: Any) -> str:
    return html.unescape(re.sub(r"<[^>]*>", "", str(value or ""))).strip()


def replace_region(text: str, name: str, replacement: str, fallback_pattern: str) -> str:
    start = f"<!-- SITEGEN:{name}_START -->"
    end = f"<!-- SITEGEN:{name}_END -->"
    replacement_text = replacement.rstrip()

    if start in text and end in text:
        wrapped = f"{start}\n{replacement_text}\n{end}"
        pattern = re.compile(r"^[ \t]*" + re.escape(start) + r"\s*.*?^[ \t]*" + re.escape(end), re.S | re.M)
        text, count = pattern.subn(lambda _match: wrapped, text, count=1)
    else:
        wrapped = replacement_text
        text, count = re.subn(r"^[ \t]*" + fallback_pattern, lambda _match: wrapped, text, count=1, flags=re.S | re.M)

    if count != 1:
        raise RuntimeError(f"Could not replace region {name}")
    return text


def replace_code_region(text: str, name: str, replacement: str, fallback_pattern: str) -> str:
    start = f"/* SITEGEN:{name}_START */"
    end = f"/* SITEGEN:{name}_END */"
    replacement_text = replacement.rstrip()

    if start in text and end in text:
        wrapped = f"{start}\n{replacement_text}\n{end}"
        pattern = re.compile(r"^[ \t]*" + re.escape(start) + r"\s*.*?^[ \t]*" + re.escape(end), re.S | re.M)
        text, count = pattern.subn(lambda _match: wrapped, text, count=1)
    else:
        wrapped = replacement_text
        text, count = re.subn(r"^[ \t]*" + fallback_pattern, lambda _match: wrapped, text, count=1, flags=re.S | re.M)

    if count != 1:
        raise RuntimeError(f"Could not replace code region {name}")
    return text


def home_translations(content: dict[str, Any]) -> dict[str, dict[str, str]]:
    home = content["home"]
    i18n = {
        lang: dict(home["labels"][lang])
        for lang in LANGS
    }

    for lang in LANGS:
        i18n[lang]["hero_name"] = lang_value(home["hero"]["name_html"], lang)
        i18n[lang]["other_name"] = lang_value(home["hero"]["name_html"], "zh-TW" if lang == "en" else "en")
        i18n[lang]["hero_title"] = lang_value(home["hero"]["title"], lang)
        i18n[lang]["hero_bio"] = lang_value(home["hero"]["bio"], lang)
        i18n[lang]["hero_location"] = lang_value(home["hero"]["location"], lang)
        i18n[lang]["life_card_title"] = lang_value(home["life_card"]["title"], lang)
        i18n[lang]["life_card_desc"] = lang_value(home["life_card"]["desc"], lang)

    for index, item in enumerate(home["news"]):
        key = key_for("news", item, index)
        journal = item.get("journal", {})
        for lang in LANGS:
            i18n[lang][key] = lang_value(item.get("text", {}), lang)
            if journal.get("photos"):
                for photo_index, photo in enumerate(journal["photos"]):
                    i18n[lang][f"{key}_journal_photo_{photo_index}_alt"] = esc(lang_value(photo.get("alt", {}), lang))
                continue
            for field in ("body", "caption", "image_alt"):
                value = lang_value(journal.get(field, {}), lang)
                i18n[lang][f"{key}_journal_{field}"] = esc(value or home["labels"][lang][f"journal_{field}"])

    for item in home["publications"]:
        for lang in LANGS:
            i18n[lang]["summary_" + item["id"]] = esc(lang_value(item.get("summary", {}), lang))

    for index, item in enumerate(home["projects"]):
        key = key_for("proj", item, index)
        for lang in LANGS:
            i18n[lang][f"proj_{key}"] = lang_value(item.get("desc", {}), lang)

    for index, item in enumerate(home["gallery"]):
        key = key_for("cap", item, index)
        for lang in LANGS:
            i18n[lang][f"cap_{key}"] = lang_value(item.get("caption", {}), lang)

    return i18n


def render_home_i18n(content: dict[str, Any]) -> str:
    return "/* ===== i18n Content ===== */\nconst i18n = " + json_js(home_translations(content)) + ";"


def wine_text_values(content: dict[str, Any]) -> dict[str, Any]:
    wine = content["life"].get("wine", {})
    values = {f"wine_{key}": value for key, value in wine.get("copy", {}).items()}
    for item in wine.get("entries", []):
        prefix = f"wine_{item['id']}"
        for key in ("title", "style", "serve", "intro", "recipe_note", "flavour", "adjustment"):
            values[f"{prefix}_{key}"] = item[key]
        for index, ingredient in enumerate(item["ingredients"]):
            values[f"{prefix}_ingredient_{index}"] = ingredient["name"]
        for key in ("method", "tasting"):
            for index, value in enumerate(item[key]):
                values[f"{prefix}_{key}_{index}"] = value
    return values


def shelf_text_values(content: dict[str, Any]) -> dict[str, Any]:
    life = content["life"]
    values = {f"shelf_{key}": value for key, value in life.get("shelf_copy", {}).items()}
    for index, item in enumerate(life["shelf"]):
        key = key_for("shelf", item, index)
        values[key] = item.get("comment", {})
        if not item.get("image"):
            continue
        values[f"shelf_review_{key}"] = item.get("review", {})
        values[f"shelf_image_caption_{key}"] = item.get("image_caption", {})
        for group in ("reviews", "watch"):
            for number, link in enumerate(item.get(group, [])):
                for field in ("label", "note"):
                    values[f"shelf_{group}_{key}_{number}_{field}"] = link.get(field, {})
    return values


def wishlist_text_values(content: dict[str, Any]) -> dict[str, Any]:
    wishlist = content["life"].get("wishlist", {})
    values = {f"wishlist_{key}": value for key, value in wishlist.get("copy", {}).items()}
    for item in wishlist.get("entries", []):
        for field in ("title", "description"):
            values[f"wishlist_item_{item['id']}_{field}"] = item.get(field, {})
    return values


def games_text_values(content: dict[str, Any]) -> dict[str, Any]:
    games = content["life"].get("games", {})
    values = {f"games_{key}": value for key, value in games.get("copy", {}).items()}
    for entry in games.get("entries", []):
        for field in ("title", "text"):
            values[f"games_note_{entry['id']}_{field}"] = entry.get(field, {})
    return values


def render_life_i18n(content: dict[str, Any]) -> str:
    life = content["life"]
    home = content["home"]
    i18n = {lang: dict(life["labels"][lang]) for lang in LANGS}
    for key, value in games_text_values(content).items():
        for lang in LANGS:
            i18n[lang][key] = lang_value(value, lang)
    for key, value in reading_text_values(content).items():
        for lang in LANGS:
            i18n[lang][key] = lang_value(value, lang)
    for key, value in wine_text_values(content).items():
        for lang in LANGS:
            i18n[lang][key] = lang_value(value, lang)
    for key, value in wishlist_text_values(content).items():
        for lang in LANGS:
            i18n[lang][key] = lang_value(value, lang)
    for key, value in life.get("friend_portrait", {}).get("copy", {}).items():
        for lang in LANGS:
            i18n[lang][f"friends_{key}"] = lang_value(value, lang)
    for key, value in friend_group_text_values(content).items():
        for lang in LANGS:
            i18n[lang][key] = lang_value(value, lang)
    for friend in life.get("friends", []):
        for photo in friend.get("memories", []):
            if photo.get("image"):
                for lang in LANGS:
                    i18n[lang][f"friend_memory_{photo['id']}"] = lang_value(photo.get("caption", {}), lang)

    action_copy = {
        "en": {"life_action_email": "Email"},
        "zh-CN": {"life_action_email": "邮件"},
        "zh-TW": {"life_action_email": "郵件"},
    }
    for lang in LANGS:
        i18n[lang]["life_about_name"] = plain_html_text(
            lang_value(home["hero"].get("name_html", {}), lang)
        )
        i18n[lang]["life_about_title"] = plain_html_text(
            lang_value(home["hero"].get("title", {}), lang)
        )
        i18n[lang]["life_about_bio"] = lang_value(home["hero"].get("bio", {}), lang)
        i18n[lang]["life_about_location"] = lang_value(home["hero"].get("location", {}), lang)
        i18n[lang].update(action_copy[lang])
        for key, value in life["profile"]["copy"].items():
            i18n[lang][f"profile_{key}"] = lang_value(value, lang)
        for box in life["profile"].get("userboxes", []):
            i18n[lang][f"userbox_{box['id']}"] = lang_value(box.get("text", {}), lang)

    for index, item in enumerate(life["gallery"]):
        key = key_for("cap", item, index)
        for lang in LANGS:
            i18n[lang][f"cap_{key}"] = lang_value(item.get("caption", {}), lang)

    for key, value in shelf_text_values(content).items():
        for lang in LANGS:
            i18n[lang][key] = lang_value(value, lang)

    for index, item in enumerate(life["thoughts"]):
        key = key_for("thought", item, index)
        date_key = f"date_{key}"
        for lang in LANGS:
            i18n[lang][date_key] = lang_value(item.get("date", {}), lang)
            i18n[lang][key] = lang_value(item.get("text", {}), lang)

    for stream in GALAXY_STREAMS:
        for moment in resolved_moments(content, stream):
            moment_id = str(moment.get("id") or "")
            for lang in LANGS:
                i18n[lang][f"moment_date_{moment_id}"] = format_moment_date(moment, lang)
                i18n[lang][f"moment_location_{moment_id}"] = lang_value(moment.get("location", {}), lang)
                i18n[lang][f"moment_summary_{moment_id}"] = lang_value(moment.get("summary", {}), lang)

    return "/* ===== i18n ===== */\nconst i18n = " + json_js(i18n) + ";"


def home_icon(name: str) -> str:
    return f'<svg class="icon" aria-hidden="true"><use href="#icon-{esc(name)}"/></svg>'


def render_home_hero(content: dict[str, Any]) -> str:
    hero = content["home"]["hero"]
    def profile_link(label: str, icon: str, url: str) -> str:
        attrs = (f'href="{esc(url)}" target="_blank" rel="noopener noreferrer"'
                 if url else 'aria-disabled="true" role="link"')
        return (f'                    <a {attrs} data-hint="{esc(label)}" '
                f'aria-label="{esc(label)}">{home_icon(icon)}</a>')

    links = [
        profile_link("X", "x", hero.get("x_url", "")),
        profile_link("RedNote", "rednote", hero.get("rednote_url", "")),
    ]
    for link in hero.get("links", []):
        icon = {"fab fa-github": "github", "fas fa-graduation-cap": "scholar"}.get(link.get("icon"), "external")
        links.append(profile_link(link.get("label", "Link"), icon, link.get("href", "")))
    link_html = "\n".join(links)
    return f"""    <section class="hero" id="about">
        <div class="profile">
            <div class="portrait">
                <img src="{esc(hero.get("avatar", ""))}" alt="Runde Yang" data-site-name-alt class="hero-avatar" fetchpriority="high" decoding="async" onerror="this.hidden=true;this.nextElementSibling.hidden=false">
                <span class="hero-avatar-placeholder" hidden>RY</span>
                <div class="hero-links portrait-dock">
                    <a id="emailLink" data-hint="Email" aria-label="Email">{home_icon("mail")}</a>
{link_html}
                </div>
            </div>
            <a id="emailText"></a>
            <div class="nav-lang" role="group" aria-label="Language">
                <button class="lang-btn active" data-lang="en" lang="en" onclick="setLang('en')">EN</button>
                <button class="lang-btn" data-lang="zh-CN" lang="zh-CN" onclick="setLang('zh-CN')">简</button>
                <button class="lang-btn" data-lang="zh-TW" lang="zh-TW" onclick="setLang('zh-TW')">繁</button>
            </div>
        </div>
        <div class="identity">
            <h1 class="hero-name" id="heroName"><button type="button" data-site-name data-site-name-hint-id="heroNameHint"><span data-site-name-text>{lang_value(hero["name_html"], "en")}</span></button></h1>
            <span id="heroNameHint" data-site-name-hint hidden></span>
            <span class="other-name" data-key="other_name">{lang_value(hero["name_html"], "zh-TW")}</span>
            <button class="copy-name" type="button" aria-label="Copy name" title="Copy name">{home_icon("copy")}</button>
        </div>
        <div class="hero-info">
            <p class="hero-title" data-key="hero_title">{lang_value(hero["title"], "en")}</p>
            <p class="hero-bio" data-key="hero_bio">{lang_value(hero["bio"], "en")}</p>
            <p data-key="hero_more">{content["home"]["labels"]["en"]["hero_more"]}</p>
            <div class="location">
                <span>{home_icon("pin")} <span data-key="hero_location">{lang_value(hero["location"], "en")}</span></span>
                <div id="weatherWidget" role="status" aria-live="polite" aria-busy="true">
                    <span id="weatherIcon" aria-hidden="true"></span>
                    <span id="weatherTemp"></span>
                    <span id="weatherDesc">Loading weather…</span>
                    <button id="weatherRetry" type="button" aria-label="Retry weather" title="Retry weather" hidden>↻</button>
                </div>
            </div>
        </div>
    </section>"""


def render_home_news(content: dict[str, Any]) -> str:
    rows = []
    templates = []
    home = content["home"]
    labels = home["labels"]["en"]
    for index, item in enumerate(home["news"]):
        key = key_for("news", item, index)
        journal = item.get("journal", {})
        theme = "halloween" if journal.get("theme") == "halloween" else "summer"
        body = lang_value(journal.get("body", {}), "en") or labels["journal_body"]
        caption = lang_value(journal.get("caption", {}), "en") or labels["journal_caption"]
        image_alt = lang_value(journal.get("image_alt", {}), "en") or labels["journal_image_alt"]
        image = journal.get("image") or f"assets/news-journal/{theme}.svg"
        demo = f'<span class="journal-demo" data-key="journal_demo">{esc(labels["journal_demo"])}</span>' if journal.get("demo", True) else ""
        rows.append(f"""            <li>
                <button class="news-item" type="button" data-news-entry="{esc(key)}" aria-haspopup="dialog" aria-controls="newsJournal">
                    <span class="news-date">{esc(item.get("date", ""))}</span>
                    <span class="news-text" data-key="{esc(key)}">{lang_value(item.get("text", {}), "en")}</span>
                    <span class="news-read"><span data-key="news_read">{esc(labels["news_read"])}</span><span aria-hidden="true">↗</span></span>
                </button>
            </li>""")
        if journal.get("photos"):
            photos = []
            for photo_index, photo in enumerate(journal["photos"]):
                loading = "eager" if photo_index < 3 else "lazy"
                photos.append(f"""                    <a class="journal-print" href="{esc(photo["src"])}" target="_blank" rel="noopener noreferrer">
                        <img src="{esc(photo["src"])}" alt="{esc(lang_value(photo.get("alt", {}), "en"))}" data-alt-key="{esc(key)}_journal_photo_{photo_index}_alt" width="{int(photo["width"])}" height="{int(photo["height"])}" loading="{loading}" decoding="async">
                    </a>""")
            photos_markup = "\n".join(photos)
            templates.append(f"""        <template id="journal-{esc(key)}">
            <article class="journal-entry journal-album" data-journal-theme="{theme}" data-journal-layout="photos">
                <h2 class="journal-title journal-sr-only" data-key="{esc(key)}">{lang_value(item.get("text", {}), "en")}</h2>
                <svg class="journal-sticker" viewBox="0 0 100 100" aria-hidden="true"><path class="journal-ghost" d="M27 77V45a24 24 0 0 1 48 0v32l-12-7-12 9-12-9Z"/><ellipse cx="43" cy="45" rx="3" ry="5"/><ellipse cx="60" cy="45" rx="3" ry="5"/><path class="journal-spark" d="m13 18 2 6 6 2-6 2-2 6-2-6-6-2 6-2Zm70 43 2 5 5 2-5 2-2 5-2-5-5-2 5-2Z"/></svg>
                <div class="journal-gallery">
{photos_markup}
                </div>
            </article>
        </template>""")
            continue
        templates.append(f"""        <template id="journal-{esc(key)}">
            <article class="journal-entry" data-journal-theme="{theme}">
                <header class="journal-heading">
                    <p class="journal-kicker" data-key="journal_kicker">{esc(labels["journal_kicker"])}</p>
                    <div class="journal-meta"><time>{esc(item.get("date", ""))}</time>{demo}</div>
                    <h2 class="journal-title" data-key="{esc(key)}">{lang_value(item.get("text", {}), "en")}</h2>
                    <svg class="journal-underline" viewBox="0 0 400 16" aria-hidden="true"><path d="M3 9 Q100 1 198 8 T395 5 M18 14 Q163 6 312 12"/></svg>
                </header>
                <div class="journal-spread">
                    <div class="journal-writing">
                        <h3 data-key="journal_note">{esc(labels["journal_note"])}</h3>
                        <p class="journal-body" data-key="{esc(key)}_journal_body">{esc(body)}</p>
                        <svg class="journal-doodle" viewBox="0 0 220 90" aria-hidden="true"><path d="m17 37 7-17 6 18 18 3-15 10 3 19-13-12-17 7 7-17-12-12 16 1 M60 62 Q90 81 106 59 T158 53 M148 42 l13 9-12 10 M183 25 C171 8 154 25 184 46 C218 25 199 8 183 25"/></svg>
                    </div>
                    <figure class="journal-photo">
                        <img src="{esc(image)}" alt="{esc(image_alt)}" data-alt-key="{esc(key)}_journal_image_alt" width="640" height="480" decoding="async">
                        <figcaption data-key="{esc(key)}_journal_caption">{esc(caption)}</figcaption>
                    </figure>
                </div>
                <footer class="journal-footer"><span data-key="journal_footer">{esc(labels["journal_footer"])}</span><span aria-hidden="true">✳</span></footer>
            </article>
        </template>""")
    return """    <!-- ===== News ===== -->
    <section id="news">
        <h2 class="section-title" data-key="title_news">News</h2>
        <ul class="news-list" id="newsList">
""" + "\n".join(rows) + """
        </ul>
""" + "\n".join(templates) + """
    </section>"""


def render_resource_link(url: str | None, class_name: str, icon: str, label: str) -> str:
    href = str(url or "").strip()
    if not href or href == "#":
        return ""
    return f'<a class="{class_name}" href="{esc(href)}" aria-label="{esc(label)}">{home_icon(icon)}<span>{label}</span></a>'


def render_figure(src: str, alt: str, class_name: str) -> str:
    if not src:
        return ""
    return f"""<button type="button" class="{class_name} figure" aria-haspopup="dialog" aria-label="Zoom · {esc(alt)}">
                    <img data-deferred-src="{esc(src)}" alt="{esc(alt)}" loading="lazy" decoding="async" fetchpriority="low">
                    <noscript><img src="{esc(src)}" alt="{esc(alt)}" loading="lazy" decoding="async"></noscript>
                    {home_icon("expand")}
                </button>"""


def render_paper_stars(url: str | None) -> str:
    match = re.fullmatch(r"https://github\.com/([\w.-]+/[\w.-]+)/?", (url or "").strip())
    if not match:
        return ""
    repo = match[1]
    badge = (f"https://img.shields.io/github/stars/{repo}"
             "?style=flat&color=ffffff&labelColor=f2f2f2&label=Stars&logo=github&logoColor=181717")
    return f"""<a class="paper-stars" href="https://github.com/{repo}" target="_blank" rel="noopener noreferrer" aria-label="{repo} GitHub stars">
                        <img src="{esc(badge)}" alt="GitHub Stars" height="20" loading="lazy" fetchpriority="low">
                        <span aria-hidden="true">{home_icon("github")}Stars <span>—</span></span>
                    </a>"""


def render_publications(content: dict[str, Any]) -> str:
    home = content["home"]
    labels = home["labels"]["en"]
    rows = []
    counts = {"all": len(home["publications"])}
    for item in home["publications"]:
        topics = list(dict.fromkeys(item.get("topics", "").split()))
        for topic in topics:
            counts[topic] = counts.get(topic, 0) + 1
        title = item["title"]
        title_html = f'<span class="pub-title-text">{esc(title)}</span>'
        paper_url = (item.get("paper_url") or "").strip()
        if paper_url and paper_url != "#":
            title_html = f'<a class="paper-title" href="{esc(paper_url)}">{title_html}</a>'
        authors = item.get("authors_html", "")
        avatar = home["hero"].get("avatar")
        if avatar:
            authors = authors.replace("<b>Runde Yang</b>", f'<b><img src="{esc(avatar)}" width="15" height="15" alt="">Runde Yang</b>')
        figure = render_figure(item.get("image", ""), title, "pub-figure")
        stars = render_paper_stars(item.get("code_url"))
        media = f'<div class="paper-media">{figure}\n                    {stars}</div>' if figure or stars else ""
        venue = item.get("venue", "")
        marker = '<span class="lead-marker">◆</span> ' if item.get("lead") else ""
        if venue.startswith("arXiv preprint"):
            badge = f'<span class="pub-venue preprint" title="{esc(venue)}">{marker}Preprint</span>'
        else:
            badge = f'<span class="pub-venue">{marker}{esc(venue)}</span>' if venue else ""
        actions = [
            render_resource_link(item.get("code_url"), "pub-btn", "github", "Code"),
            render_resource_link(paper_url, "pub-btn", "paper", "Paper")
        ]
        if item.get("citation"):
            actions.append(f'<button class="pub-btn" type="button" data-citation="{esc(item["id"])}">{home_icon("cite")}<span>Cite</span></button>')
        summary = ""
        if item.get("summary"):
            summary = f'<p class="pub-summary" data-key="summary_{esc(item["id"])}">{esc(lang_value(item["summary"], "en"))}</p>'
        rows.append(f"""            <article class="pub-item" data-topics="{esc(" ".join(topics))}">
                {media}
                <div class="pub-info" lang="en">
                    <h3>{title_html} {badge}</h3>
                    <button class="author-toggle" type="button" aria-expanded="false">
                        <span class="pub-authors">{authors}</span>
                    </button>
                    <div class="pub-actions">{"".join(actions)}</div>
                    {summary}
                </div>
            </article>""")
    filters = []
    for topic, count in counts.items():
        pressed = "true" if topic == "all" else "false"
        filters.append(f'            <button type="button" data-filter="{esc(topic)}" aria-pressed="{pressed}"><span data-key="{esc(topic)}">{esc(labels.get(topic, topic))}</span> <small>{count}</small></button>')
    scholar = next((link["href"] for link in home["hero"]["links"] if link.get("label") == "Scholar"), None)
    scholar_link = render_resource_link(scholar, "scholar-link", "scholar", "Google Scholar ↗")
    return f"""    <!-- ===== Publications ===== -->
    <section id="publications">
        <div class="section-heading">
            <h2 class="section-title" id="research-heading" data-key="title_pubs">{esc(labels["title_pubs"])}</h2>
            {scholar_link}
        </div>
        <ul class="paper-key" aria-label="Publication symbols">
            <li><svg viewBox="0 0 24 24" role="img" aria-label="†"><path pathLength="1" d="M12 3v18M5.5 9h13"/></svg><span data-key="equal">{esc(labels["equal"])}</span></li>
            <li><svg viewBox="0 0 24 24" role="img" aria-label="*"><path d="M12 3v18M4.2 7.5l15.6 9M4.2 16.5l15.6-9"/></svg><span data-key="corresponding">{esc(labels["corresponding"])}</span></li>
            <li><svg viewBox="0 0 24 24" role="img" aria-label="◆"><path d="M12 3 21 12 12 21 3 12Z" fill="currentColor" stroke="none"/></svg><span data-key="lead">{esc(labels["lead"])}</span></li>
        </ul>
        <div class="filters glass" id="tagFilter" role="group" aria-label="Filter publications">
""" + "\n".join(filters) + """
        </div>
        <div class="pub-list" aria-live="polite">
""" + "\n".join(rows) + """
        </div>
    </section>"""


def render_experience(content: dict[str, Any]) -> str:
    lab = content["home"]["experience"]
    labels = content["home"]["labels"]["en"]
    return f"""    <section id="experience">
        <h2 class="section-title" data-key="title_experience">{esc(labels["title_experience"])}</h2>
        <ol class="experience-list">
            <li class="experience-item">
                <img class="experience-logo" src="{esc(lab["logo"])}" alt="" width="56" height="56" loading="lazy">
                <div class="experience-details">
                    <div class="experience-header">
                        <h3><a href="{esc(lab["url"])}" data-site-preview target="_blank" rel="noopener noreferrer">{esc(lab["lab"])} {home_icon("external")}</a></h3>
                        <span class="experience-date"><time datetime="{esc(lab["start"])}">{esc(lab["start"].replace("-", "."))}</time> – <span data-key="experience_present">{esc(labels["experience_present"])}</span></span>
                    </div>
                    <p class="experience-role"><strong data-key="experience_role">{esc(labels["experience_role"])}</strong> · <span data-key="experience_org">{esc(labels["experience_org"])}</span></p>
                </div>
            </li>
        </ol>
    </section>"""


def render_projects(content: dict[str, Any]) -> str:
    cards = []
    for index, item in enumerate(content["home"]["projects"]):
        key = key_for("project", item, index)
        name = esc(item.get("name", ""))
        url = item.get("site_url") or item.get("code_url")
        if not url or url == "#":
            url = item.get("paper_url")
        if url and url != "#":
            name = f'<a href="{esc(url)}">{name}</a>'
        links = [
            render_resource_link(item.get("paper_url"), "project-link", "paper", "Paper"),
            render_resource_link(item.get("code_url"), "project-link", "github", "Code"),
            render_resource_link(item.get("site_url"), "project-link", "external", "Website"),
        ]
        cards.append(f"""            <article class="project-card" id="{esc(key)}">
                {render_figure(item.get("image", ""), item.get("alt", item["name"]), "project-img-wrap")}
                <div class="project-body">
                    <h3 class="project-name">{name}</h3>
                    <p class="project-desc" data-key="proj_{esc(key)}">{lang_value(item.get("desc", {}), "en")}</p>
                </div>
                <div class="project-links">{"".join(links)}</div>
            </article>""")
    return """    <!-- ===== Projects ===== -->
    <section id="projects">
        <h2 class="section-title" id="projects-heading" data-key="title_projects">Projects</h2>
        <div class="project-grid">
""" + "\n".join(cards) + """
        </div>
    </section>"""


def render_home_highlights(content: dict[str, Any]) -> str:
    labels = content["home"]["labels"]["en"]
    rows = []
    for key, icon in (("grant", "research"), ("patent", "patent"), ("software", "code")):
        rows.append(f"""            <div>
                <dt>{home_icon(icon)}<span data-key="{key}">{esc(labels[key])}</span></dt>
                <dd data-key="{key}_desc">{esc(labels[key + "_desc"])}</dd>
            </div>""")
    records = "\n".join(rows)
    return f"""    <section id="inventions">
        <h2 class="section-title" data-key="title_research">{esc(labels["title_research"])}</h2>
        <dl class="research-list">
{records}
        </dl>
    </section>

    <section id="honors">
        <h2 class="section-title" data-key="title_awards">{esc(labels["title_awards"])}</h2>
        <ul class="awards-list">
            <li><time datetime="2025-11">2025/11</time><span aria-hidden="true">🥇</span><span data-key="challenge">{labels["challenge"]}</span></li>
            <li><time datetime="2025-06">2025/06</time><span aria-hidden="true">🥉</span><span data-key="english_award">{labels["english_award"]}</span></li>
            <li><time datetime="2025-01">2025/01</time><span aria-hidden="true">🏅</span><span data-key="zhiyuan_award">{labels["zhiyuan_award"]}</span></li>
        </ul>
    </section>"""


def render_gallery_items(items: list[dict[str, Any]], grid: bool) -> str:
    rows = []
    for index, item in enumerate(items):
        key = f"cap_{key_for('gallery', item, index)}"
        rows.append(f"""                <div class="gallery-item" role="button" tabindex="0"
                    aria-label="{esc(lang_value(item.get("caption", {}), "en"))}"
                    onclick="openLightbox(this)"
                    onkeydown="if(event.key==='Enter'||event.key===' '){{event.preventDefault();openLightbox(this)}}">
                    <img src="{esc(item.get("image", ""))}" alt="{esc(item.get("alt", ""))}" loading="lazy" decoding="async">
                    <div class="gallery-caption" data-key="{esc(key)}">{lang_value(item.get("caption", {}), "en")}</div>
                </div>""")
    return "\n".join(rows)


def render_home_gallery(content: dict[str, Any]) -> str:
    home = content["home"]
    life_card = home["life_card"]
    bg_imgs = "\n".join(
        f'                <img data-deferred-src="{esc(src)}" alt="" loading="lazy" decoding="async" fetchpriority="low">'
        f'<noscript><img src="{esc(src)}" alt="" loading="lazy" decoding="async"></noscript>'
        for src in life_card.get("images", [])
    )
    return """    <!-- ===== Gallery ===== -->
    <section id="gallery" class="fade-in">
        <div class="section-title" data-key="title_gallery">Gallery</div>
        <div class="gallery-scroll" id="galleryScroll">
            <div class="gallery-track" id="galleryTrack">
""" + render_gallery_items(home["gallery"], grid=False) + f"""
            </div>
        </div>

        <!-- Life link card -->
        <a class="life-card" id="lifePortalLink" href="life.html">
            <div class="life-card-bg">
{bg_imgs}
            </div>
            <div class="life-card-overlay"></div>
            <div class="life-card-content">
                <div class="life-card-icon"><i class="fas fa-compass"></i></div>
                <div class="life-card-title" data-key="life_card_title">{lang_value(life_card.get("title", {}), "en")}</div>
                <div class="life-card-rule"></div>
                <div class="life-card-desc" data-key="life_card_desc">{lang_value(life_card.get("desc", {}), "en")}</div>
            </div>
            <div class="life-card-arrow"><i class="fas fa-long-arrow-alt-right"></i> <span class="en-only" style="font-size:0.8rem;letter-spacing:0.05em;">EXPLORE</span></div>
        </a>
    </section>"""


def render_shelf_items(items: list[dict[str, Any]]) -> str:
    rows = []
    for index, item in enumerate(items):
        key = key_for("shelf", item, index)
        if not item.get("image"):
            rows.append(f"""            <div class="shelf-item" data-shelf-item="{esc(key)}">
                <div class="shelf-icon" aria-hidden="true">✦</div>
                <div class="shelf-info">
                    <div class="shelf-title en-only">{esc(item.get("title", ""))}</div>
                    <div class="shelf-comment" data-key="{esc(key)}">{esc(lang_value(item.get("comment", {}), "en"))}</div>
                </div>
            </div>""")
            continue

        def render_links(group: str) -> str:
            links = []
            for link_index, link in enumerate(item.get(group, [])):
                prefix = f"shelf_{group}_{key}_{link_index}"
                links.append(
                    f'<li><a class="shelf-link" href="{esc(link["href"])}" target="_blank" rel="noopener noreferrer">'
                    f'<span data-key="{esc(prefix)}_label">{esc(lang_value(link["label"], "en"))}</span> <span aria-hidden="true">↗</span></a>'
                    f'<p class="shelf-link-note" data-key="{esc(prefix)}_note">{esc(lang_value(link.get("note", {}), "en"))}</p></li>'
                )
            return "".join(links)

        caption_key = f"shelf_image_caption_{key}"
        caption = lang_value(item.get("image_caption", {}), "en")
        rows.append(f"""            <div class="shelf-item shelf-screen" data-shelf-item="{esc(key)}">
                <figure class="shelf-figure">
                    <button class="gallery-item shelf-still" type="button" aria-label="{esc(caption)}" onclick="openLightbox(this)">
                        <img src="{esc(item['image'])}" width="{int(item['image_width'])}" height="{int(item['image_height'])}" alt="{esc(caption)}" data-alt-key="{esc(caption_key)}" loading="lazy" decoding="async">
                        <span class="gallery-caption" data-key="{esc(caption_key)}">{esc(caption)}</span>
                    </button>
                    <figcaption class="shelf-image-credit"><span data-key="shelf_image_source">Image source</span> · <a href="{esc(item['image_source'])}" target="_blank" rel="noopener noreferrer">{esc(item['image_credit'])}</a></figcaption>
                </figure>
                <div class="shelf-info">
                    <div class="shelf-comment" data-key="{esc(key)}">{esc(lang_value(item.get("comment", {}), "en"))}</div>
                    <section class="shelf-subsection">
                        <h4 data-key="shelf_review">A closer look</h4>
                        <p data-key="shelf_review_{esc(key)}">{esc(lang_value(item.get("review", {}), "en"))}</p>
                    </section>
                    <div class="shelf-links-grid">
                        <section><h4 data-key="shelf_reviews">Reviews &amp; essays</h4><ul>{render_links("reviews")}</ul></section>
                        <section><h4 data-key="shelf_watch">Watch online</h4><ul>{render_links("watch")}</ul></section>
                    </div>
                </div>
            </div>""")
    return "\n".join(rows)


def render_thought_items(items: list[dict[str, Any]]) -> str:
    rows = []
    for index, item in enumerate(items):
        key = key_for("thought", item, index)
        text_values = item.get("text", {})
        should_collapse = any(len(lang_value(text_values, lang)) > THOUGHT_COLLAPSE_CHARS for lang in LANGS)
        text_class = "thought-text thought-text-collapsed" if should_collapse else "thought-text"
        reader_button = '\n                <button class="thought-toggle" type="button" data-thought-reader aria-haspopup="dialog" aria-controls="thoughtReader">Read essay</button>'
        rows.append(f"""            <div class="thought-item">
                <div class="thought-date" data-key="{esc('date_' + key)}">{lang_value(item.get("date", {}), "en")}</div>
                <div class="{text_class}" data-key="{esc(key)}">{lang_value(text_values, "en")}</div>{reader_button}
            </div>""")
    return "\n".join(rows)


def render_galaxy_detail(stream: str, items: list[dict[str, Any]]) -> str:
    if stream == "gallery":
        return """                <div class="gallery-grid" data-gallery-group>
""" + render_gallery_items(items, grid=True) + """
                </div>"""
    if stream == "shelf":
        return """                <div class="shelf-list">
""" + render_shelf_items(items) + """
                </div>"""
    return """                <div class="thoughts-list">
""" + render_thought_items(items) + """
                </div>"""


def render_portal_section(content: dict[str, Any], stream: str) -> str:
    moments = resolved_moments(content, stream)
    blocks = []

    for index, moment in enumerate(moments):
        moment_id = str(moment.get("id") or f"{stream}-{index + 1}")
        date_key = f"moment_date_{moment_id}"
        location_key = f"moment_location_{moment_id}"
        summary_key = f"moment_summary_{moment_id}"
        date_text = format_moment_date(moment, "en")
        location_text = lang_value(moment.get("location", {}), "en")
        summary_text = lang_value(moment.get("summary", {}), "en")

        hip = star_binding(content, stream, moment_id)
        blocks.append(f"""                <article class="portal-moment" data-moment="{esc(moment_id)}" data-portal-entry="{esc(moment_id)}" data-star-hip="{esc(hip)}">
                    <header class="portal-moment-header">
                        <div class="portal-moment-meta">
                            <span data-key="{esc(date_key)}">{esc(date_text)}</span>
                            <span class="portal-moment-location" data-key="{esc(location_key)}">{esc(location_text)}</span>
                        </div>
                        <h3 data-key="{esc(summary_key)}">{esc(summary_text)}</h3>
                    </header>
{render_galaxy_detail(stream, moment["_items"])}
                </article>""")

    gallery_group = " data-gallery-group" if stream == "shelf" else ""
    return f"""        <section id="{stream}" class="portal-content" data-portal-content="{stream}"{gallery_group} hidden>
            <div class="portal-moments">
{chr(10).join(blocks)}
            </div>
        </section>"""


def render_life_gallery(content: dict[str, Any]) -> str:
    return render_portal_section(content, "gallery")


def render_footprints(content: dict[str, Any]) -> str:
    # 这里只生成足迹浮雕图的挂载容器；新增城市/线路须按 tools/relief-atlas/ADDING-FOOTPRINTS.md 重新打包 atlas。
    hip = star_binding(content, "footprints", "footprints-map")
    return f"""            <section id="footprints" class="portal-content" data-portal-content="footprints" hidden>
                <div class="maps-list" data-portal-entry="footprints-map" data-star-hip="{esc(hip)}">
                    <article class="map-card">
                        <div class="map-card-title" data-key="chart_china">China</div>
                        <div id="chinaMap" class="map-box" role="img" aria-label="Cities and routes visited in Mainland China"></div>
                    </article>
                    <article class="map-card">
                        <div class="map-card-title" data-key="chart_east_asia">East Asia</div>
                        <div id="eastAsiaMap" class="map-box" role="img" aria-label="East Asia footprints"></div>
                    </article>
                    <article class="map-card">
                        <div class="map-card-title" data-key="chart_europe_usa">Europe + United States</div>
                        <div id="euroUsaMap" class="map-box" role="img" aria-label="Europe and United States footprints"></div>
                    </article>
                    <article class="map-card">
                        <div class="map-card-title" data-key="chart_world_atlas">World</div>
                        <div id="worldMap" class="map-box" role="img" aria-label="Worldwide footprints"></div>
                    </article>
                </div>
            </section>"""


def render_shelf(content: dict[str, Any]) -> str:
    return render_portal_section(content, "shelf")


def render_thoughts(content: dict[str, Any]) -> str:
    return render_portal_section(content, "thoughts")


def validate_reading(content: dict[str, Any]) -> list[str]:
    errors = []
    for collection in content.get("life", {}).get("reading", {}).get("collections", []):
        collection_id = str(collection.get("id", ""))
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", collection_id):
            errors.append("拾文来源 ID 只能使用小写字母、数字、连字符和下划线")
        if not lang_value(collection.get("title", ""), "en").strip():
            errors.append(f"拾文来源 {collection_id} 缺少名称")
        seen = set()
        for entry in [collection, *collection.get("articles", [])]:
            try:
                source = urlsplit(str(entry.get("source_url", "")))
                valid = source.scheme == "https" and source.hostname and not source.username and not source.password
            except ValueError:
                valid = False
            if not valid:
                errors.append(f"拾文 {entry.get('id', '')} 必须保留 HTTPS 原文来源链接")
        for article in collection.get("articles", []):
            article_id = str(article.get("id", ""))
            if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", article_id) or article_id in seen:
                errors.append(f"拾文 {collection_id} 的文章 ID 无效或重复：{article_id}")
            seen.add(article_id)
            if not article.get("title") or not article.get("body"):
                errors.append(f"拾文 {article_id} 缺少原文标题或完整正文")
            translations = article.get("translations")
            if "translations" in article:
                if not isinstance(translations, dict):
                    errors.append(f"拾文 {article_id} 的译文格式无效")
                    continue
                if translations.get("source_sha256") != reading_source_digest(article):
                    errors.append(f"拾文 {article_id} 原文已改变，请同步译文")
                translated_blocks = translations.get("body", [])
                if not isinstance(translated_blocks, list) or len(translated_blocks) != len(article.get("body", [])):
                    errors.append(f"拾文 {article_id} 译文与原文段落不对应")
                    translated_blocks = []
                fields = [("title", translations.get("title"))]
                for index, (block, translated) in enumerate(zip(article.get("body", []), translated_blocks)):
                    expected_fields = {key for key in ("text", "alt", "caption") if key in block}
                    if not isinstance(translated, dict) or set(translated) != expected_fields:
                        errors.append(f"拾文 {article_id} 第 {index + 1} 段译文仅能包含对应的文字字段")
                        continue
                    fields.extend((f"{index + 1}.{key}", value) for key, value in translated.items())
                for field, value in fields:
                    if not isinstance(value, dict) or any(not isinstance(value.get(lang), str) or not value[lang].strip() for lang in LANGS):
                        errors.append(f"拾文 {article_id} 的 {field} 缺少完整繁简英译文")
            if article.get("published"):
                try:
                    calendar_date.fromisoformat(article["published"])
                except ValueError:
                    errors.append(f"拾文 {article_id} 的发布日期必须是 YYYY-MM-DD")
            for block in article.get("body", []):
                if block.get("type") not in {"text", "heading", "quote", "image", "link"}:
                    errors.append(f"拾文 {article_id} 含有尚不支持的正文类型：{block.get('type')}")
                if block.get("type") == "link":
                    try:
                        target = urlsplit(str(block.get("url", "")))
                        valid = target.scheme == "https" and target.hostname and not target.username and not target.password
                    except ValueError:
                        valid = False
                    if not valid or not block.get("text"):
                        errors.append(f"拾文 {article_id} 的正文链接必须包含文字及 HTTPS 地址")
                if block.get("type") == "image":
                    image = str(block.get("src", ""))
                    image_path = (ROOT / image).resolve()
                    if (not image.startswith("images/reading/")
                            or not image_path.is_relative_to((ROOT / "images/reading").resolve())
                            or image_path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".avif"}
                            or not image_path.is_file()):
                        errors.append(f"拾文 {article_id} 的图片须已保存到 images/reading/：{image}")
                    if any(not isinstance(block.get(key), int) or block[key] <= 0 for key in ("width", "height")):
                        errors.append(f"拾文 {article_id} 的图片缺少有效宽高：{image}")
    return errors


def reading_source_digest(article: dict[str, Any]) -> str:
    source = {"title": article["title"], "body": article["body"]}
    return hashlib.sha256(json.dumps(source, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def localized_reading_article(article: dict[str, Any]) -> dict[str, Any]:
    translations = article.get("translations")
    if not translations:
        return article
    return {
        **article,
        "title": translations["title"],
        "body": [{**block, **translated} for block, translated in zip(article["body"], translations["body"])],
    }


def reading_text_values(content: dict[str, Any]) -> dict[str, Any]:
    reading = content["life"].get("reading", {})
    values = {f"reading_{key}": value for key, value in reading.get("copy", {}).items()}
    for collection in reading.get("collections", []):
        values[f"reading_{collection['id']}_title"] = collection["title"]
        values[f"reading_{collection['id']}_source"] = collection.get("source_label", collection["title"])
        for original in collection.get("articles", []):
            article = localized_reading_article(original)
            prefix = f"reading_{collection['id']}_{article['id']}"
            values[f"{prefix}_title"] = article["title"]
            excerpt = next((block.get("text", "") for block in article["body"] if block["type"] in {"text", "quote"}), "")
            values[f"{prefix}_excerpt"] = {}
            for lang in LANGS:
                localized = lang_value(excerpt, lang)
                values[f"{prefix}_excerpt"][lang] = localized[:140].rstrip() + ("…" if len(localized) > 140 else "")
            for index, block in enumerate(article["body"]):
                for field in ("text", "alt", "caption"):
                    if field in block:
                        values[f"{prefix}_{index}_{field}"] = block[field]
    return values


def render_reading_body(blocks: list[dict[str, Any]], prefix: str = "") -> str:
    parts = []
    for index, block in enumerate(blocks):
        def text(field: str) -> str:
            value = esc(lang_value(block.get(field, ""), "en"))
            return f'<span data-key="{esc(prefix)}_{index}_{field}">{value}</span>' if prefix else value

        kind = block["type"]
        if kind == "link":
            parts.append(f'<p class="reading-media-link"><a href="{esc(block["url"])}" target="_blank" rel="noopener noreferrer">{text("text")} ↗</a></p>')
        elif kind == "image":
            caption = text("caption") if block.get("caption") else ""
            image = esc(block["src"])
            alt_field = "alt" if block.get("alt") else "caption"
            alt_key = f' data-alt-key="{esc(prefix)}_{index}_{alt_field}"' if prefix and block.get(alt_field) else ""
            alt = esc(lang_value(block.get(alt_field, ""), "en"))
            caption_markup = f'\n                <figcaption>{caption}</figcaption>' if caption else ""
            parts.append(f'''<figure class="reading-image">
                <a href="{image}" target="_blank" rel="noopener noreferrer"><img src="{image}" alt="{alt}"{alt_key} width="{int(block['width'])}" height="{int(block['height'])}" loading="lazy" decoding="async"></a>{caption_markup}
            </figure>''')
        else:
            tag = {"text": "p", "heading": "h4", "quote": "blockquote"}[kind]
            parts.append(f"<{tag}>{text('text')}</{tag}>")
    return "\n".join(parts)


def render_reading(content: dict[str, Any]) -> str:
    reading = content["life"].get("reading", {})
    values = reading_text_values(content)

    def text(key: str) -> str:
        return f'<span data-key="{esc(key)}">{esc(lang_value(values.get(key, {}), "en"))}</span>'

    collections = []
    for collection in reading.get("collections", []):
        collection_id = f"reading-{collection['id']}"
        title = text(f"reading_{collection['id']}_title")
        badge = f'<span class="reading-badge">{text("reading_following")}</span>' if collection.get("following") else ""
        source_label = text(f"reading_{collection['id']}_source")
        source = f'<a href="{esc(collection["source_url"])}" target="_blank" rel="noopener noreferrer">{source_label}</a>'
        articles = []
        for original in collection.get("articles", []):
            article = localized_reading_article(original)
            prefix = f"reading_{collection['id']}_{article['id']}"
            language = 'lang="en" data-reading-language' if article.get("translations") else f'lang="{esc(article.get("language", "zh-CN"))}"'
            published = article.get("published", "")
            date_markup = f'<time datetime="{esc(published)}">{esc(published)}</time>' if published else ""
            articles.append(f'''<article class="reading-article" id="{esc(collection_id)}-{esc(article['id'])}">
                <h4><button class="reading-article-trigger" type="button" data-reading-reader aria-haspopup="dialog" aria-controls="thoughtReader"><span class="reading-article-title">{text(f'{prefix}_title')}</span><span class="reading-open">{text('reading_read')} <span aria-hidden="true">↗</span></span></button></h4>
                <p class="reading-article-date">{date_markup}</p>
                <p class="reading-excerpt" {language}>{text(f'{prefix}_excerpt')}</p>
                <div class="reading-article-content" hidden>
                    <div class="reading-article-meta">{esc(article.get('author', ''))}<span>{text('reading_source')} · {source}</span></div>
                    <div class="reading-body" {language}>{render_reading_body(article['body'], prefix)}</div>
                    <footer class="reading-credit"><p>{text('reading_source')} · {source}</p><a href="{esc(article['source_url'])}" target="_blank" rel="noopener noreferrer">{text('reading_original')} ↗</a><p>{text('reading_credit')}</p></footer>
                </div>
            </article>''')
        pending = f'''<div class="reading-pending"><h4>{text('reading_pending')}</h4><p>{text('reading_pending_body')}</p></div>''' if not articles else ""
        dates = sorted(article["published"] for article in collection.get("articles", []) if article.get("published"))
        date_range = f' · {esc(dates[0])} — {esc(dates[-1])}' if dates else ""
        overview = f'<p class="reading-overview">{len(articles)} {text("reading_collected")}{date_range}</p>' if articles else ""
        edition = f'<p class="reading-edition">{text("reading_text_edition")}</p>' if collection.get("edition") == "text" else ""
        collections.append(f'''<article class="reading-collection" data-portal-entry="{esc(collection_id)}" aria-labelledby="{esc(collection_id)}-title">
                <header class="reading-collection-header">{badge}<h3 id="{esc(collection_id)}-title">{title}</h3></header>
                <p class="reading-source">{text('reading_source')} · {source}</p>
                {overview}{edition}
                {pending}{''.join(articles)}
                <a class="reading-original" href="{esc(collection['source_url'])}" target="_blank" rel="noopener noreferrer">{text('reading_original')} <span aria-hidden="true">↗</span></a>
            </article>''')
    return f'''        <section id="reading" class="portal-content reading-page" data-portal-content="reading" hidden>
            <div class="reading-intro"><svg class="reading-crown" viewBox="0 0 180 80" aria-hidden="true"><path d="M12 14 30 43 58 62 90 69 122 62 150 43 168 14"/><g><circle cx="12" cy="14" r="3"/><circle cx="30" cy="43" r="3"/><circle cx="58" cy="62" r="4"/><circle cx="90" cy="69" r="3"/><circle cx="122" cy="62" r="3"/><circle cx="150" cy="43" r="3"/><circle cx="168" cy="14" r="3"/></g></svg><p>{text('reading_intro')}</p></div>
            <div class="reading-collections">{''.join(collections)}</div>
        </section>'''


def friend_group_text_values(content: dict[str, Any]) -> dict[str, Any]:
    values = {}
    for group in content["life"].get("friend_groups", []):
        values[f"friend_group_{group['id']}_alt"] = group["alt"]
        for person in group["people"]:
            values[f"friend_person_{person['id']}"] = person["label"]
            for photo in person.get("memories", []):
                if photo.get("image"):
                    values[f"friend_memory_{photo['id']}"] = photo["caption"]
    return values


def render_friend_memories(memories: list[dict[str, Any]], copy: dict[str, Any]) -> list[str]:
    cards = []
    for photo in memories:
        if photo.get("image"):
            caption_key = f"friend_memory_{photo['id']}"
            caption = esc(lang_value(photo.get("caption", {}), "en"))
            cards.append(
                f'<button class="friend-memory gallery-item" type="button" aria-label="{caption}" onclick="openLightbox(this)">'
                f'<img src="{esc(photo["image"])}" width="{esc(photo["width"])}" height="{esc(photo["height"])}" '
                f'alt="{caption}" data-alt-key="{esc(caption_key)}" loading="lazy" decoding="async"></button>'
            )
        else:
            cards.append(
                '<figure class="friend-memory is-placeholder"><div class="friend-memory-placeholder">'
                '<span class="friend-memory-mark" aria-hidden="true">✧</span>'
                f'<span data-key="friends_placeholder">{esc(lang_value(copy.get("placeholder", {}), "en"))}</span></div></figure>'
            )
    return cards


def render_friend_groups(content: dict[str, Any]) -> str:
    features = []
    copy = content["life"].get("friend_portrait", {}).get("copy", {})
    for group in content["life"].get("friend_groups", []):
        group_id = esc(group["id"])
        hint_id = f"friendInteractionHint-{group_id}"
        outlines = []
        names = []
        templates = []
        for person in group["people"]:
            person_id = esc(person["id"])
            label_key = f"friend_person_{person_id}"
            label = esc(lang_value(person["label"], "en"))
            color = esc(person["color"])
            homepage = f' data-friend-homepage="{esc(person["href"])}"' if person.get("href") else ""
            outlines.append(
                f'<g class="friend-person" style="--friend-color:{color}" '
                f'data-friend-trigger="{person_id}" tabindex="-1">'
                f'<title data-key="{label_key}">{label}</title>'
                f'<path d="{esc(person["outline"])}" vector-effect="non-scaling-stroke"/></g>'
            )
            names.append(
                f'<button type="button"{homepage} class="friend-name" style="--friend-color:{color}" '
                f'data-friend-trigger="{person_id}" data-friend-name="{label}" data-friend-name-key="{label_key}" '
                f'aria-describedby="{hint_id}" aria-expanded="false" aria-controls="friendMemoryLayer">'
                f'<span class="friend-name-dot" aria-hidden="true"></span><span data-key="{label_key}">{label}</span>'
                f'</button>'
            )
            left, top, right, bottom = person["crop"]
            cards = [
                f'<button class="friend-memory gallery-item is-cutout" type="button" aria-label="{label}" onclick="openLightbox(this)">'
                f'<img src="{esc(person["cutout"])}" width="{right - left}" height="{bottom - top}" '
                f'alt="{label}" data-alt-key="{label_key}" loading="lazy" decoding="async"></button>'
            ]
            memories = person.get("memories", [])
            cards.extend(render_friend_memories(memories + [{}] * (2 - len(memories)), copy))
            templates.append(f'<template id="friend-photos-{person_id}">' + "".join(cards) + '</template>')
        features.append(f'''                <div class="friends-feature friends-feature--group" data-friend-portrait="{group_id}">
                    <div class="friends-portrait">
                        <img src="{esc(group['image'])}" width="{group['width']}" height="{group['height']}" alt="{esc(lang_value(group['alt'], 'en'))}" data-alt-key="friend_group_{group_id}_alt" loading="lazy" decoding="async">
                        <svg class="friends-outlines" viewBox="0 0 {group['width']} {group['height']}" aria-hidden="true">{''.join(outlines)}</svg>
                    </div>
                    <div class="friend-names">{''.join(names)}</div>
                    <p class="friends-hint" id="{hint_id}" data-friend-hint aria-live="polite"></p>
                </div>
                {''.join(templates)}''')
    return "\n".join(features)


def render_friends(content: dict[str, Any]) -> str:
    portrait = content["life"].get("friend_portrait", {})
    people = [item for item in content["life"]["friends"] if portrait and item.get("portrait_side")]
    copy = portrait.get("copy", {})
    outline_links = []
    name_links = []
    templates = []
    for friend in people:
        friend_id = esc(friend["id"])
        name = esc(friend["label"])
        side = esc(friend["portrait_side"])
        href = esc(friend["href"])
        outline_links.append(
            f'<g class="friend-person friend-person--{side}" data-friend-trigger="{friend_id}" tabindex="-1">'
            f'<path d="{esc(friend["portrait_outline"])}" vector-effect="non-scaling-stroke"/></g>'
        )
        name_links.append(
            f'<button type="button" data-friend-homepage="{href}" class="friend-name friend-name--{side}" data-friend-trigger="{friend_id}" '
            f'data-friend-name="{name}" data-portal-entry="{friend_id}" '
            f'data-star-hip="{esc(star_binding(content, "friends", friend["id"]))}" '
            f'aria-describedby="friendInteractionHint" aria-expanded="false" aria-controls="friendMemoryLayer">'
            f'<span class="friend-name-dot" aria-hidden="true"></span><span>{name}</span></button>'
        )
        cards = render_friend_memories(friend.get("memories", []), copy)
        templates.append(f'<template id="friend-photos-{friend_id}">' + "".join(cards) + '</template>')
    portrait_html = ""
    if people:
        portrait_html = f"""                <div class="friends-feature">
                    <div class="friends-portrait">
                        <img src="{esc(portrait['image'])}" width="{esc(portrait['width'])}" height="{esc(portrait['height'])}" alt="{esc(lang_value(copy.get('alt', {}), 'en'))}" data-alt-key="friends_alt" loading="lazy" decoding="async">
                        <svg class="friends-outlines" viewBox="0 0 1000 970" aria-hidden="true">{''.join(outline_links)}</svg>
                    </div>
                    <div class="friend-names">{''.join(name_links)}</div>
                    <p class="friends-hint" id="friendInteractionHint" aria-live="polite">{esc(lang_value(copy.get('hint', {}), 'en'))}</p>
                </div>
                {''.join(templates)}
                {render_friend_groups(content)}
                <aside class="friend-memory-layer" id="friendMemoryLayer" aria-labelledby="friendMemoryTitle" hidden>
                    <div class="friend-memory-heading"><h3><a id="friendMemoryHomepage" target="_blank" rel="noopener noreferrer"><span id="friendMemoryTitle"></span> <span aria-hidden="true">↗</span></a></h3><button class="friend-memory-close" type="button" aria-label="{esc(lang_value(copy.get('close', {}), 'en'))}">×</button></div>
                    <div class="friend-memory-field" data-gallery-group></div>
                    <p class="friend-memory-note" data-key="friends_photo_note">{esc(lang_value(copy.get('photo_note', {}), 'en'))}</p>
                </aside>
"""
    rows = "\n".join(
        f'                    <a href="{esc(item.get("href", "#"))}" class="friend-link" '
        f'data-portal-entry="{esc(item.get("id", ""))}" '
        f'data-star-hip="{esc(star_binding(content, "friends", str(item.get("id") or "")))}">'
        f'{esc(item.get("label", ""))}</a>'
        for item in content["life"]["friends"] if item not in people
    )
    return """        <section id="friends" class="portal-content" data-portal-content="friends" hidden>
""" + portrait_html + """
                <div class="friends-list">
""" + rows + """
                </div>
            </section>"""


def render_life_wine(content: dict[str, Any]) -> str:
    entries = content["life"].get("wine", {}).get("entries", [])
    if not entries:
        empty = content["life"]["labels"]["en"]["wine_empty"]
        return f"""            <section id="wine" class="portal-content" data-portal-content="wine" hidden>
                <p class="wine-empty" data-key="wine_empty">{esc(empty)}</p>
            </section>"""

    values = wine_text_values(content)

    def text(key: str) -> str:
        return f'<span data-key="{esc(key)}">{esc(lang_value(values[key], "en"))}</span>'

    cards = []
    for index, item in enumerate(entries):
        entry_id = f"wine-{item['id']}"
        prefix = f"wine_{item['id']}"
        ingredients = "\n".join(
            f'                            <div><dt>{text(f"{prefix}_ingredient_{number}")}</dt><dd>{esc(ingredient["amount"])}</dd></div>'
            for number, ingredient in enumerate(item["ingredients"])
        )
        method = "\n".join(f'                            <li>{text(f"{prefix}_method_{number}")}</li>' for number in range(len(item["method"])))
        tasting = "\n".join(f'                            <li>{text(f"{prefix}_tasting_{number}")}</li>' for number in range(len(item["tasting"])))
        source = item["source"]
        cards.append(f"""                <article class="portal-moment wine-entry" id="{esc(entry_id)}" data-portal-entry="{esc(entry_id)}" aria-labelledby="{esc(entry_id)}-title">
                    <header class="portal-moment-header">
                        <div class="portal-moment-meta"><span>{index + 1:02d}</span>{text(f"{prefix}_style")}</div>
                        <h3 id="{esc(entry_id)}-title">{text(f"{prefix}_title")}</h3>
                        <p class="wine-serve">{text(f"{prefix}_serve")}</p>
                    </header>
                    <p class="wine-intro">{text(f"{prefix}_intro")}</p>
                    <section class="wine-recipe">
                        <h4>{text("wine_recipe")}</h4>
                        <dl class="wine-ingredients">
{ingredients}
                        </dl>
                        <p class="wine-recipe-note">{text(f"{prefix}_recipe_note")}</p>
                    </section>
                    <section class="wine-section">
                        <h4>{text("wine_method")}</h4>
                        <ol>
{method}
                        </ol>
                    </section>
                    <section class="wine-section">
                        <h4>{text("wine_flavour")}</h4>
                        <p>{text(f"{prefix}_flavour")}</p>
                    </section>
                    <section class="wine-section">
                        <h4>{text("wine_tasting")}</h4>
                        <ol>
{tasting}
                        </ol>
                    </section>
                    <aside class="wine-adjustment">
                        <h4>{text("wine_adjustment")}</h4>
                        <p>{text(f"{prefix}_adjustment")}</p>
                    </aside>
                    <footer class="wine-source">{text("wine_source")} · <a href="{esc(source['href'])}" target="_blank" rel="noopener noreferrer">{esc(source['label'])}</a></footer>
                </article>""")
    return f"""            <section id="wine" class="portal-content" data-portal-content="wine" hidden>
                <div class="portal-moments wine-diary">
{chr(10).join(cards)}
                </div>
            </section>"""


def render_life_games(content: dict[str, Any], root: Path = ROOT) -> str:
    """A complete, progressively enhanced cabinet from a public Steam snapshot."""
    config = content["life"]["games"]
    snapshot_path = root / "assets/life/games/steam-profile.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8")) if snapshot_path.exists() else {}
    steam_id = str(config["steam_id"])
    if not re.fullmatch(r"\d{17}", steam_id):
        raise ValueError("Games requires a 17-digit SteamID")
    if snapshot and (snapshot.get("schemaVersion") != 1 or snapshot.get("steamId") != steam_id):
        raise ValueError("Steam snapshot does not match the configured profile")
    profile_url = f"https://steamcommunity.com/profiles/{steam_id}/"
    values = games_text_values(content)

    def text(key: str) -> str:
        return f'<span data-key="games_{esc(key)}">{esc(lang_value(values.get("games_" + key, {}), "en"))}</span>'

    def asset_url(value: Any) -> str:
        try:
            url = urlsplit(str(value or ""))
            host = url.hostname or ""
            valid = url.scheme == "https" and not url.username and not url.password and url.port in (None, 443) and (
                host in ("media.steampowered.com", "steamcdn-a.akamaihd.net") or any(
                    host == domain or host.endswith("." + domain)
                    for domain in ("steamstatic.com", "steamusercontent.com")
                )
            )
        except ValueError:
            return ""
        return str(value) if valid else ""

    def display_name(game: dict[str, Any]) -> str:
        names = game.get("names") or {}
        en = str(names.get("en") or game.get("name") or "Steam")
        cn = str(names.get("zh-CN") or en)
        tw = str(names.get("zh-TW") or cn)
        return f'<span data-game-name data-en="{esc(en)}" data-zh-cn="{esc(cn)}" data-zh-tw="{esc(tw)}">{esc(en)}</span>'

    def duration(minutes: Any) -> str:
        if isinstance(minutes, (int, float)) and not isinstance(minutes, bool) and 0 <= minutes < 1e9:
            return f'<strong>{f"{minutes / 60:,.1f}".removesuffix(".0")}</strong> {text("hours")}'
        return text("playtime_unavailable")

    library = snapshot.get("library")
    complete = isinstance(library, list) and snapshot.get("libraryStatus") == "complete"
    collection = library if isinstance(library, list) else snapshot.get("games", [])
    collection = sorted(collection, key=lambda game: game.get("playtimeMinutes") or 0, reverse=True)
    cases, templates = [], []
    seen = set()
    for game in collection:
        app = game.get("appId")
        if not isinstance(app, int) or isinstance(app, bool) or app <= 0 or app in seen:
            raise ValueError("Game appIds must be unique positive integers")
        seen.add(app)
        name = str(game.get("name") or f"Steam App {app}")
        title = display_name(game)
        search_name = name + " " + " ".join(str(value) for value in (game.get("names") or {}).values())
        horizontal = asset_url(game.get("imageUrl"))
        cover = asset_url(game.get("coverUrl")) or horizontal
        cover_html = f'<img data-game-cover src="{esc(cover)}" data-fallback="{esc(horizontal)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">' if cover else ''
        minutes = game.get("playtimeMinutes")
        achievement = game.get("achievements") or {}
        available = achievement.get("status") == "available"
        total = achievement.get("total", 0) if available else 0
        unlocked = achievement.get("unlocked", 0) if available else 0
        if not isinstance(total, int) or not isinstance(unlocked, int) or not 0 <= unlocked <= total:
            raise ValueError("Invalid achievement progress")
        progress = f'<div class="game-achievement-bar" aria-label="{unlocked} / {total}"><span style="width:{round(unlocked / total * 100, 1)}%"></span></div>' if total else ''
        recent = 0
        if game.get("lastPlayedAt"):
            try:
                from datetime import datetime
                recent = int(datetime.fromisoformat(str(game["lastPlayedAt"]).replace("Z", "+00:00")).timestamp())
            except ValueError:
                pass
        cases.append(f'''                        <article class="game-case" data-app-id="{app}" data-portal-entry="games-{app}" data-name="{esc(search_name)}" data-minutes="{minutes if isinstance(minutes, (int, float)) else -1}" data-recent="{recent}" data-completed="{unlocked}" data-total="{total}">
                            <button class="game-box" type="button" data-game-open="{app}" aria-label="{esc(name)}"><span class="game-box-spine" aria-hidden="true"></span><span class="game-box-cover"><span class="game-cover-title">{title}</span>{cover_html}</span></button>
                            <h4 class="game-case-title">{title}</h4><p class="game-case-hours">{duration(minutes)}</p>{progress}
                        </article>''')
        achievement_rows = []
        for item in achievement.get("items", []) if available else []:
            icon = asset_url(item.get("iconUrl"))
            icon_html = f'<img src="{esc(icon)}" alt="" width="48" height="48" loading="lazy" decoding="async">' if icon else '<span class="game-achievement-icon" aria-hidden="true">✦</span>'
            state_name = 'unlocked' if item.get('unlocked') else 'locked'
            achievement_rows.append(f'<li class="game-achievement is-{state_name}">{icon_html}<div><h4>{esc(item.get("name", ""))}</h4><p>{esc(item.get("description", ""))}</p><small>{text(state_name)}</small></div></li>')
        achievements_html = f'<p class="game-achievement-summary"><strong>{unlocked} / {total}</strong> {text("achievements_unlocked")}</p><ul class="game-achievements">{"".join(achievement_rows)}</ul>' if available else f'<p class="game-detail-unavailable">{text("no_achievements" if achievement.get("status") == "none" else "achievement_pending")}</p>'
        hero = f'<img src="{esc(horizontal)}" alt="" loading="lazy" decoding="async">' if horizontal else ''
        templates.append(f'''                    <template id="gameDetail-{app}"><div class="game-detail-hero">{hero}<h3>{title}</h3></div><div class="game-detail-stats"><span>{duration(minutes)} · {text("total_playtime")}</span><a href="https://store.steampowered.com/app/{app}/" target="_blank" rel="noopener noreferrer">{text("store")} ↗</a><a href="{profile_url}achievements/{app}/" target="_blank" rel="noopener noreferrer">{text("steam_achievements")} ↗</a></div><h3 class="game-achievement-heading">{text("achievements")}</h3>{achievements_html}</template>''')

    extras = snapshot.get("profileExtras") or {}
    avatar = asset_url(extras.get("avatarUrl") or snapshot.get("avatarUrl"))
    avatar_html = f'<img src="{esc(avatar)}" alt="" width="96" height="96" loading="lazy" decoding="async">' if avatar else ''
    count = snapshot.get("gameCount")
    count_html = f'<span class="games-count"><strong>{count:,}</strong> {text("owned_games")}</span>' if isinstance(count, int) and not isinstance(count, bool) and count >= 0 else ''
    level = extras.get("level")
    level_html = f'<span class="games-level"><strong>{int(level)}</strong> {text("level")}</span>' if isinstance(level, (int, float)) and level >= 0 else ''
    badges = []
    for badge in extras.get("badges", []):
        icon = asset_url(badge.get("imageUrl"))
        if not icon:
            continue
        badge_name = str(badge.get("name") or "Steam")
        badges.append(f'<figure class="game-badge"><img src="{esc(icon)}" alt="" width="64" height="64" loading="lazy" decoding="async"><figcaption>{esc(badge_name)}</figcaption></figure>')
    badge_html = f'<section class="games-badge-showcase"><div class="games-section-heading"><h3>{text("badges")}</h3><a href="{profile_url}badges/" target="_blank" rel="noopener noreferrer">{text("all_badges")} ↗</a></div><div class="games-badges">{"".join(badges)}</div></section>' if badges else ''
    background = extras.get("background") or {}
    video = asset_url(background.get("videoUrl"))
    poster = asset_url(background.get("posterUrl"))
    backdrop = f'<video data-games-background muted loop playsinline preload="none" aria-hidden="true" poster="{esc(poster)}"><source src="{esc(video)}" type="video/{"webm" if urlsplit(video).path.endswith(".webm") else "mp4"}"></video>' if video else ''
    notice = '' if complete else f'<p class="games-library-notice">{text("partial_library")}</p>'
    empty = text("private" if snapshot.get("visibility") == "private" else "recent_empty")
    shelves = '\n'.join(cases) or f'<p class="games-empty">{empty}</p>'
    notes, note_ids = [], set()
    for entry in config.get("entries", []):
        entry_id = str(entry["id"])
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", entry_id) or entry_id in note_ids:
            raise ValueError("Game note IDs must be unique and contain letters, numbers, underscores or hyphens")
        note_ids.add(entry_id)
        screenshot = ''
        if entry.get("image"):
            image = str(entry["image"])
            resolved = (root / image).resolve()
            if not image.startswith("images/games/") or not resolved.is_relative_to((root / "images/games").resolve()) or resolved.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp") or not resolved.is_file():
                raise ValueError("Game screenshots must be existing images under images/games/")
            screenshot = f'<div class="gallery-grid games-note-gallery" data-gallery-group><div class="gallery-item" role="button" tabindex="0" aria-label="{esc(lang_value(entry.get("title", {}), "en"))}" onclick="openLightbox(this)" onkeydown="if(event.key===\'Enter\'||event.key===\' \'){{event.preventDefault();openLightbox(this)}}"><img src="{esc(image)}" alt="" loading="lazy" decoding="async"><div class="gallery-caption">{text("note_" + entry_id + "_title")}</div></div></div>'
        notes.append(f'<article class="games-note" data-portal-entry="games-note-{esc(entry_id)}"><h4>{text("note_" + entry_id + "_title")}</h4><p>{text("note_" + entry_id + "_text")}</p>{screenshot}</article>')
    notes_html = f'<section class="games-notes"><div class="games-section-heading"><h3>{text("notes")}</h3></div>{"".join(notes)}</section>' if notes else ''
    updated = str(snapshot.get("libraryUpdatedAt") or snapshot.get("updatedAt") or '')
    stamp = f'<span>{text("updated")} <time datetime="{esc(updated)}">{esc(updated[:16].replace("T", " "))} UTC</time></span>' if updated else ''
    name = snapshot.get("displayName") or "Steam"
    return f'''            <section id="games" class="portal-content games-content" data-portal-content="games" hidden>
                <div class="games-showroom"><div class="games-backdrop" aria-hidden="true">{backdrop}</div>
                    <header class="games-profile-card"><a class="games-avatar" href="{profile_url}" target="_blank" rel="noopener noreferrer" aria-label="Steam · {esc(name)}">{avatar_html}<span aria-hidden="true">✦</span></a><div class="games-identity"><span class="games-kicker">PLAYER COLLECTION</span><h3>{esc(name)}</h3><div class="games-profile-stats">{count_html}{level_html}</div><a class="games-profile-link" href="{profile_url}" target="_blank" rel="noopener noreferrer">{text("visit_profile")} ↗</a></div><button type="button" data-games-motion aria-pressed="false">{text("motion_pause")}</button></header>
                    {badge_html}
                    <section id="gamesCabinet" class="games-cabinet" data-library-complete="{str(complete).lower()}" aria-labelledby="gamesCabinetTitle"><div class="games-section-heading"><h3 id="gamesCabinetTitle">{text("cabinet")}</h3><span><span id="gamesResultCount" role="status" aria-live="polite">{len(collection)} / {len(collection)}</span> {text("displayed")}</span></div>{notice}
                        <div class="games-cabinet-toolbar"><label for="gamesSearch">{text("search")}<input type="search" id="gamesSearch" autocomplete="off" data-placeholder-key="games_search_placeholder" placeholder="{esc(lang_value(values.get('games_search_placeholder', {}), 'en'))}"></label><label for="gamesSort">{text("sort")}<select id="gamesSort"><option value="playtime" data-key="games_sort_playtime">{esc(lang_value(values.get('games_sort_playtime', {}), 'en'))}</option><option value="name" data-key="games_sort_name">{esc(lang_value(values.get('games_sort_name', {}), 'en'))}</option><option value="recent" data-key="games_sort_recent">{esc(lang_value(values.get('games_sort_recent', {}), 'en'))}</option><option value="completion" data-key="games_sort_completion">{esc(lang_value(values.get('games_sort_completion', {}), 'en'))}</option></select></label></div>
                        <p id="gamesEmpty" class="games-empty" hidden>{text("no_matches")}</p><div id="gamesShelf" class="games-shelf">
{shelves}
                        </div>
                    </section>{notes_html}
                    <footer class="games-source"><a href="{profile_url}" target="_blank" rel="noopener noreferrer">{text("source")}</a>{stamp}</footer>
                </div>
                <dialog id="gameDetailDialog" class="game-detail-dialog" aria-labelledby="gameDetailTitle"><h2 id="gameDetailTitle" class="sr-only">{text("details")}</h2><button id="gameDetailClose" type="button">{text("close")}</button><div id="gameDetailBody"></div></dialog>
{chr(10).join(templates)}
            </section>'''


def render_life_wishlist(content: dict[str, Any]) -> str:
    wishlist = content["life"]["wishlist"]
    values = wishlist_text_values(content)

    def text(key: str) -> str:
        return f'<span data-key="{esc(key)}">{esc(lang_value(values[key], "en"))}</span>'

    cards = []
    for index, item in enumerate(wishlist.get("entries", [])):
        prefix = f"wishlist_item_{item['id']}"
        cards.append(f'''                    <article class="wishlist-item" data-portal-entry="wishlist-{esc(item['id'])}">
                        <span class="wishlist-number" aria-hidden="true">{index + 1:02d}</span>
                        <div><h3>{text(f"{prefix}_title")}</h3><p>{text(f"{prefix}_description")}</p>
                            <button type="button" class="wishlist-button" data-copy-wishlist="{esc(item['id'])}">{text("wishlist_join")}</button>
                        </div>
                    </article>''')
    listing = '\n'.join(cards) if cards else f'<p class="wishlist-empty">{text("wishlist_empty")}</p>'
    email = f"{content['site']['email_user']}@{content['site']['email_domain']}"
    subject = lang_value(values["wishlist_subject"], "en")
    body = lang_value(values["wishlist_body"], "en")
    draft = f"To: {email}\nSubject: {subject}\n\n{body}"
    mailto = f"mailto:{email}?subject={quote(subject, safe='')}&body={quote(body, safe='')}"
    return f'''            <section id="wishlist" class="portal-content" data-portal-content="wishlist" data-email="{esc(email)}" hidden>
                <div class="wishlist-page">
                    <p class="wishlist-intro">{text("wishlist_intro")}</p>
                    <div class="wishlist-list">{listing}</div>
                    <section class="wishlist-invitation" aria-labelledby="wishlistInviteTitle">
                        <h3 id="wishlistInviteTitle">{text("wishlist_invite_title")}</h3>
                        <p>{text("wishlist_invite_text")}</p>
                        <p class="wishlist-recipient">{text("wishlist_recipient")} · <a href="mailto:{esc(email)}">{esc(email)}</a></p>
                        <div class="wishlist-actions">
                            <button type="button" class="wishlist-button wishlist-button-primary" data-copy-wishlist="">{text("wishlist_copy")}</button>
                            <a class="wishlist-mail-link" id="wishlistMailLink" href="{esc(mailto)}">{text("wishlist_open_mail")} <span aria-hidden="true">↗</span></a>
                        </div>
                        <p id="wishlistMailStatus" class="wishlist-mail-status" role="status" aria-live="polite" aria-atomic="true"></p>
                        <p id="wishlistMailHint" class="wishlist-mail-hint" hidden>{text("wishlist_mail_hint")}</p>
                        <details class="wishlist-draft" id="wishlistDraft">
                            <summary>{text("wishlist_preview")}</summary>
                            <label class="sr-only" for="wishlistDraftText">{text("wishlist_draft_label")}</label>
                            <textarea id="wishlistDraftText" rows="12" readonly spellcheck="false">{esc(draft)}</textarea>
                        </details>
                    </section>
                </div>
            </section>'''


def render_life_profile(content: dict[str, Any]) -> str:
    hero = content["home"]["hero"]
    profile = content["life"]["profile"]
    copy = profile["copy"]
    def label(key: str) -> str:
        return f'<span data-key="profile_{key}">{esc(lang_value(copy[key], "en"))}</span>'
    links = "\n".join(
        f'<a href="{esc(link["href"])}" target="_blank" rel="noopener noreferrer">{esc(link["label"])}</a>'
        for link in hero.get("links", [])
    )
    email = f"{content['site']['email_user']}@{content['site']['email_domain']}"
    templates = json.loads(USERBOX_TEMPLATES_FILE.read_text(encoding="utf-8"))
    boxes = []
    for box in profile.get("userboxes", []):
        template = templates.get(box.get("wiki_template"))
        if template:
            variants = []
            for lang in LANGS:
                # Reviewed local snapshots retain the original template colors,
                # images, links and emphasis. No live Wikipedia embed is needed.
                markup = template["html"][lang].replace("{{text}}", esc(lang_value(box.get("text", {}), lang)))
                hidden = "" if lang == "en" else " hidden"
                variants.append(f'<div class="wiki-userbox-variant" data-userbox-language="{lang}"{hidden}>{markup}</div>')
            boxes.append(f'<li class="wiki-userbox" data-userbox="{esc(box["id"])}">' + "\n".join(variants) + '</li>')
            continue
        tone = box.get("tone", "blue")
        if tone not in {"blue", "green", "amber", "violet", "neutral"}:
            tone = "blue"
        boxes.append(f"""<li class="wiki-userbox wiki-userbox-custom" data-tone="{tone}">
            <span class="wiki-userbox-mark" aria-hidden="true">{esc(box.get('mark', ''))}</span>
            <span class="wiki-userbox-text" data-key="userbox_{esc(box['id'])}">{esc(lang_value(box.get('text', {}), 'en'))}</span>
        </li>""")
    box_content = '<ul class="wiki-userboxes">' + "\n".join(boxes) + '</ul>' if boxes else ''
    return f"""            <section id="profile" class="portal-content personal-profile" data-portal-content="profile" hidden>
                <article class="profile-page">
                    <header class="profile-intro">
                        <figure class="profile-portrait">
                            <img src="{esc(hero['avatar'])}" alt="{esc(plain_html_text(lang_value(hero['name_html'], 'en')))}" loading="lazy" decoding="async" width="160" height="160">
                        </figure>
                        <div class="profile-heading">
                            <h3 data-key="life_about_name">{esc(plain_html_text(lang_value(hero['name_html'], 'en')))}</h3>
                            <p class="profile-handle">@{esc(profile['username'])}</p>
                            <p class="profile-role" data-key="life_about_title">{esc(plain_html_text(lang_value(hero['title'], 'en')))}</p>
                        </div>
                    </header>
                    <div class="profile-bio">
                        <p class="profile-welcome">{label('welcome')}</p>
                        <p data-key="life_about_bio">{esc(lang_value(hero['bio'], 'en'))}</p>
                        <p class="profile-location" data-key="life_about_location">{esc(lang_value(hero['location'], 'en'))}</p>
                    </div>
                    <section id="profile-userboxes" class="profile-box-section">
                        {box_content}
                    </section>
                    <footer class="profile-contact">
                        <h4>{label('contact')}</h4>
                        <div class="profile-links">{links}<a href="mailto:{esc(email)}" data-key="life_action_email">Email</a></div>
                    </footer>
                </article>
            </section>"""


def render_visited(content: dict[str, Any]) -> str:
    # 修改源名单后 --life-only 同步页面文案；还必须 build-footprint-atlas.py --package 才会点亮新城市。
    values = content["life"]["footprints"].get("visited_china", [])
    rows = ",\n".join(f"    {json.dumps(value, ensure_ascii=False)}" for value in values)
    return "const visited = [\n" + rows + "\n];"


def render_visited_countries(content: dict[str, Any]) -> str:
    values = content["life"]["footprints"].get("visited_countries", [])
    return "const visitedCountries = " + json_js(values) + ";"


def render_citations(content: dict[str, Any]) -> str:
    citations = {
        item["id"]: item["citation"]
        for item in content["home"].get("publications", [])
        if item.get("id") and item.get("citation")
    }
    return "/* ===== Citations ===== */\nconst citations = " + json_js(citations) + ";"


def render_home_updates(root: Path, content: dict[str, Any], write: bool) -> str:
    path = root / "index.html"
    text = path.read_text(encoding="utf-8")
    text = replace_region(text, "HOME_NEWS", render_home_news(content), r'<!-- ===== News ===== -->\s*<section id="news".*?</section>')
    text = replace_region(text, "HOME_PUBLICATIONS", render_publications(content), r'<!-- ===== Publications ===== -->\s*<section id="publications".*?</section>')
    translations = home_translations(content)
    current_translations = json.loads(re.search(r'const i18n = (\{.*?\});', text, re.S).group(1))
    news_keys = {key_for("news", item, index) for index, item in enumerate(content["home"]["news"])}
    label_keys = {"nav_pubs", "title_pubs", "news_read", "equal", "corresponding", "lead", "zhiyuan_award"}
    for lang in LANGS:
        for key, value in translations[lang].items():
            if key in label_keys or key in news_keys or key.startswith(("journal_", "summary_")) or "_journal_" in key:
                current_translations[lang][key] = value
    translation_script = "/* ===== i18n Content ===== */\nconst i18n = " + json_js(current_translations) + ";"
    text = replace_code_region(text, "HOME_I18N", translation_script, r'/\* ===== i18n Content ===== \*/\s*const i18n = \{.*?\};')
    text = replace_code_region(text, "HOME_CITATIONS", render_citations(content), r'/\* ===== Citations ===== \*/\s*const citations = \{.*?\};')
    text = re.sub(r'(<a\b[^>]*data-key="nav_pubs"[^>]*>).*?(</a>)', lambda match: match[1] + esc(content["home"]["labels"]["en"]["nav_pubs"]) + match[2], text)
    if write:
        path.write_text(text, encoding="utf-8", newline="\n")
    return text


def render_reading_updates(root: Path, content: dict[str, Any], write: bool) -> dict[Path, str]:
    artifacts = {}
    for filename in ("life.html", "observatory.html"):
        path = root / filename
        artifacts[path] = replace_region(path.read_text(encoding="utf-8"), "LIFE_READING", render_reading(content), r'<section id="reading".*?</section>')
    data_path = root / "assets/life/scripts/01-content-data.js"
    data_text = data_path.read_text(encoding="utf-8")
    current = json.loads(re.search(r'const i18n = (\{.*?\});', data_text, re.S).group(1))
    for lang in LANGS:
        current[lang] = {key: value for key, value in current[lang].items() if not key.startswith("reading_")}
        for key in ("title_reading", "nav_reading"):
            current[lang][key] = content["life"]["labels"][lang][key]
        current[lang].update({key: lang_value(value, lang) for key, value in reading_text_values(content).items()})
    script = "/* ===== i18n ===== */\nconst i18n = " + json_js(current) + ";"
    artifacts[data_path] = replace_code_region(data_text, "LIFE_I18N", script, r'const i18n = \{.*?\};')
    if write:
        for path, rendered in artifacts.items():
            path.write_text(rendered, encoding="utf-8", newline="\n")
    return artifacts


def render_home(root: Path, content: dict[str, Any], write: bool) -> str:
    path = root / "index.html"
    text = path.read_text(encoding="utf-8")
    text = replace_region(text, "HOME_HERO", render_home_hero(content), r'<section class="hero" id="about">.*?</section>')
    text = replace_region(text, "HOME_NEWS", render_home_news(content), r'<!-- ===== News ===== -->\s*<section id="news".*?</section>')
    text = replace_region(text, "HOME_PUBLICATIONS", render_publications(content), r'<!-- ===== Publications ===== -->\s*<section id="publications".*?</section>')
    text = replace_region(text, "HOME_EXPERIENCE", render_experience(content), r'<section id="experience">.*?</section>')
    text = replace_region(text, "HOME_PROJECTS", render_projects(content), r'<!-- ===== Projects ===== -->\s*<section id="projects".*?</section>')
    text = replace_region(text, "HOME_HIGHLIGHTS", render_home_highlights(content), r'<section id="inventions">.*?<section id="honors">.*?</section>')
    portal = re.search(r'<section\b[^>]*\bid="life-portal"[^>]*>.*?</section>', text, re.S)
    if portal:
        english = home_translations(content)["en"]
        updated = re.sub(
            r'(?P<opening><(?P<tag>[\w-]+)\b[^>]*\bdata-key="(?P<key>[^"]+)"[^>]*>)[^<]*(?=</(?P=tag)>)',
            lambda match: match["opening"] + esc(english[match["key"]])
            if match["key"] in english else match[0],
            portal[0],
        )
        text = text[:portal.start()] + updated + text[portal.end():]
    else:
        text = replace_region(text, "HOME_GALLERY", render_home_gallery(content), r'<!-- ===== Gallery ===== -->\s*<section id="gallery".*?</section>')
    footer = content["site"]["footer"].replace("Runde Yang", '<span data-site-name-text>Runde Yang</span>')
    text = replace_region(text, "HOME_FOOTER", f'<footer class="footer">\n    <span>{footer}</span>\n    <span>UI inspired by <a href="https://w-r-s.github.io/" target="_blank" rel="noopener noreferrer">Rongsheng Wang</a> · <a href="https://github.com/w-r-s/w-r-s.github.io" target="_blank" rel="noopener noreferrer">Template ↗</a></span>\n</footer>', r'<footer class="footer">.*?</footer>')
    text = replace_code_region(text, "HOME_I18N", render_home_i18n(content), r'/\* ===== i18n Content ===== \*/\s*const i18n = \{.*?\};')
    text = replace_code_region(text, "HOME_CITATIONS", render_citations(content), r'/\* ===== Citations ===== \*/\s*const citations = \{.*?\};')

    text = text.replace("const u = 'yangrundemdj', d = 'gmail.com';", f"const u = '{content['site']['email_user']}', d = '{content['site']['email_domain']}';")

    if write:
        path.write_text(text, encoding="utf-8", newline="\n")
    return text


def render_life_artifacts(
    root: Path,
    content: dict[str, Any],
) -> tuple[str, str]:
    html_path = root / "life.html"
    content_data_path = root / "assets" / "life" / "scripts" / "01-content-data.js"
    html_text = html_path.read_text(encoding="utf-8")
    content_data_text = content_data_path.read_text(encoding="utf-8")
    html_text = replace_region(html_text, "LIFE_GALLERY", render_life_gallery(content), r'<!-- Gallery -->\s*<section id="gallery".*?</section>')
    html_text = replace_region(html_text, "LIFE_FOOTPRINTS", render_footprints(content), r'<section id="footprints".*?</section>')
    html_text = replace_region(html_text, "LIFE_SHELF", render_shelf(content), r'<!-- Shelf -->\s*<section id="shelf".*?</section>')
    html_text = replace_region(html_text, "LIFE_THOUGHTS", render_thoughts(content), r'<!-- Thoughts -->\s*<section id="thoughts".*?</section>')
    html_text = replace_region(html_text, "LIFE_READING", render_reading(content), r'<section id="reading".*?</section>')
    html_text = replace_region(html_text, "LIFE_FRIENDS", render_friends(content), r'<!-- Friends -->\s*<section id="friends".*?</section>')
    html_text = replace_region(html_text, "LIFE_PROFILE", render_life_profile(content), r'<section id="profile".*?</section>')
    html_text = replace_region(html_text, "LIFE_WINE", render_life_wine(content), r'<section id="wine".*?</section>')
    html_text = replace_region(html_text, "LIFE_WISHLIST", render_life_wishlist(content), r'<section id="wishlist".*?</section>')
    html_text = replace_region(html_text, "LIFE_GAMES", render_life_games(content, root), r'<section id="games".*?</section>')
    content_data_text = replace_code_region(content_data_text, "LIFE_I18N", render_life_i18n(content), r'/\* ===== i18n ===== \*/\s*const i18n = \{.*?\};')
    content_data_text = replace_code_region(content_data_text, "LIFE_VISITED", render_visited(content), r'const visited = \[.*?\];')
    content_data_text = replace_code_region(
        content_data_text,
        "LIFE_VISITED_COUNTRIES",
        render_visited_countries(content),
        r"const visitedCountries = \[.*?\];",
    )
    return html_text, content_data_text


def render_observatory(html_text: str) -> str:
    """Share the Life shell/content while selecting the restored observer renderer."""
    html_text = html_text.replace('<!DOCTYPE html>', '<!DOCTYPE html>\n<!-- Generated from life.html by site_renderer.py; edit the shared source. -->', 1)
    html_text = html_text.replace('<title>Life Beyond Research · Runde Yang</title>', '<title>Sky from the Solar System · Runde Yang</title>', 1)
    html_text = html_text.replace("target.pathname = '/life';", "target.pathname = '/observatory';", 1)
    html_text = html_text.replace('<body class="lang-en star-map">', '<body class="lang-en star-map observed-sky">', 1)
    for name in ('07-star-map-renderer.js', '19-star-map.js'):
        html_text = html_text.replace(f'assets/life/scripts/{name}', f'assets/life/observatory/{name}')
    html_text, replaced = re.subn(
        r'    <!-- SOLAR_DESTINATION_START -->.*?    <!-- SOLAR_DESTINATION_END -->',
        '    <a class="observatory-return" id="observatoryReturn" href="life.html">← Return to the star map</a>',
        html_text,
        count=1,
        flags=re.DOTALL,
    )
    if replaced != 1:
        raise RuntimeError('Life must contain the solar destination region to generate observatory.html')
    return html_text


def render_life(root: Path, content: dict[str, Any], write: bool) -> str:
    html_path = root / "life.html"
    content_data_path = root / "assets" / "life" / "scripts" / "01-content-data.js"
    html_text, content_data_text = render_life_artifacts(root, content)
    if write:
        html_path.write_text(html_text, encoding="utf-8", newline="\n")
        (root / "observatory.html").write_text(render_observatory(html_text), encoding="utf-8", newline="\n")
        content_data_path.write_text(content_data_text, encoding="utf-8", newline="\n")
    return html_text


def render_site(root: Path = ROOT, write: bool = True) -> tuple[str, str]:
    content = load_content(root)
    if write:
        validate_content(content, require_star_bindings=False)
        bindings_changed = assign_missing_star_bindings(content)
        validate_content(content)
        if bindings_changed:
            (root / "site_content.json").write_text(
                json.dumps(content, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    else:
        validate_content(content)
    return render_home(root, content, write), render_life(root, content, write)


def render_life_only(root: Path = ROOT, write: bool = True) -> str:
    content = load_content(root)
    if write:
        validate_content(content, require_star_bindings=False)
        bindings_changed = assign_missing_star_bindings(content)
        validate_content(content)
        if bindings_changed:
            (root / "site_content.json").write_text(
                json.dumps(content, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
    else:
        validate_content(content)
    return render_life(root, content, write)


def require_current_artifact(path: Path, expected: str, root: Path) -> None:
    current = path.read_text(encoding="utf-8")
    if current == expected:
        return
    try:
        label = path.relative_to(root)
    except ValueError:
        label = path
    raise RuntimeError(
        f"{label} is out of date; run site_renderer.py to regenerate it"
    )


def check_life_render(root: Path = ROOT) -> tuple[str, str]:
    content = load_content(root)
    validate_content(content)
    html_text, content_data_text = render_life_artifacts(root, content)
    require_current_artifact(root / "life.html", html_text, root)
    require_current_artifact(root / "observatory.html", render_observatory(html_text), root)
    require_current_artifact(
        root / "assets" / "life" / "scripts" / "01-content-data.js",
        content_data_text,
        root,
    )
    return html_text, content_data_text


def check_site_render(root: Path = ROOT) -> tuple[str, str, str]:
    content = load_content(root)
    validate_content(content)
    home_text = render_home(root, content, write=False)
    life_text, content_data_text = render_life_artifacts(root, content)
    require_current_artifact(root / "index.html", home_text, root)
    require_current_artifact(root / "life.html", life_text, root)
    require_current_artifact(root / "observatory.html", render_observatory(life_text), root)
    require_current_artifact(
        root / "assets" / "life" / "scripts" / "01-content-data.js",
        content_data_text,
        root,
    )
    return home_text, life_text, content_data_text


def render_games_updates(root: Path, content: dict[str, Any], write: bool = True) -> dict[Path, str]:
    """Limit scheduled Steam updates to Games; preserve other authored regions."""
    page = root / "life.html"
    life = replace_region(page.read_text(encoding="utf-8"), "LIFE_GAMES", render_life_games(content, root), r'<section id="games".*?</section>')
    data_path = root / "assets/life/scripts/01-content-data.js"
    source = data_path.read_text(encoding="utf-8")
    start = re.search(r"const i18n\s*=\s*", source)
    if not start:
        raise ValueError("Life translation dictionary is missing")
    translations, length = json.JSONDecoder().raw_decode(source[start.end():])
    values = games_text_values(content)
    for lang in LANGS:
        translations[lang] = {key: value for key, value in translations[lang].items() if not key.startswith("games_")}
        translations[lang]["title_games"] = content["life"]["labels"][lang]["title_games"]
        translations[lang].update({key: lang_value(value, lang) for key, value in values.items()})
    source = source[:start.end()] + json_js(translations) + source[start.end() + length:]
    artifacts = {page: life, root / "observatory.html": render_observatory(life), data_path: source}
    if write:
        for path, rendered in artifacts.items():
            path.write_text(rendered, encoding="utf-8", newline="\n")
    return artifacts


def main() -> int:
    parser = argparse.ArgumentParser(description="Render static homepage HTML from site_content.json.")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Render in memory, verify generated artifacts are current, and do not write files.",
    )
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument(
        "--games-only",
        action="store_true",
        help="Update Steam snapshots, game notes and their translations on both Life pages only.",
    )
    scope.add_argument(
        "--reading-only",
        action="store_true",
        help="Render only the reading collections and their translations on both Life pages.",
    )
    scope.add_argument(
        "--life-only",
        action="store_true",
        help="Render only life.html, leaving index.html byte-for-byte untouched.",
    )
    scope.add_argument(
        "--home-updates-only",
        action="store_true",
        help="Render only homepage news, journals, publications, and their translations.",
    )
    args = parser.parse_args()
    if args.games_only:
        content = load_content(ROOT, resolve_external=False)
        artifacts = render_games_updates(ROOT, content, write=not args.check)
        if args.check:
            for path, rendered in artifacts.items():
                require_current_artifact(path, rendered, ROOT)
        print("Games render check passed" if args.check else "Rendered games on both Life pages")
    elif args.reading_only:
        content = load_content(ROOT)
        validate_content(content)
        artifacts = render_reading_updates(ROOT, content, write=not args.check)
        if args.check:
            for path, rendered in artifacts.items():
                require_current_artifact(path, rendered, ROOT)
        print("Reading render check passed" if args.check else "Rendered reading collections")
    elif args.home_updates_only:
        content = load_content(ROOT)
        validate_content(content)
        rendered = render_home_updates(ROOT, content, write=not args.check)
        if args.check:
            require_current_artifact(ROOT / "index.html", rendered, ROOT)
        print("Homepage updates check passed" if args.check else "Rendered homepage updates")
    elif args.check and args.life_only:
        check_life_render(ROOT)
        print("Life render check passed")
    elif args.check:
        check_site_render(ROOT)
        print("Render check passed")
    elif args.life_only:
        render_life_only(ROOT, write=not args.check)
        print("Rendered life.html")
    else:
        render_site(ROOT, write=not args.check)
        print("Rendered index.html and life.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
