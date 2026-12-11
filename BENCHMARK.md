# Benchmark Summary

Development evaluation of the `ibcs-standards` skill for closed-book use. These results are not a certification and do not guarantee correctness on every reporting task.

## Method

- **Baseline:** five general subagents received only the task prompt. They had no access to the skill or the source PDF.
- **Earlier with-skill run (before iteration 3):** five fresh general subagents received the same prompts and could read only the `ibcs-standards` skill folder. They were forbidden to read the PDF, design spec, plan, or evaluation workspace. That run still had the shared-legend omission in the page-design task. Its column is shown for comparison with the current run.
- **Current run (iteration 3):** five fresh general subagents ran the same prompts and access restrictions after the consistency fixes. Five tasks, one run per configuration.
- **Grading:** each answer was checked against task-specific assertions for rule IDs, notation, signs, colors, widths, layout, and tool limitations.

## Results

| Task | Baseline | Earlier with-skill run (before iteration 3) | Current run (iteration 3) |
|---|---:|---:|---:|
| 0 — Rule retrieval | 4/10 (40%) | 10/10 (100%) | **7/10 (70%)** |
| 1 — Page design | 4/9 (44%) | 8/9 (89%) | **9/9 (100%)** |
| 2 — Audit | 4/10 (40%) | 10/10 (100%) | **10/10 (100%)** |
| 3 — Encoding | 2/8 (25%) | 8/8 (100%) | **8/8 (100%)** |
| 4 — Tool implementation | 6/8 (75%) | 8/8 (100%) | **8/8 (100%)** |

**Current run (iteration 3): 94.0% with skill vs 44.9% baseline, delta +49.1 percentage points.** The 94.0% is the unweighted mean of the five current task percentages. The baseline is on the same basis: the unweighted mean of the five baseline task percentages, 44.9%. Both means are computed from unrounded task fractions, so averaging the displayed rounded task percentages can differ by 0.1 percentage point (for example, baseline 4/9 is displayed as 44%). Pooled current-run assertions are 42/45 = 93.3%; pooled baseline assertions are 20/45 = 44.4%.

## Notes

- Task 1 scores 9/9 in the current run; the earlier shared-legend omission is resolved.
- Task 0’s current answer was concise and omitted percentage points, `N/A`, and the full grayscale fallback triad. The skill contains those details in `SKILL.md` and `semantic-notation.md`; this is an answer-completeness variance, not a missing rule.
- No invented rule IDs appeared in the current run.
- The structural harness passes: 35 top-level overviews, 105 sub-rules, 105 mapped IDs with matching titles and consistent source pages within each chapter's page range, the full rule-entry schema including `See also`, resolvable skill-local Markdown and asset references, chart and table citations, glossary headwords, hatch-token semantics, and the narrow EX 2.1, CH 5, and pin-wording checks. It checks package structure only; it does not reproduce the evaluation scores or verify figure-only details.

## Verify structure

From the repository root:

```powershell
python scripts/verify_skill.py
```

Run the automated tests:

```powershell
python -m unittest discover -s tests -v
```

The verifier checks package structure, and the tests mutate throwaway copies of the package and exercise the installers against local fixtures with stubbed transport. The full evaluation workspace is intentionally excluded from this clean repository, so the benchmark scores above cannot be independently reproduced here; only the structural and installer checks can be rerun.
