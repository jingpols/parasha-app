#!/usr/bin/env python3
"""Build expanded topical chains in data/chains.json from existing data/xrefs/ shards."""

from __future__ import annotations

import argparse
import json
from collections import deque
from pathlib import Path

BOOK_ORDER = [
    "GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA",
    "1KI", "2KI", "1CH", "2CH", "EZR", "NEH", "EST", "JOB", "PSA", "PRO",
    "ECC", "SNG", "ISA", "JER", "LAM", "EZK", "DAN", "HOS", "JOL", "AMO",
    "OBA", "JON", "MIC", "NAH", "HAB", "ZEP", "HAG", "ZEC", "MAL", "MAT",
    "MRK", "LUK", "JHN", "ACT", "ROM", "1CO", "2CO", "GAL", "EPH", "PHP",
    "COL", "1TH", "2TH", "1TI", "2TI", "TIT", "PHM", "HEB", "JAS", "1PE",
    "2PE", "1JN", "2JN", "3JN", "JUD", "REV",
]
BOOK_RANK = {code: idx for idx, code in enumerate(BOOK_ORDER)}

BOOK_NAMES = {
    "GEN": "Genesis", "EXO": "Exodus", "LEV": "Leviticus", "NUM": "Numbers",
    "DEU": "Deuteronomy", "JOS": "Joshua", "JDG": "Judges", "RUT": "Ruth",
    "1SA": "1 Samuel", "2SA": "2 Samuel", "1KI": "1 Kings", "2KI": "2 Kings",
    "1CH": "1 Chronicles", "2CH": "2 Chronicles", "EZR": "Ezra", "NEH": "Nehemiah",
    "EST": "Esther", "JOB": "Job", "PSA": "Psalm", "PRO": "Proverbs",
    "ECC": "Ecclesiastes", "SNG": "Song of Solomon", "ISA": "Isaiah",
    "JER": "Jeremiah", "LAM": "Lamentations", "EZK": "Ezekiel", "DAN": "Daniel",
    "HOS": "Hosea", "JOL": "Joel", "AMO": "Amos", "OBA": "Obadiah",
    "JON": "Jonah", "MIC": "Micah", "NAH": "Nahum", "HAB": "Habakkuk",
    "ZEP": "Zephaniah", "HAG": "Haggai", "ZEC": "Zechariah", "MAL": "Malachi",
    "MAT": "Matthew", "MRK": "Mark", "LUK": "Luke", "JHN": "John",
    "ACT": "Acts", "ROM": "Romans", "1CO": "1 Corinthians", "2CO": "2 Corinthians",
    "GAL": "Galatians", "EPH": "Ephesians", "PHP": "Philippians",
    "COL": "Colossians", "1TH": "1 Thessalonians", "2TH": "2 Thessalonians",
    "1TI": "1 Timothy", "2TI": "2 Timothy", "TIT": "Titus", "PHM": "Philemon",
    "HEB": "Hebrews", "JAS": "James", "1PE": "1 Peter", "2PE": "2 Peter",
    "1JN": "1 John", "2JN": "2 John", "3JN": "3 John", "JUD": "Jude",
    "REV": "Revelation",
}

