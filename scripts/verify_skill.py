#!/usr/bin/env python3
"""Verify the IBCS skill package against the design spec."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SKILL = ROOT / ".opencode" / "skills" / "ibcs-standards"
SKILL = DEFAULT_SKILL
SPEC = ROOT / "docs" / "superpowers" / "specs" / "2026-10-20-ibcs-standards-skill-design.md"

SKILL_CANDIDATES = [
    ROOT / ".opencode" / "skills" / "ibcs-standards",
    ROOT / ".claude" / "skills" / "ibcs-standards",
    ROOT / ".agents" / "skills" / "ibcs-standards",
    ROOT / "skills" / "ibcs-standards",
]


def rule_files(skill: Path) -> dict[str, Path]:
    return {
        "SI": skill / "references" / "rules" / "si-simplify.md",
        "UN": skill / "references" / "rules" / "un-unify.md",
        "CH": skill / "references" / "rules" / "ch-check.md",
        "SA": skill / "references" / "rules" / "sa-say.md",
        "ST": skill / "references" / "rules" / "st-structure.md",
        "EX": skill / "references" / "rules" / "ex-express.md",
        "CO": skill / "references" / "rules" / "co-condense.md",
    }


def discover_skill(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_absolute():
            path = (Path.cwd() / path).resolve()
        return path
    for candidate in SKILL_CANDIDATES:
        if (candidate / "SKILL.md").exists():
            return candidate
    return DEFAULT_SKILL


REQUIRED_FIELDS = [
    "**Requirement.**",
    "**Why.**",
    "**Apply.**",
    "**Exceptions / limits.**",
    "**Audit.**",
    "**See also.**",
    "**Source.**",
]
REQUIRED_FILES = [
    "references/framework.md",
    "references/composition-playbook.md",
    "references/worked-examples.md",
    "references/audit-checklist.md",
    "references/source-and-license.md",
    "assets/page-spec-template.md",
    "LICENSE",
]
CHART_NAMES = [
    "single column", "stacked column", "grouped column", "horizontal pin",
    "growth waterfall", "variance waterfall", "line chart",
    "single bar", "stacked bar", "grouped bar", "vertical pin",
    "calculation waterfall", "remainder bar", "scattergram", "bubble chart",
]
TABLE_TYPES = ["Time series table", "Variance table", "Cross table", "Combined table"]
SEMANTIC_TERMS = [
    "solid dark", "solid light", "outlined", "hatched", "ΔPL", "ΔPY",
    "ΔPL%", "ΔPY%", "percentage point", "green", "red", "blue",
    "scale band", "outlier", "trend arrow", "annotation reference",
]
GLOSSARY_REQUIRED = {
    "actual": "actual scenario",
    "previous year": "previous year scenario",
    "plan": "plan scenario",
    "budget": "budget scenario",
    "forecast": "forecast scenario",
    "measure": "measure",
    "scenario": "scenario",
    "period": "period",
    "structure dimension": "structure dimension",
    "notation": "notation",
    "MECE": "mece",
    "YTD": "ytd",
    "YTG": "ytg",
    "MAT": "mat",
    "MAA": "maa",
    "CAGR": "cagr",
}
EX_2_1_COPIES = {
    "SKILL.md": ["do not assume a general exception"],
    "references/rules/ex-express.md": [
        "general recommendation, not a hard limit",
        "general recommendation to prefer bars still applies",
        "two or three as a general recommendation",
    ],
    "references/rules/ch-check.md": [
        "an example of a useful pie application"
    ],
    "references/audit-checklist.md": [
        "two or three as a general recommendation, not a hard limit"
    ],
    "references/composition-playbook.md": [
        "two or three values as a general recommendation"
    ],
    "references/glossary.md": ["two or three values as a general recommendation"],
}
EX_2_1_FORBIDDEN = [
    "at most two or three",
    "must not be generalized",
    "may be retained only",
    "Each has a narrow exception",
    "exception to EX 2.1",
    "a narrow exception",
]
TOOL_GUIDES = ["python.md", "powerbi.md", "excel.md", "html-js.md"]

PAGE_PATTERN = r"p\.\s*(\d+)(?:\s*[–-]\s*(\d+))?"
# Source PDF chapter page ranges (inclusive), keyed by rule-ID prefix.
CHAPTER_PAGES = {
    "SI": (16, 23),
    "UN": (24, 67),
    "CH": (68, 75),
    "SA": (78, 86),
    "ST": (87, 95),
    "EX": (96, 142),
    "CO": (143, 156),
}
PIN_PHRASE = "green/red/blue by impact (UN 4.1, p. 54)"
FENCED_BLOCK = re.compile(
    r"^[ \t]*(?P<fence>`{3,}|~{3,})[^\n]*\n.*?"
    r"(?:^[ \t]*(?P=fence)[ \t]*$|\Z)",
    re.M | re.S,
)

failures: list[str] = []
notes: list[str] = []


def fail(message: str) -> None:
    failures.append(message)


def missing(path: Path, allow_missing: bool) -> bool:
    if path.exists():
        return False
    target = notes if allow_missing else failures
    try:
        label = path.relative_to(ROOT)
    except ValueError:
        label = path
    target.append(f"MISSING: {label}")
    return True


def page_citation(text: str) -> str | None:
    match = re.search(PAGE_PATTERN, text)
    if not match:
        return None
    if match.group(2):
        return f"p. {match.group(1)}-{match.group(2)}"
    return f"p. {match.group(1)}"


PAGE_RANGE = r"\d+(?:\s*[–—-]\s*\d+)?"
PAGE_LIST = re.compile(
    rf"\bpp?\.\s*({PAGE_RANGE}(?:\s*(?:,|and|&)\s*{PAGE_RANGE})*)"
)


def page_spans(text: str) -> list[tuple[int, int]]:
    """Every page or page range cited after "p." or "pp." in text."""
    spans = []
    for group in PAGE_LIST.finditer(text):
        for start, end in re.findall(r"(\d+)(?:\s*[–—-]\s*(\d+))?", group.group(1)):
            spans.append((int(start), int(end) if end else int(start)))
    return spans


def check_page_range(label: str, text: str, prefix: str) -> None:
    low, high = CHAPTER_PAGES[prefix]
    for start, end in page_spans(text):
        page = f"p. {start}" if start == end else f"p. {start}-{end}"
        if start > end:
            fail(f"{label} {page} is reversed: start {start} is after end {end}")
        elif start < low or end > high:
            fail(
                f"{label} {page} is outside {prefix} chapter pages "
                f"{low}-{high}"
            )


def strip_fenced_blocks(text: str) -> str:
    return FENCED_BLOCK.sub("", text)


def is_path_reference(reference: str, package_names: set[str]) -> bool:
    """Return True for backticked tokens that point at a package file.

    Tokens with a slash, bare names of files in the package, and bare
    lowercase kebab-case ``.md`` names (the package's naming style, so typos
    still fail) are path references. Other bare names such as ``config.json``
    or ``README.md`` are example filenames in prose and are not checked.
    """
    if not reference or not reference.endswith((".md", ".json")):
        return False
    if re.search(r"[\s*?<>|]", reference):
        return False
    if "/" in reference:
        return True
    if reference in package_names:
        return True
    return re.fullmatch(r"[a-z0-9][a-z0-9-]*\.md", reference) is not None


def ex_2_1_scope(relative: str, text: str) -> list[str]:
    """Return the text units where EX 2.1 hard wording is checked.

    In ``ex-express.md`` this is the whole EX 2.1 section. Everywhere, it also
    includes each line that mentions pie or ring charts or EX 2.1. Other rules
    (for example EX 2.2 gauges) may use words such as "a narrow exception".
    """
    units = [
        line
        for line in text.splitlines()
        if re.search(r"\b(?:pie|pies|ring)\b|EX 2\.1\b", line, re.I)
    ]
    if relative == "references/rules/ex-express.md":
        section = re.search(
            r"^### EX 2\.1 — .*?(?=^##+ |\Z)", text, re.M | re.S
        )
        if section:
            units.append(section.group(0))
        else:
            units.append(text)
    return units


def is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def glossary_headword_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for match in re.finditer(r"^\*\*([^*]+?)\.\*\*", text, re.M):
        headword = match.group(1).strip()
        keys.add(headword.lower())
        keys.add(re.split(r"\s+\(", headword, maxsplit=1)[0].strip().lower())
        for alias in re.findall(r"\(([^)]*)\)", headword):
            for part in re.split(r"[,/]", alias):
                part = part.strip()
                if part:
                    keys.add(part.lower())
    return keys


def report() -> int:
    for note in notes:
        print(f"NOTE: {note}")
    if failures:
        print("\nFAILURES:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("\nPASS: skill package meets structural checks.")
    return 0


def main() -> int:
    global SKILL

    parser = argparse.ArgumentParser()
    parser.add_argument("--allow-missing", action="store_true")
    parser.add_argument(
        "--skill-dir",
        help="Path to the skill directory; auto-detects .opencode, .claude, .agents, or skills/",
    )
    parser.add_argument(
        "--spec",
        help=f"Path to the design spec (default: {SPEC.relative_to(ROOT).as_posix()})",
    )
    args = parser.parse_args()
    SKILL = discover_skill(args.skill_dir)
    spec_path = SPEC
    if args.spec:
        spec_path = Path(args.spec).expanduser()
        if not spec_path.is_absolute():
            spec_path = (Path.cwd() / spec_path).resolve()

    if not spec_path.exists():
        fail(f"missing spec: {spec_path}")
        expected: dict[str, str] = {}
    else:
        spec = spec_path.read_text(encoding="utf-8")
        start = re.search(r"^## Appendix A\b.*$", spec, re.M)
        end = re.search(r"^## Appendix B\b", spec, re.M)
        if start is None or end is None or end.start() < start.end():
            missing_heading = "Appendix A" if start is None else "Appendix B"
            fail(
                f"spec {spec_path} is missing the '## {missing_heading}' "
                "heading (or Appendix B does not follow Appendix A)"
            )
            return report()
        appendix = spec[start.end():end.start()]
        inventory = re.findall(r"^- ((?:SI|UN|CH|SA|ST|EX|CO) \d+\.\d+) (.+)$", appendix, re.M)
        expected = dict(inventory)
        if len(expected) != 105:
            fail(f"spec inventory has {len(expected)} sub-rules, expected 105")

    seen: dict[str, str] = {}
    seen_titles: dict[str, str] = {}
    rule_pages: dict[str, str | None] = {}
    see_also_targets: list[tuple[str, str, str]] = []
    overview_total = 0
    for prefix, path in rule_files(SKILL).items():
        if missing(path, args.allow_missing):
            continue
        text = path.read_text(encoding="utf-8")
        headings = re.findall(rf"^### ({prefix} \d+\.\d+) — (.+)$", text, re.M)
        ids = [rule_id for rule_id, _ in headings]
        if len(ids) != len(set(ids)):
            fail(f"{path.name}: duplicate rule IDs")
        for rule_id, title in headings:
            if rule_id in seen:
                fail(f"{rule_id} appears in both {seen[rule_id]} and {path.name}")
            seen[rule_id] = path.name
            seen_titles[rule_id] = title.strip()

        overviews = re.findall(r"^## (\S+) (\d+) — ", text, re.M)
        prefixes = [story for story, _ in overviews]
        numbers = [int(number) for _, number in overviews]
        overview_total += len(overviews)
        if prefixes != [prefix] * 5 or numbers != [1, 2, 3, 4, 5]:
            fail(f"{path.name}: expected overviews 1-5, found {numbers}")

        for block in re.split(r"(?=^### )", text, flags=re.M):
            match = re.match(rf"^### ({prefix} \d+\.\d+) — ", block)
            if not match:
                continue
            rule_id = match.group(1)
            for field in REQUIRED_FIELDS:
                if field not in block:
                    fail(f"{rule_id} missing {field}")

            source = re.search(r"^[ \t]*\*\*Source\.\*\*[ \t]*(.*)$", block, re.M)
            source_value = source.group(1).strip() if source else ""
            page = page_citation(source_value)
            if page is None:
                fail(
                    f"{rule_id} source page missing numeric citation: "
                    f"{source_value!r}"
                )
            else:
                check_page_range(f"{rule_id} source", source_value, prefix)
            rule_pages[rule_id] = page

            if rule_id in {"CH 5.1", "CH 5.2"}:
                exceptions = re.search(r"^\*\*Exceptions / limits\.\*\*\s*(.+)$", block, re.M)
                if not exceptions or exceptions.group(1).strip() != "None stated in v2.0.":
                    fail(
                        f"{rule_id} exceptions must be exactly "
                        "'None stated in v2.0'"
                    )

            see_also = re.search(
                r"^[ \t]*\*\*See also\.\*\*[ \t]*(.*)$", block, re.M
            )
            see_also_value = see_also.group(1).strip() if see_also else ""
            if not see_also_value:
                fail(f"{rule_id} see also field is empty")
            else:
                for target in re.findall(
                    r"\b(?:SI|UN|CH|SA|ST|EX|CO) \d+\.\d+\b",
                    see_also_value,
                ):
                    see_also_targets.append((rule_id, target, path.name))
        notes.append(f"{path.name}: {len(ids)} sub-rules")

    if not args.allow_missing:
        if overview_total != 35:
            fail(f"rule files have {overview_total} top-level overviews, expected 35")
        for rule_id, title in seen_titles.items():
            if rule_id in expected and title != expected[rule_id]:
                fail(
                    f"{rule_id} title {title!r} does not match spec inventory "
                    f"{expected[rule_id]!r}"
                )
        for rule_id, target, _ in see_also_targets:
            if target not in seen:
                fail(f"{rule_id} see also target not found: {target}")
        for rule_id in sorted(set(expected) - set(seen)):
            fail(f"rule files missing ID: {rule_id}")
        for rule_id in sorted(set(seen) - set(expected)):
            fail(f"rule files have extra ID: {rule_id}")

    completeness = SKILL / "references" / "completeness-map.md"
    if not missing(completeness, args.allow_missing):
        text = completeness.read_text(encoding="utf-8")
        rows = re.findall(
            r"^\| ((?:SI|UN|CH|SA|ST|EX|CO) \d+\.\d+) \| ([^|]+?) \| "
            r"([^|]+?) \| ([^|]+?) \|",
            text,
            re.M,
        )
        mapped = {row[0] for row in rows}
        if not args.allow_missing:
            if len(mapped) != 105:
                fail(f"completeness map has {len(mapped)} IDs, expected 105")
            if mapped != set(expected):
                fail(
                    "completeness map mismatch: "
                    f"missing {sorted(set(expected) - mapped)}, "
                    f"extra {sorted(mapped - set(expected))}"
                )
            for rule_id, title, _, source in rows:
                title = title.strip()
                page = page_citation(source)
                if page is not None:
                    check_page_range(
                        f"{rule_id} completeness map source",
                        source,
                        rule_id.split()[0],
                    )
                elif rule_id not in rule_pages:
                    fail(
                        f"{rule_id} completeness map source page missing "
                        f"numeric citation: {source.strip()!r}"
                    )
                if rule_id in expected and title != expected[rule_id]:
                    fail(
                        f"{rule_id} completeness map title {title!r} does not "
                        f"match spec inventory {expected[rule_id]!r}"
                    )
                if rule_id in seen_titles and title != seen_titles[rule_id]:
                    fail(
                        f"{rule_id} completeness map title {title!r} does not "
                        f"match rule heading {seen_titles[rule_id]!r}"
                    )
                if rule_id in rule_pages:
                    expected_page = rule_pages[rule_id]
                    if expected_page is None:
                        fail(
                            f"{rule_id} completeness map source page cannot be "
                            "compared: rule source page is invalid"
                        )
                    elif page is None:
                        fail(
                            f"{rule_id} completeness map source page missing "
                            f"numeric citation: {source.strip()!r}"
                        )
                    elif page != expected_page:
                        fail(
                            f"{rule_id} completeness map source page {page} does "
                            f"not match rule source {expected_page}"
                        )

    skill_md = SKILL / "SKILL.md"
    if not missing(skill_md, args.allow_missing) and not args.allow_missing:
        text = skill_md.read_text(encoding="utf-8")
        frontmatter = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        if not frontmatter:
            fail("SKILL.md missing YAML frontmatter")
        else:
            front = frontmatter.group(1)
            name_match = re.search(r"^name:\s*(\S+)\s*$", front, re.M)
            if not name_match:
                fail("SKILL.md frontmatter missing name")
            elif name_match.group(1) != SKILL.name:
                fail(
                    f"SKILL.md frontmatter name {name_match.group(1)!r} "
                    f"does not match folder {SKILL.name!r}"
                )
            if not re.search(r"^description:\s*\S", front, re.M):
                fail("SKILL.md frontmatter missing description")
        line_count = len(text.splitlines())
        if line_count >= 500:
            fail(f"SKILL.md has {line_count} lines, expected <500")
        for phrase in ["closed-book", "Create workflow", "Review workflow", "Reference router", "Output contract"]:
            if phrase.lower() not in text.lower():
                fail(f"SKILL.md missing phrase: {phrase}")
        for rel in re.findall(r"`(references/[A-Za-z0-9_./-]+\.md)`", text):
            if not (SKILL / rel).exists():
                fail(f"SKILL.md router target missing: {rel}")

    if SKILL.exists():
        package_names = {path.name for path in SKILL.rglob("*") if path.is_file()}
        for markdown in sorted(SKILL.rglob("*.md")):
            text = strip_fenced_blocks(markdown.read_text(encoding="utf-8"))
            for reference in re.findall(r"`([^`\n]+)`", text):
                reference = reference.strip()
                if reference.startswith(("http://", "https://", "scripts/")):
                    continue
                if "://" in reference:
                    continue
                reference = reference.split("#", 1)[0]
                if not is_path_reference(reference, package_names):
                    continue
                # Every path is relative to the file that contains it.
                target = markdown.parent / reference
                if not target.exists():
                    message = (
                        f"{markdown.relative_to(SKILL).as_posix()}: "
                        f"unresolved Markdown reference: {reference} "
                        "(paths are relative to the containing file)"
                    )
                    if args.allow_missing:
                        notes.append(message)
                    else:
                        fail(message)

    catalog = SKILL / "references" / "chart-and-table-catalog.md"
    if not missing(catalog, args.allow_missing):
        text = catalog.read_text(encoding="utf-8")
        lower = text.lower()
        for name in CHART_NAMES + [name.lower() for name in TABLE_TYPES]:
            if name not in lower:
                fail(f"chart catalog missing: {name}")

        chart_text = text.split("## 5.", 1)[0]
        chart_sections: list[tuple[str, str]] = []
        for part in re.split(r"(?=^### )", chart_text, flags=re.M):
            heading = re.match(r"^### (.+)$", part, re.M)
            if heading:
                chart_sections.append((heading.group(1).strip(), part))
        if len(chart_sections) != 19:
            fail(
                f"chart catalog has {len(chart_sections)} detailed chart "
                "sections, expected 19"
            )
        for name, block in chart_sections:
            source = re.search(
                r"^\s*(?:- )?\*\*Source[:.]\*\*\s*(.+)$", block, re.M
            )
            if not source or not re.search(
                r"EX 1\.1,\s*p\.\s*\d+", source.group(1)
            ):
                fail(f"chart catalog section {name!r} missing EX 1.1 page citation")

        if "### Table types" in text:
            table_block = text.split("### Table types", 1)[1].split(
                "### Column types", 1
            )[0]
        else:
            table_block = ""
        for name in TABLE_TYPES:
            rows = [
                line
                for line in table_block.splitlines()
                if re.match(rf"^\| \*\*{re.escape(name)}\*\* \|", line)
            ]
            if not rows:
                fail(f"table taxonomy missing type: {name}")
                continue
            if len(rows) != 1:
                fail(
                    f"table taxonomy must list {name} exactly once, "
                    f"found {len(rows)}"
                )
            for row in rows:
                if not re.search(r"EX 1\.2,\s*p\.\s*\d+", row):
                    fail(f"table type {name!r} missing EX 1.2 page citation")

        for pin_name in ("Horizontal pin", "Vertical pin"):
            pin = re.search(
                rf"^### {re.escape(pin_name)}\s*$(.*?)(?=^### |\Z)",
                text,
                re.M | re.S,
            )
            if not pin:
                fail(f"chart catalog missing {pin_name} section")
                continue
            anatomy = re.search(
                r"^\s*- \*\*Anatomy:\*\*\s*(.+)$", pin.group(1), re.M
            )
            if not anatomy or PIN_PHRASE not in anatomy.group(1):
                fail(f"chart catalog {pin_name} missing {PIN_PHRASE!r}")

    semantic = SKILL / "references" / "semantic-notation.md"
    if not missing(semantic, args.allow_missing):
        text = semantic.read_text(encoding="utf-8").lower()
        for term in SEMANTIC_TERMS:
            if term.lower() not in text:
                fail(f"semantic notation missing: {term}")

    for guide in TOOL_GUIDES:
        path = SKILL / "references" / "implementation" / guide
        if missing(path, args.allow_missing):
            continue
        text = path.read_text(encoding="utf-8").lower()
        for phrase in ["limitations", "ibcs"]:
            if phrase not in text:
                fail(f"{guide} missing: {phrase}")

    tokens = SKILL / "assets" / "starter-tokens.json"
    if not missing(tokens, args.allow_missing):
        try:
            data = json.loads(tokens.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            fail(f"starter-tokens.json invalid JSON: {exc}")
        else:
            if not isinstance(data, dict):
                fail("starter-tokens.json root must be an object")
                data = {}
            scenario = data.get("scenario", {})
            forecast = scenario.get("forecast", {}) if isinstance(scenario, dict) else {}
            pattern = forecast.get("pattern") if isinstance(forecast, dict) else None
            fill = forecast.get("fill") if isinstance(forecast, dict) else None
            hatch = data.get("hatch")
            if pattern != "hatch" or not isinstance(hatch, dict):
                fail(
                    "starter-tokens.json: scenario.forecast.pattern must "
                    "reference the hatch object"
                )
            if fill != "none":
                fail(
                    "starter-tokens.json: scenario.forecast.fill must be "
                    "'none' so forecast stays outlined plus hatched"
                )
            if isinstance(hatch, dict):
                for field in ("angle", "spacing", "width", "color", "background"):
                    if field not in hatch:
                        fail(f"starter-tokens.json: hatch missing field: {field}")
                if "angle" in hatch and not is_number(hatch["angle"]):
                    fail(
                        "starter-tokens.json: hatch angle must be a "
                        "non-boolean number"
                    )
                for field in ("spacing", "width"):
                    if field in hatch and (
                        not is_number(hatch[field]) or hatch[field] <= 0
                    ):
                        fail(
                            f"starter-tokens.json: hatch {field} must be a "
                            "positive number"
                        )
                for field in ("color", "background"):
                    value = hatch.get(field)
                    if field in hatch and (
                        not isinstance(value, str)
                        or re.fullmatch(r"#[0-9A-Fa-f]{6}", value) is None
                    ):
                        fail(
                            f"starter-tokens.json: hatch {field} must be a "
                            "#RRGGBB string"
                        )
                units = hatch.get("units")
                if (
                    not isinstance(units, dict)
                    or units.get("angle") != "deg"
                    or units.get("spacing") != "px"
                    or units.get("width") != "px"
                ):
                    fail(
                        "starter-tokens.json: hatch units must define "
                        "angle=deg, spacing=px, width=px"
                    )
                non_normative = hatch.get("nonNormative")
                expected_non_normative = {
                    "angle",
                    "spacing",
                    "width",
                    "background",
                }
                if (
                    not isinstance(non_normative, list)
                    or set(non_normative) != expected_non_normative
                ):
                    fail(
                        "starter-tokens.json: hatch nonNormative must list "
                        "angle, spacing, width, and background"
                    )
                source_fixed = hatch.get("sourceFixed")
                if not isinstance(source_fixed, list) or set(source_fixed) != {"color"}:
                    fail(
                        "starter-tokens.json: hatch sourceFixed must contain "
                        "color only"
                    )
                # UN 3.2, p. 45: the dark stripes take the measured-data color.
                actual = scenario.get("actual", {}) if isinstance(scenario, dict) else {}
                actual_fill = actual.get("fill") if isinstance(actual, dict) else None
                hatch_color = hatch.get("color")
                if (
                    not isinstance(actual_fill, str)
                    or not isinstance(hatch_color, str)
                    or hatch_color.upper() != actual_fill.upper()
                ):
                    fail(
                        "starter-tokens.json: hatch color must equal "
                        "scenario.actual.fill (stripe color = measured-data "
                        "color, UN 3.2, p. 45)"
                    )

    glossary = SKILL / "references" / "glossary.md"
    if not missing(glossary, args.allow_missing):
        text = glossary.read_text(encoding="utf-8")
        headwords = glossary_headword_keys(text)
        for term, headword in GLOSSARY_REQUIRED.items():
            if headword not in headwords:
                fail(f"glossary missing headword: {term}")

    for relative, required_phrases in EX_2_1_COPIES.items():
        path = SKILL / relative
        if missing(path, args.allow_missing):
            continue
        text = path.read_text(encoding="utf-8")
        lower = text.lower()
        scope = "\n".join(ex_2_1_scope(relative, text)).lower()
        for phrase in EX_2_1_FORBIDDEN:
            if phrase.lower() in scope:
                fail(f"{relative}: EX 2.1 hard/exclusive wording: {phrase!r}")
        for required in required_phrases:
            if required.lower() not in lower:
                fail(
                    f"{relative}: missing general-recommendation wording: "
                    f"{required!r}"
                )

    for rel in REQUIRED_FILES:
        missing(SKILL / rel, args.allow_missing)

    return report()


if __name__ == "__main__":
    sys.exit(main())
