#!/usr/bin/env python3
"""Analyze a mixed Hebrew + transliterated-English text document.

Features:
- Token frequency analysis for Hebrew and Latin transliterations.
- Hebrew normalization (removes niqqud/cantillation marks).
- Optional transliteration grouping (e.g., YHWH/Yahweh/Adonai).
- Optional stopword filtering.
- Optional JSON export.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

# Default transliteration groups; keys are canonical labels.
DEFAULT_TRANSLITERATION_MAP: dict[str, list[str]] = {
    "yhwh": [
        "yhwh",
        "yahweh",
        "yehovah",
        "jehovah",
        "adonai",
        "hashem",
    ],
    "elohim": ["elohim", "elohiym", "elohim"],
    "el": ["el", "eloah", "eloahh"],
    "torah": ["torah", "towrah"],
    "shalom": ["shalom", "shalomim"],
    "chesed": ["chesed", "hesed", "checed"],
    "ruach": ["ruach", "ruah", "ruakh"],
    "mashiach": ["mashiach", "messiah", "mashiyach"],
    "ben": ["ben", "ben-", "benay"],
    "shalach": ["shalach", "shalakh"],
}

# Hebrew + latin tokens with optional apostrophes/hyphens inside.
TOKEN_RE = re.compile(r"[\u0590-\u05FF]+(?:[-'][\u0590-\u05FF]+)*|[A-Za-z]+(?:[-'][A-Za-z]+)*")
VERSE_REF_RE = re.compile(r"\b([1-3]?\s?[A-Za-z]+)\s+(\d+):(\d+)\b")


def strip_hebrew_marks(text: str) -> str:
    """Remove Hebrew niqqud/cantillation marks from a string."""
    decomposed = unicodedata.normalize("NFKD", text)
    cleaned = "".join(ch for ch in decomposed if not (0x0591 <= ord(ch) <= 0x05C7))
    return unicodedata.normalize("NFC", cleaned)


def is_hebrew(token: str) -> bool:
    return any("\u0590" <= ch <= "\u05FF" for ch in token)


def normalize_token(token: str) -> str:
    token = token.strip("-'")
    if not token:
        return ""
    if is_hebrew(token):
        return strip_hebrew_marks(token)
    return token.lower()


def load_stopwords(path: Path | None) -> set[str]:
    if path is None:
        return set()
    raw = path.read_text(encoding="utf-8")
    return {
        normalize_token(line)
        for line in raw.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def build_transliteration_index(mapping: dict[str, list[str]]) -> dict[str, str]:
    index: dict[str, str] = {}
    for canonical, variants in mapping.items():
        for v in variants:
            normalized = normalize_token(v)
            if normalized:
                index[normalized] = canonical
    return index


def load_translit_mapping(path: Path | None) -> dict[str, list[str]]:
    if path is None:
        return DEFAULT_TRANSLITERATION_MAP
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Transliteration map must be a JSON object of canonical -> [variants].")
    parsed: dict[str, list[str]] = {}
    for key, value in data.items():
        if not isinstance(key, str) or not isinstance(value, list) or not all(isinstance(x, str) for x in value):
            raise ValueError("Invalid transliteration map format.")
        parsed[key] = value
    return parsed


def tokenize(text: str) -> Iterable[str]:
    for match in TOKEN_RE.finditer(text):
        token = normalize_token(match.group(0))
        if token:
            yield token


def analyze_text(
    text: str,
    stopwords: set[str],
    translit_index: dict[str, str],
) -> dict[str, object]:
    token_counter: Counter[str] = Counter()
    grouped_counter: Counter[str] = Counter()
    by_script = defaultdict(int)

    for token in tokenize(text):
        if token in stopwords:
            continue

        token_counter[token] += 1
        if is_hebrew(token):
            by_script["hebrew"] += 1
        else:
            by_script["latin_or_transliterated"] += 1

        if token in translit_index:
            grouped_counter[translit_index[token]] += 1

    verse_refs = [f"{book.strip()} {chapter}:{verse}" for book, chapter, verse in VERSE_REF_RE.findall(text)]

    return {
        "summary": {
            "total_tokens": sum(token_counter.values()),
            "unique_tokens": len(token_counter),
            "hebrew_tokens": by_script["hebrew"],
            "latin_or_transliterated_tokens": by_script["latin_or_transliterated"],
            "verse_references_found": len(verse_refs),
        },
        "top_tokens": token_counter,
        "transliteration_groups": grouped_counter,
        "verse_references": verse_refs,
    }


def print_report(result: dict[str, object], top_n: int) -> None:
    summary = result["summary"]
    print("=== Document Summary ===")
    for key, value in summary.items():
        print(f"{key}: {value}")

    print("\n=== Top Tokens ===")
    for token, count in result["top_tokens"].most_common(top_n):
        print(f"{token:20} {count}")

    grouped = result["transliteration_groups"]
    if grouped:
        print("\n=== Transliteration Groups ===")
        for canonical, count in grouped.most_common():
            print(f"{canonical:20} {count}")

    refs = result["verse_references"]
    if refs:
        print("\n=== Verse References (detected) ===")
        for ref in refs:
            print(ref)


def counter_to_plain(obj: object) -> object:
    if isinstance(obj, Counter):
        return dict(obj)
    if isinstance(obj, dict):
        return {k: counter_to_plain(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [counter_to_plain(x) for x in obj]
    return obj


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze a Hebrew Bible-based text document.")
    parser.add_argument("input_file", type=Path, help="Path to input text file")
    parser.add_argument("--top", type=int, default=30, help="Number of top tokens to display")
    parser.add_argument("--stopwords", type=Path, help="Optional newline-delimited stopwords file")
    parser.add_argument(
        "--translit-map",
        type=Path,
        help="Optional JSON map: canonical -> list of variant transliterations",
    )
    parser.add_argument("--json-out", type=Path, help="Optional output path for JSON results")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    text = args.input_file.read_text(encoding="utf-8")

    stopwords = load_stopwords(args.stopwords)
    translit_map = load_translit_mapping(args.translit_map)
    translit_index = build_transliteration_index(translit_map)

    result = analyze_text(text, stopwords=stopwords, translit_index=translit_index)
    print_report(result, top_n=args.top)

    if args.json_out:
        args.json_out.write_text(
            json.dumps(counter_to_plain(result), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nJSON report saved to: {args.json_out}")


if __name__ == "__main__":
    main()