# Define as many seed topics as you want; each seeds a BFS walk over data/xrefs/*.json
TOPIC_SEEDS = {
    "shepherd_flock": {
        "title": "Good Shepherd / Sheep",
        "keywords": ["sheep", "shepherd", "flock", "pasture", "fold", "hireling", "wolf"],
        "seeds": ["PSA.23.1", "EZK.34.11", "JHN.10.11", "1PE.5.4"],
    },
    "covenant": {
        "title": "Covenant",
        "keywords": ["covenant", "berit", "promise", "oath", "testament"],
        "seeds": ["GEN.9.9", "GEN.15.18", "EXO.19.5", "JER.31.31", "HEB.8.6"],
    },
    "passover_lamb": {
        "title": "Passover / Lamb",
        "keywords": ["lamb", "passover", "pesach", "doorpost", "unleavened", "sacrifice"],
        "seeds": ["EXO.12.3", "ISA.53.7", "JHN.1.29", "1CO.5.7", "REV.5.6"],
    },
    "salvation_redemption": {
        "title": "Salvation & Redemption",
        "keywords": ["salvation", "save", "saved", "redeem", "redemption", "ransom", "deliver", "savior"],
        "seeds": ["EXO.15.2", "ISA.12.2", "JHN.3.16", "ACT.4.12", "EPH.2.8"],
    },
    "sabbath_rest": {
        "title": "Sabbath & Rest",
        "keywords": ["sabbath", "shabbat", "rest", "seventh", "cease"],
        "seeds": ["GEN.2.3", "EXO.20.8", "ISA.58.13", "MRK.2.27", "HEB.4.9"],
    },
}


def ref_sort_key(ref: str) -> tuple[int, int, int]:
    parts = ref.split(".")
    if len(parts) < 3:
        return (999, 0, 0)
    book = BOOK_RANK.get(parts[0], 999)
    try:
        ch, vs = int(parts[1]), int(parts[2])
    except ValueError:
        ch, vs = 0, 0
    return (book, ch, vs)


def format_human(ref: str) -> str:
    parts = ref.split(".")
    if len(parts) < 3:
        return ref
    name = BOOK_NAMES.get(parts[0], parts[0])
    return f"{name} {parts[1]}:{parts[2]}"


def load_xrefs(xrefs_dir: Path) -> dict[str, list[tuple[str, int]]]:
    graph: dict[str, list[tuple[str, int]]] = {}
    for path in sorted(xrefs_dir.glob("*.json")):
        if path.name == "manifest.json":
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for src, edges in data.items():
            graph[src] = [(dst, int(votes)) for dst, votes in edges]
    return graph


def walk_chain(
    graph: dict[str, list[tuple[str, int]]],
    seeds: list[str],
    max_verses: int = 30,
    max_depth: int = 2,
    branch_limit: int = 5,
    min_votes: int = 5,
) -> list[str]:
    visited: dict[str, int] = {}
    queue: deque[tuple[str, int]] = deque()

    for seed in seeds:
        visited[seed] = 10_000  # Keep seed verses at the top
        queue.append((seed, 0))

    while queue and len(visited) < max_verses * 3:
        current, depth = queue.popleft()
        if depth >= max_depth:
            continue
        neighbors = graph.get(current, [])
        for dst, votes in neighbors[:branch_limit]:
            if votes < min_votes:
                continue
            if dst not in visited or votes > visited[dst]:
                visited[dst] = votes
                queue.append((dst, depth + 1))

    # Keep the highest-scoring verses, then sort in biblical order
    top = sorted(visited.items(), key=lambda item: (-item[1], ref_sort_key(item[0])))[:max_verses]
    ordered = sorted((ref for ref, _ in top), key=ref_sort_key)
    return ordered


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate topical chains JSON from data/xrefs/ shards.")
    parser.add_argument("--xrefs-dir", type=Path, default=Path("data/xrefs"))
    parser.add_argument("--out", type=Path, default=Path("data/chains.json"))
    parser.add_argument("--max-verses", type=int, default=30)
    parser.add_argument("--min-votes", type=int, default=5)
    parser.add_argument("--format", choices=["human", "usfm"], default="human")
    args = parser.parse_args()

    graph = load_xrefs(args.xrefs_dir)
    result: dict[str, dict[str, object]] = {}

    for key, cfg in TOPIC_SEEDS.items():
        refs = walk_chain(
            graph,
            cfg["seeds"],
            max_verses=args.max_verses,
            min_votes=args.min_votes,
        )
        verses = [format_human(r) if args.format == "human" else r for r in refs]
        result[key] = {
            "title": cfg["title"],
            "keywords": cfg["keywords"],
            "verses": verses,
        }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(result)} chains to {args.out}")


if __name__ == "__main__":
    main()
