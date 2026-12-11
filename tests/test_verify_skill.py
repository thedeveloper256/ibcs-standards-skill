"""Mutation tests for scripts/verify_skill.py.

The verifier keeps module-level state and exposes main(), so every test invokes
it as a subprocess against a throwaway copy of the skill package.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify_skill.py"
PACKAGE = ROOT / ".opencode" / "skills" / "ibcs-standards"
SPEC = ROOT / "docs" / "superpowers" / "specs" / "2026-10-20-ibcs-standards-skill-design.md"


def run_verifier(
    skill_dir: Path, *extra: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VERIFIER), "--skill-dir", str(skill_dir), *extra],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class VerifierTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._temp.cleanup)
        self.skill = Path(self._temp.name) / "ibcs-standards"
        shutil.copytree(PACKAGE, self.skill)

    def read(self, relative: str) -> str:
        return (self.skill / relative).read_text(encoding="utf-8")

    def write(self, relative: str, text: str) -> None:
        (self.skill / relative).write_text(text, encoding="utf-8")

    def replace(self, relative: str, old: str, new: str, count: int = 1) -> None:
        text = self.read(relative)
        self.assertIn(old, text)
        self.write(relative, text.replace(old, new, count))

    def replace_in_section(self, relative: str, heading: str, old: str, new: str) -> None:
        text = self.read(relative)
        pattern = rf"(^### {re.escape(heading)}\s*$)(.*?)(?=^### |\Z)"

        def replace_body(match: re.Match[str]) -> str:
            body = match.group(2)
            self.assertIn(old, body)
            return match.group(1) + body.replace(old, new, 1)

        mutated, count = re.subn(pattern, replace_body, text, count=1, flags=re.M | re.S)
        self.assertEqual(count, 1, msg=f"section {heading!r} not found in {relative}")
        self.write(relative, mutated)

    def remove_line(self, relative: str, needle: str) -> None:
        text = self.read(relative)
        lines = text.splitlines(keepends=True)
        kept = [line for line in lines if needle not in line]
        self.assertEqual(len(kept), len(lines) - 1, msg=f"expected one line with {needle!r}")
        self.write(relative, "".join(kept))

    def assert_failure(self, diagnostic: str, *extra: str) -> None:
        result = run_verifier(self.skill)
        output = result.stdout + result.stderr
        self.assertEqual(
            result.returncode,
            1,
            msg=f"expected exit 1 with {diagnostic!r}\n{output}",
        )
        for message in (diagnostic,) + extra:
            self.assertIn(message, output)

    def assert_success(self) -> None:
        result = run_verifier(self.skill)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, msg=f"expected exit 0\n{output}")
        self.assertIn("PASS", result.stdout)


class CurrentPackageTests(unittest.TestCase):
    def test_current_package_passes(self) -> None:
        result = run_verifier(PACKAGE)
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, msg=output)
        self.assertIn("PASS", result.stdout)


class RuleEntryTests(VerifierTest):
    def test_missing_see_also_field_fails(self) -> None:
        self.remove_line("references/rules/si-simplify.md", "**See also.** SI 1.2, SI 2.1.")
        self.assert_failure("SI 1.1 missing **See also.**")

    def test_empty_see_also_value_fails(self) -> None:
        self.replace(
            "references/rules/si-simplify.md",
            "**See also.** SI 1.2, SI 2.1.",
            "**See also.**",
        )
        self.assert_failure("SI 1.1 see also field is empty")

    def test_empty_source_page_fails(self) -> None:
        self.replace("references/rules/si-simplify.md", "**Source.** p. 16.", "**Source.**")
        self.assert_failure(
            "SI 1.1 source page",
            "SI 1.1 completeness map source page",
        )

    def test_nonnumeric_source_page_fails(self) -> None:
        self.replace(
            "references/rules/si-simplify.md",
            "**Source.** p. 16.",
            "**Source.** page sixteen.",
        )
        self.assert_failure("SI 1.1 source page")

    def test_missing_top_level_overview_fails(self) -> None:
        self.remove_line("references/rules/si-simplify.md", "## SI 3 — Replace with cleaner layout")
        self.assert_failure("expected overviews 1-5")

    def test_changed_rule_title_fails(self) -> None:
        self.replace(
            "references/rules/si-simplify.md",
            "### SI 1.1 — Avoid cluttered layouts",
            "### SI 1.1 — Avoid messy layouts",
        )
        self.assert_failure("SI 1.1 title")

    def test_unknown_see_also_target_fails(self) -> None:
        self.replace(
            "references/rules/si-simplify.md",
            "**See also.** SI 1.2, SI 2.1.",
            "**See also.** SI 1.2, SI 9.9.",
        )
        self.assert_failure("SI 9.9")

    def test_indented_nonnumeric_source_page_fails(self) -> None:
        self.replace(
            "references/rules/si-simplify.md",
            "**Source.** p. 16.",
            "    **Source.** page sixteen.",
        )
        self.assert_failure("SI 1.1 source page")

    def test_indented_unknown_see_also_target_fails(self) -> None:
        self.replace(
            "references/rules/si-simplify.md",
            "**See also.** SI 1.2, SI 2.1.",
            "    **See also.** SI 1.2, SI 9.9.",
        )
        self.assert_failure("SI 9.9")

    def test_ch_exception_mutations_fail(self) -> None:
        original = self.read("references/rules/ch-check.md")
        cases = [
            ("CH 5.1", "CH 5.1 — Show the impact of inflation"),
            ("CH 5.2", "CH 5.2 — Show the currency impact"),
        ]
        for rule_id, heading in cases:
            with self.subTest(rule=rule_id):
                self.write("references/rules/ch-check.md", original)
                self.replace_in_section(
                    "references/rules/ch-check.md",
                    heading,
                    "**Exceptions / limits.** None stated in v2.0.",
                    "**Exceptions / limits.** None stated in v2.0, except for special cases.",
                )
                self.assert_failure(f"{rule_id} exceptions")


class CompletenessMapTests(VerifierTest):
    def test_changed_completeness_title_fails(self) -> None:
        self.replace(
            "references/completeness-map.md",
            "| SI 1.1 | Avoid cluttered layouts |",
            "| SI 1.1 | Avoid messy layouts |",
        )
        self.assert_failure("SI 1.1 completeness map title")

    def test_changed_completeness_source_page_fails(self) -> None:
        self.replace(
            "references/completeness-map.md",
            "| SI 1.1 | Avoid cluttered layouts | rules/si-simplify.md | p. 16. |",
            "| SI 1.1 | Avoid cluttered layouts | rules/si-simplify.md | p. 99. |",
        )
        self.assert_failure("SI 1.1 completeness map source page")


class PageRangeTests(VerifierTest):
    SI_RULE = "references/rules/si-simplify.md"
    SI_MAP = "references/completeness-map.md"
    SI_RULE_SOURCE = "**Source.** p. 16."
    SI_MAP_ROW = "| SI 1.1 | Avoid cluttered layouts | rules/si-simplify.md | p. 16. |"

    def set_si_1_1_page(self, page: str) -> None:
        self.replace(self.SI_RULE, self.SI_RULE_SOURCE, f"**Source.** {page}.")
        self.replace(
            self.SI_MAP,
            self.SI_MAP_ROW,
            f"| SI 1.1 | Avoid cluttered layouts | rules/si-simplify.md | {page}. |",
        )

    def test_page_outside_any_chapter_consistent_fails(self) -> None:
        self.set_si_1_1_page("p. 999")
        self.assert_failure("SI 1.1 source p. 999 is outside SI chapter pages 16-23")

    def test_page_in_other_chapter_consistent_fails(self) -> None:
        self.set_si_1_1_page("p. 70")
        self.assert_failure("SI 1.1 source p. 70 is outside SI chapter pages 16-23")

    def test_reversed_page_range_fails(self) -> None:
        self.set_si_1_1_page("p. 17–16")
        self.assert_failure("SI 1.1 source p. 17-16 is reversed")

    def test_later_page_in_list_is_checked(self) -> None:
        self.set_si_1_1_page("pp. 16, 999")
        self.assert_failure("SI 1.1 source p. 999 is outside SI chapter pages 16-23")

    def test_range_end_is_checked(self) -> None:
        self.set_si_1_1_page("p. 16—99")
        self.assert_failure("SI 1.1 source p. 16-99 is outside SI chapter pages 16-23")

    def test_completeness_map_page_outside_chapter_fails(self) -> None:
        self.replace(
            self.SI_MAP,
            self.SI_MAP_ROW,
            "| SI 1.1 | Avoid cluttered layouts | rules/si-simplify.md | p. 999. |",
        )
        self.assert_failure(
            "SI 1.1 completeness map source p. 999 is outside SI chapter pages 16-23"
        )


class SpecOptionTests(VerifierTest):
    def test_renamed_appendix_a_heading_exits_cleanly(self) -> None:
        spec = SPEC.read_text(encoding="utf-8")
        self.assertIn("## Appendix A", spec)
        spec_copy = Path(self._temp.name) / "spec.md"
        spec_copy.write_text(
            spec.replace("## Appendix A", "## Appendix Z", 1), encoding="utf-8"
        )
        result = run_verifier(self.skill, "--spec", str(spec_copy))
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 1, msg=output)
        self.assertNotIn("Traceback", output)
        self.assertIn("missing the '## Appendix A' heading", output)


class MarkdownReferenceTests(VerifierTest):
    def test_broken_relative_markdown_reference_fails(self) -> None:
        self.replace(
            "references/rules/un-unify.md",
            "`../semantic-notation.md`",
            "`../semantic-notaton.md`",
        )
        self.assert_failure("unresolved Markdown reference: ../semantic-notaton.md")

    def test_broken_skill_asset_reference_fails(self) -> None:
        self.replace(
            "SKILL.md",
            "`assets/starter-tokens.json`",
            "`assets/starter-tokenss.json`",
        )
        self.assert_failure("unresolved Markdown reference: assets/starter-tokenss.json")

    def test_broken_relative_asset_reference_fails(self) -> None:
        self.replace(
            "references/semantic-notation.md",
            "`../assets/starter-tokens.json`",
            "`../assets/starter-tokenss.json`",
        )
        self.assert_failure("unresolved Markdown reference: ../assets/starter-tokenss.json")

    def test_broken_md_fragment_reference_fails(self) -> None:
        self.replace(
            "references/glossary.md",
            "`framework.md`",
            "`missing-framework.md#overview`",
        )
        self.assert_failure("unresolved Markdown reference: missing-framework.md")

    def test_valid_anchored_reference_passes(self) -> None:
        self.replace(
            "references/glossary.md",
            "`framework.md`",
            "`framework.md#overview`",
        )
        self.assert_success()

    def test_fenced_code_reference_is_ignored(self) -> None:
        relative = "references/semantic-notation.md"
        snippet = "\n```text\nUse `config.json` as the example token.\n```\n"
        self.write(relative, self.read(relative) + snippet)
        self.assert_success()

    def test_root_relative_reference_from_rules_fails(self) -> None:
        self.replace(
            "references/rules/un-unify.md",
            "`../semantic-notation.md`",
            "`references/semantic-notation.md`",
        )
        self.assert_failure(
            "references/rules/un-unify.md: unresolved Markdown reference: "
            "references/semantic-notation.md"
        )

    def test_bare_package_name_in_wrong_directory_fails(self) -> None:
        self.replace(
            "references/rules/un-unify.md",
            "`../semantic-notation.md`",
            "`semantic-notation.md`",
        )
        self.assert_failure("unresolved Markdown reference: semantic-notation.md")

    def test_prose_example_filenames_are_not_links(self) -> None:
        relative = "references/implementation/python.md"
        self.write(
            relative,
            self.read(relative)
            + "\nKeep settings in `config.json` and notes in `README.md`.\n",
        )
        self.assert_success()

    def test_broken_reference_allowed_with_allow_missing(self) -> None:
        self.replace(
            "references/rules/un-unify.md",
            "`../semantic-notation.md`",
            "`../semantic-notaton.md`",
        )
        normal = run_verifier(self.skill)
        normal_output = normal.stdout + normal.stderr
        self.assertEqual(
            normal.returncode,
            1,
            msg=f"expected normal run to fail\n{normal_output}",
        )
        allowed = run_verifier(self.skill, "--allow-missing")
        allowed_output = allowed.stdout + allowed.stderr
        self.assertEqual(
            allowed.returncode,
            0,
            msg=f"expected --allow-missing run to pass\n{allowed_output}",
        )
        self.assertIn("unresolved Markdown reference", allowed_output)


class CatalogTests(VerifierTest):
    def test_all_chart_section_ex_1_1_citations_enforced(self) -> None:
        catalog = "references/chart-and-table-catalog.md"
        original = self.read(catalog)
        sections = re.findall(r"^### (.+)$", original.split("## 5.", 1)[0], re.M)
        self.assertEqual(len(sections), 19)
        for name in sections:
            with self.subTest(section=name):
                self.write(catalog, original)
                self.replace_in_section(
                    catalog,
                    name,
                    "**Source:** EX 1.1,",
                    "**Source:** EX 1.2,",
                )
                self.assert_failure(name)

    def test_chart_section_count_mutation_fails(self) -> None:
        self.remove_line(
            "references/chart-and-table-catalog.md",
            "### Other horizontal charts",
        )
        self.assert_failure("expected 19")

    def test_all_table_type_ex_1_2_citations_enforced(self) -> None:
        catalog = "references/chart-and-table-catalog.md"
        original = self.read(catalog)
        for name in ("Time series table", "Variance table", "Cross table", "Combined table"):
            with self.subTest(table=name):
                self.write(catalog, original)
                lines = self.read(catalog).splitlines(keepends=True)
                for index, line in enumerate(lines):
                    if line.startswith(f"| **{name}** |"):
                        self.assertIn("EX 1.2", line)
                        lines[index] = line.replace("EX 1.2", "EX 1.3", 1)
                        break
                else:
                    self.fail(f"table row not found: {name}")
                self.write(catalog, "".join(lines))
                self.assert_failure(name)

    def test_duplicate_bad_table_row_fails(self) -> None:
        catalog = "references/chart-and-table-catalog.md"
        text = self.read(catalog)
        lines = text.splitlines(keepends=True)
        for index, line in enumerate(lines):
            if line.startswith("| **Time series table** |"):
                lines.insert(index + 1, line.replace("EX 1.2", "EX 1.3", 1))
                break
        else:
            self.fail("time series table row not found")
        self.write(catalog, "".join(lines))
        self.assert_failure("Time series table")

    def test_horizontal_pin_neutral_blue_removed_fails(self) -> None:
        self.replace_in_section(
            "references/chart-and-table-catalog.md",
            "Horizontal pin",
            "green/red/blue by impact (UN 4.1, p. 54)",
            "green/red by impact (UN 4.1, p. 54)",
        )
        self.assert_failure("Horizontal pin")

    def test_vertical_pin_citation_removed_fails(self) -> None:
        self.replace_in_section(
            "references/chart-and-table-catalog.md",
            "Vertical pin",
            "green/red/blue by impact (UN 4.1, p. 54)",
            "green/red/blue by impact",
        )
        self.assert_failure("Vertical pin")


class GlossaryTests(VerifierTest):
    def test_glossary_uses_headwords_not_substrings(self) -> None:
        text = self.read("references/glossary.md")
        text, count = re.subn(
            r"^\*\*MAT \(moving annual total\)\.\*\*.*\n\n",
            "",
            text,
            count=1,
            flags=re.M,
        )
        self.assertEqual(count, 1)
        text += "\n**Format.** A layout convention.\n"
        self.write("references/glossary.md", text)
        self.assert_failure("glossary missing headword: MAT")

    def test_glossary_missing_cagr_fails(self) -> None:
        text = self.read("references/glossary.md")
        text, count = re.subn(r"^\*\*CAGR\.\*\*.*\n\n", "", text, count=1, flags=re.M)
        self.assertEqual(count, 1)
        self.write("references/glossary.md", text)
        self.assert_failure("glossary missing headword: CAGR")

    def test_glossary_missing_previous_year_scenario_fails(self) -> None:
        text = self.read("references/glossary.md")
        text, count = re.subn(
            r"^\*\*Previous year scenario \(PY\)\.\*\*.*\n\n",
            "",
            text,
            count=1,
            flags=re.M,
        )
        self.assertEqual(count, 1)
        self.write("references/glossary.md", text)
        self.assert_failure("glossary missing headword: previous year")

    def test_glossary_missing_budget_scenario_fails(self) -> None:
        text = self.read("references/glossary.md")
        text, count = re.subn(
            r"^\*\*Budget scenario \(BU\)\.\*\*.*\n\n",
            "",
            text,
            count=1,
            flags=re.M,
        )
        self.assertEqual(count, 1)
        self.write("references/glossary.md", text)
        self.assert_failure("glossary missing headword: budget")


class StarterTokenTests(VerifierTest):
    def load_tokens(self) -> dict:
        return json.loads(self.read("assets/starter-tokens.json"))

    def save_tokens(self, tokens: dict) -> None:
        self.write("assets/starter-tokens.json", json.dumps(tokens, indent=2) + "\n")

    def test_hatch_missing_required_field_fails(self) -> None:
        tokens = self.load_tokens()
        del tokens["hatch"]["spacing"]
        self.save_tokens(tokens)
        self.assert_failure("hatch missing field: spacing")

    def test_hatch_pattern_reference_broken_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["scenario"]["forecast"]["pattern"] = "dots"
        self.save_tokens(tokens)
        self.assert_failure("scenario.forecast.pattern")

    def test_forecast_fill_hatch_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["scenario"]["forecast"]["fill"] = "hatch"
        self.save_tokens(tokens)
        self.assert_failure("scenario.forecast.fill")

    def test_hatch_non_normative_missing_field_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["hatch"]["nonNormative"].remove("background")
        self.save_tokens(tokens)
        self.assert_failure("hatch nonNormative")

    def test_hatch_source_fixed_extra_field_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["hatch"]["sourceFixed"].append("background")
        self.save_tokens(tokens)
        self.assert_failure("hatch sourceFixed")

    def test_hatch_null_angle_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["hatch"]["angle"] = None
        self.save_tokens(tokens)
        self.assert_failure("hatch angle")

    def test_hatch_empty_color_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["hatch"]["color"] = ""
        self.save_tokens(tokens)
        self.assert_failure("hatch color")

    def test_hatch_missing_units_fails(self) -> None:
        tokens = self.load_tokens()
        del tokens["hatch"]["units"]
        self.save_tokens(tokens)
        self.assert_failure("hatch units")

    def test_hatch_color_must_match_actual_fill(self) -> None:
        tokens = self.load_tokens()
        tokens["hatch"]["color"] = "#FF0000"
        self.save_tokens(tokens)
        self.assert_failure("hatch color must equal scenario.actual.fill")

    def test_actual_fill_change_without_hatch_color_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["scenario"]["actual"]["fill"] = "#333333"
        self.save_tokens(tokens)
        self.assert_failure("hatch color must equal scenario.actual.fill")

    def test_hatch_invalid_units_fails(self) -> None:
        tokens = self.load_tokens()
        tokens["hatch"]["units"]["spacing"] = "pt"
        self.save_tokens(tokens)
        self.assert_failure("hatch units")


class PieWordingTests(VerifierTest):
    def test_all_required_ex_2_1_phrases_enforced(self) -> None:
        cases = [
            ("SKILL.md", "do not assume a general exception"),
            (
                "references/rules/ex-express.md",
                "general recommendation, not a hard limit",
            ),
            (
                "references/rules/ex-express.md",
                "general recommendation to prefer bars still applies",
            ),
            (
                "references/rules/ex-express.md",
                "two or three as a general recommendation",
            ),
            (
                "references/rules/ch-check.md",
                "an example of a useful pie application",
            ),
            (
                "references/audit-checklist.md",
                "two or three as a general recommendation, not a hard limit",
            ),
            (
                "references/composition-playbook.md",
                "two or three values as a general recommendation",
            ),
            (
                "references/glossary.md",
                "two or three values as a general recommendation",
            ),
        ]
        originals = {relative: self.read(relative) for relative, _ in cases}
        for relative, phrase in cases:
            with self.subTest(file=relative, phrase=phrase):
                self.write(relative, originals[relative])
                text = self.read(relative)
                self.assertIn(phrase, text)
                self.write(relative, text.replace(phrase, ""))
                self.assert_failure(
                    f"{relative}: missing general-recommendation wording",
                    phrase,
                )

    def test_ex_2_1_forbidden_phrase_injections_fail(self) -> None:
        cases = [
            (
                "references/rules/ex-express.md",
                "A pie may show at most two or three values.",
                "at most two or three",
            ),
            (
                "SKILL.md",
                "Pie and ring charts: each has a narrow exception.",
                "Each has a narrow exception",
            ),
            (
                "references/rules/ch-check.md",
                "This is an exception to EX 2.1.",
                "exception to EX 2.1",
            ),
            (
                "references/rules/ch-check.md",
                "Point-positioned pies are a narrow exception.",
                "a narrow exception",
            ),
            (
                "references/audit-checklist.md",
                "Use at most two or three values per pie.",
                "at most two or three",
            ),
            (
                "references/composition-playbook.md",
                "The pie map case must not be generalized.",
                "must not be generalized",
            ),
            (
                "references/glossary.md",
                "A pie may be retained only in special cases.",
                "may be retained only",
            ),
        ]
        originals = {relative: self.read(relative) for relative, _, _ in cases}
        for relative, injection, phrase in cases:
            with self.subTest(file=relative, phrase=phrase):
                self.write(relative, originals[relative])
                self.write(relative, self.read(relative) + f"\n{injection}\n")
                self.assert_failure(
                    f"{relative}: EX 2.1 hard/exclusive wording",
                    phrase,
                )

    def test_hard_wording_inside_ex_2_1_section_fails(self) -> None:
        # No pie/ring word on the injected line: the whole EX 2.1 section is in scope.
        self.replace_in_section(
            "references/rules/ex-express.md",
            "EX 2.1 — Replace pie and ring charts",
            "**See also.** CH 3.3, EX 1.1.",
            "This must not be generalized.\n\n**See also.** CH 3.3, EX 1.1.",
        )
        self.assert_failure(
            "references/rules/ex-express.md: EX 2.1 hard/exclusive wording",
            "must not be generalized",
        )

    def test_narrow_exception_outside_ex_2_1_scope_passes(self) -> None:
        self.replace_in_section(
            "references/rules/ex-express.md",
            "EX 2.2 — Replace gauges, speedometers",
            "**Audit.** Is the gauge necessary",
            "Real-time monitoring is a narrow exception.\n\n**Audit.** Is the gauge necessary",
        )
        for relative in ("SKILL.md", "references/glossary.md"):
            self.write(
                relative,
                self.read(relative) + "\nA gauge has a narrow exception for real-time monitoring.\n",
            )
        self.assert_success()


if __name__ == "__main__":
    unittest.main()
