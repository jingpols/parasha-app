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

TOPIC_SEEDS = {
    "covenant": {
        "title": "Covenant",
        "keywords": ["covenant", "berit", "promise", "oath", "agreement", "testament", "everlasting", "blood"],
        "seeds": ["GEN.6.18", "GEN.9.9", "GEN.15.18", "EXO.19.5", "JER.31.31", "HEB.8.6"],
    },
    "shepherd_flock": {
        "title": "Good Shepherd / Sheep",
        "keywords": ["sheep", "shepherd", "flock", "pasture", "fold", "hireling", "wolf", "stray", "lost", "feed"],
        "seeds": ["PSA.23.1", "ISA.40.11", "EZK.34.11", "JHN.10.11", "1PE.5.4"],
    },
    "passover_lamb": {
        "title": "Passover / Lamb",
        "keywords": ["lamb", "passover", "pesach", "blood", "doorpost", "sacrifice", "slain", "unleavened"],
        "seeds": ["GEN.22.8", "EXO.12.3", "ISA.53.7", "JHN.1.29", "1CO.5.7", "REV.5.6"],
    },
    "salvation_redemption": {
        "title": "Salvation & Redemption",
        "keywords": ["salvation", "save", "saved", "redeem", "redemption", "ransom", "deliver", "deliverance", "savior", "rescue"],
        "seeds": ["EXO.15.2", "PSA.27.1", "ISA.12.2", "JHN.3.16", "ACT.4.12", "EPH.2.8"],
    },
    "sabbath_rest": {
        "title": "Sabbath & Rest",
        "keywords": ["sabbath", "shabbat", "rest", "seventh", "holy", "cease", "sanctify"],
        "seeds": ["GEN.2.3", "EXO.20.8", "LEV.23.3", "ISA.58.13", "MRK.2.27", "HEB.4.9"],
    },
    "feasts_moedim": {
        "title": "Appointed Times / Feasts (Moedim)",
        "keywords": ["feast", "feasts", "moedim", "appointed", "festival", "shavuot", "pentecost", "sukkot", "booths", "atonement", "trumpets", "yom kippur", "firstfruits"],
        "seeds": ["GEN.1.14", "LEV.23.1", "DEU.16.1", "ZEC.14.16", "ACT.2.1", "COL.2.16"],
    },
    "priesthood_levites": {
        "title": "Priesthood & Levites",
        "keywords": ["priest", "priests", "priesthood", "levite", "levites", "aaron", "melchizedek", "incense", "high priest"],
        "seeds": ["GEN.14.18", "EXO.28.1", "NUM.6.24", "PSA.110.4", "HEB.4.14", "1PE.2.9"],
    },
    "exodus_deliverance": {
        "title": "Exodus & Deliverance",
        "keywords": ["exodus", "egypt", "pharaoh", "plague", "bondage", "slavery", "wilderness", "red sea", "sinai", "manna"],
        "seeds": ["GEN.15.13", "EXO.3.7", "EXO.12.31", "EXO.14.13", "EXO.16.4", "1CO.10.1"],
    },
    "blessings_curses": {
        "title": "Blessings & Curses",
        "keywords": ["bless", "blessed", "blessing", "blessings", "curse", "cursed", "curses", "obey", "obedience", "choose life"],
        "seeds": ["GEN.12.2", "LEV.26.1", "DEU.11.26", "DEU.28.1", "DEU.30.15", "GAL.3.13"],
    },
    "torah_word": {
        "title": "Torah / Word & Law",
        "keywords": ["law", "torah", "commandment", "commandments", "statute", "word", "instruction", "precepts", "truth"],
        "seeds": ["DEU.6.4", "JOS.1.8", "PSA.19.7", "PSA.119.105", "MAT.5.17", "2TI.3.16"],
    },
    "faith_trust": {
        "title": "Faith & Trust",
        "keywords": ["faith", "believe", "believed", "trust", "confidence", "faithful", "faithfulness", "emunah"],
        "seeds": ["GEN.15.6", "PRO.3.5", "HAB.2.4", "ROM.1.17", "HEB.11.1", "JAS.2.17"],
    },
    "grace_mercy": {
        "title": "Grace & Mercy",
        "keywords": ["grace", "mercy", "merciful", "compassion", "chesed", "lovingkindness", "favor", "pardon", "forgive", "forgiveness"],
        "seeds": ["EXO.34.6", "PSA.103.8", "LAM.3.22", "ROM.5.8", "EPH.2.4", "1JN.1.9"],
    },
    "repentance_return": {
        "title": "Repentance & Return",
        "keywords": ["repent", "repentance", "return", "turn", "teshuvah", "confess", "confession", "contrite", "humble"],
        "seeds": ["DEU.30.1", "2CH.7.14", "PSA.51.17", "ISA.55.6", "ACT.3.19", "2PE.3.9"],
    },
    "prayer_intercession": {
        "title": "Prayer & Intercession",
        "keywords": ["pray", "prayer", "supplication", "cry", "ask", "seek", "knock", "intercede", "petition"],
        "seeds": ["1KI.8.28", "PSA.145.18", "DAN.6.10", "MAT.6.9", "PHP.4.6", "JAS.5.16"],
    },
    "spirit_ruach": {
        "title": "Spirit / Ruach",
        "keywords": ["spirit", "ruach", "breath", "wind", "anoint", "anointed", "helper", "comforter", "seal"],
        "seeds": ["GEN.1.2", "EZK.36.26", "JOL.2.28", "JHN.14.16", "ACT.2.4", "GAL.5.22"],
    },
    "kingdom_reign": {
        "title": "Kingdom & Kingship",
        "keywords": ["kingdom", "king", "kings", "reign", "throne", "ruler", "dominion", "sovereign", "crown", "malchut"],
        "seeds": ["2SA.7.12", "PSA.103.19", "DAN.2.44", "MAT.6.33", "ROM.14.17", "REV.11.15"],
    },
    "messiah_prophecy": {
        "title": "Messiah & Prophecies",
        "keywords": ["messiah", "mashiach", "christ", "anointed", "prophet", "servant", "branch", "cornerstone", "seed"],
        "seeds": ["GEN.3.15", "DEU.18.15", "ISA.9.6", "ISA.53.5", "MIC.5.2", "ZEC.9.9"],
    },
    "resurrection_eternal_life": {
        "title": "Resurrection & Eternal Life",
        "keywords": ["resurrection", "risen", "rise", "raised", "life", "eternal", "everlasting", "immortal", "grave", "death"],
        "seeds": ["JOB.19.25", "ISA.25.8", "DAN.12.2", "JHN.11.25", "1CO.15.20", "1TH.4.16"],
    },
    "creation_beginning": {
        "title": "Creation & New Creation",
        "keywords": ["create", "created", "creation", "maker", "creator", "beginning", "formed", "heavens", "earth"],
        "seeds": ["GEN.1.1", "PSA.19.1", "JHN.1.1", "2CO.5.17", "COL.1.16", "REV.21.1"],
    },
    "temple_presence": {
        "title": "Tabernacle, Temple & Presence",
        "keywords": ["temple", "tabernacle", "sanctuary", "dwelling", "presence", "glory", "shekinah", "altar", "ark"],
        "seeds": ["EXO.25.8", "EXO.40.34", "1KI.8.10", "JHN.1.14", "1CO.3.16", "REV.21.3"],
    },
    "judgment_justice": {
        "title": "Judgment, Justice & Righteousness",
        "keywords": ["judgment", "judge", "justice", "righteous", "righteousness", "wrath", "equity", "mishpat", "tzedakah"],
        "seeds": ["GEN.18.25", "PSA.89.14", "AMO.5.24", "MIC.6.8", "ROM.3.21", "REV.20.11"],
    },
    "remnant_election": {
        "title": "Remnant, Calling & Election",
        "keywords": ["remnant", "chosen", "elect", "election", "called", "calling", "appointed", "heir", "heirs"],
        "seeds": ["DEU.7.6", "ISA.10.20", "ROM.8.28", "ROM.11.5", "EPH.1.4", "1PE.2.9"],
    },
    "light_darkness": {
        "title": "Light & Darkness",
        "keywords": ["light", "dark", "darkness", "lamp", "lantern", "shine", "day", "night"],
        "seeds": ["GEN.1.3", "ISA.9.2", "ISA.60.1", "MAT.5.14", "JHN.8.12", "1JN.1.5"],
    },
    "watchfulness_return": {
        "title": "Second Coming & Watchfulness",
        "keywords": ["coming", "return", "watch", "awake", "ready", "bridegroom", "trumpet", "appearing", "hope"],
        "seeds": ["DAN.7.13", "MAT.24.42", "MAT.25.1", "ACT.1.11", "TIT.2.13", "REV.1.7"],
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
        visited[seed] = 10_000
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
