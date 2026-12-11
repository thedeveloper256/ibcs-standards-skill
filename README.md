# IBCS Standards Skill

![Example IBCS skill workflow: prompt, reference routing, key message, audit finding, and verifier output](docs/media/demo.gif)

*Example run. The key message and audit finding come from the project's development evaluations.*

An agent skill for IBCS v2.0 business reporting. It covers report design, review, repair, and explanation for dashboards, charts, tables, KPI pages, variance analyses, and scenario comparisons.

The skill uses a standard `SKILL.md` entry point with relative references. It runs in OpenCode, Claude Code, Codex-style `AGENTS.md` harnesses, rules-based editors, and any other agent that can read a skill directory or follow a pointer.

It covers all 35 top-level rules and 105 sub-rules across SIMPLIFY, UNIFY, CHECK, SAY, STRUCTURE, EXPRESS, and CONDENSE. It also includes semantic notation, a chart and table catalog, a composition playbook, five worked examples, an audit checklist, a completeness map, a glossary, and guides for Python, Power BI, Excel, and HTML/JS.

> **Independent derivative work.** This repository is not affiliated with, endorsed by, or certified by the IBCS Association, the authors of IBCS v2.0, or ISO. It is a working summary, not a substitute for the official IBCS source or ISO 24896 for legal, certification, or formal-compliance purposes. IBCS is a registered trademark of IBCS Institute.

## Who this is for

This skill is for people who already know the reporting problem and want an agent to apply IBCS consistently:

- FP&A and controlling teams who need report pages and variance explanations that follow the same rules.
- BI analysts and report designers working in Power BI, Excel, Python, or web dashboards.
- Reviewers who audit dashboards against IBCS and need to cite rule IDs.
- AI-agent users who want domain rules available without pasting the source PDF into context.

## What this replaces

The skill replaces the slow lookup, not the standard. A rule that used to require searching the 169-page IBCS v2.0 PDF now sits in a compact rule file with the same ID and source page. The agent can cite `CH 1.1` or `UN 4.1` and run the audit checklist instead of relying on memory. Each page review uses the same notation, composition, and integrity checks.

The skill does not replace the source for formal compliance, certification, or figure-level detail. For those, use the official IBCS source and ISO 24896.

## What's in the repo

```text
.opencode/skills/ibcs-standards/
├── SKILL.md
├── LICENSE
├── assets/
│   ├── page-spec-template.md
│   └── starter-tokens.json
└── references/
    ├── framework.md
    ├── glossary.md
    ├── semantic-notation.md
    ├── chart-and-table-catalog.md
    ├── composition-playbook.md
    ├── worked-examples.md
    ├── audit-checklist.md
    ├── completeness-map.md
    ├── source-and-license.md
    ├── implementation/
    │   ├── python.md
    │   ├── powerbi.md
    │   ├── excel.md
    │   └── html-js.md
    └── rules/
        ├── si-simplify.md
        ├── un-unify.md
        ├── ch-check.md
        ├── sa-say.md
        ├── st-structure.md
        ├── ex-express.md
        └── co-condense.md
```

The copy in this repo is at `.opencode/skills/ibcs-standards/`. Copy that folder to the path your harness expects. The folder name is the skill ID.

Also in the repo:

- `AGENTS.md`: a pointer for Codex-style and other `AGENTS.md`-based harnesses.
- `scripts/verify_skill.py`: structural verifier. It checks the exact rule counts, the full rule-entry schema including `See also`, numeric source pages (each cited page must fall within its chapter's page range), all 35 top-level overviews, rule and completeness-map titles and page consistency, skill-local Markdown and asset references, chart and table citations, required bold glossary headwords, hatch-token semantics, and the narrow EX 2.1, CH 5, and pin-wording checks. It auto-detects `.opencode/`, `.claude/`, `.agents/`, or `skills/`, and accepts `--skill-dir` for any other location. `--spec PATH` checks against a different design spec than the default, and `--allow-missing` reports missing files as `NOTE` lines instead of failures, for partial copies of the package.
- `.github/workflows/verify.yml`: GitHub Actions workflow that runs the verifier and the unit tests on Ubuntu and Windows.
- `scripts/install-skill.ps1` and `scripts/install-skill.sh`: one-command installers.
- `tests/test_verify_skill.py`: mutation tests that run the verifier against throwaway copies of the skill package.
- `tests/test_installers.py`: end-to-end tests for both installers, using local archive fixtures and stubbed download transport instead of the network.
- `docs/media/demo.gif` and `docs/media/social-preview.png`: the workflow demo and GitHub social card.
- `docs/superpowers/specs/2026-10-20-ibcs-standards-skill-design.md`: design and acceptance criteria.
- `BENCHMARK.md`: current closed-book evaluation summary.

The source PDF is not redistributed in this repository.

## Install

The skill is plain Markdown. `SKILL.md` is the entry point; its router paths are relative to `SKILL.md`, while references inside other skill files are relative to their containing file. Copy the whole `ibcs-standards` folder and keep its name. Copying only `SKILL.md` leaves the references behind.

### One command

PowerShell 5.1 or later:

```powershell
irm https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.ps1 | iex
```

bash with `curl` and `tar`:

```bash
curl -fsSL https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.sh | bash
```

Both install to `.opencode/skills/ibcs-standards` in the current directory. The scripts also accept a different target:

```bash
curl -fsSL https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.sh | bash -s -- .claude/skills/ibcs-standards
```

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.ps1))) -Target ".claude/skills/ibcs-standards"
```

Use `--global` with the bash script, or `-Global` with the PowerShell script, for a global OpenCode install.

### Reinstall or upgrade

The target folder must be named `ibcs-standards`. Both installers refuse any other name (PowerShell throws, bash exits with status 2), so `--force` or `-Force` can never delete an unrelated folder.

Both installers keep an existing skill folder and stop unless you pass the force flag. Add `-Force` for PowerShell or `--force` for bash to replace it:

```powershell
& ([scriptblock]::Create((irm https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.ps1))) -Force
```

```bash
curl -fsSL https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.sh | bash -s -- --force
```

`irm … | iex` cannot forward parameters to the script, so the PowerShell one-liner wraps it in a scriptblock to pass `-Force`. The same pattern works with `-Global` or `-Target`.

### Pin a ref

Both installers download the repository archive for a ref. The ref can be a branch, tag, or commit SHA, and it defaults to `main`. `main` tracks the latest changes and is the compatibility default, but it can move, so two installs from `main` are not guaranteed to produce the same files. For production or reproducible installs, pin an immutable commit SHA.

The ref comes from the `IBCS_SKILL_REF` environment variable in both installers. The PowerShell installer also accepts an explicit `-Ref` parameter, which overrides the environment variable. Because `irm … | iex` cannot pass parameters directly, the environment variable is the practical way to pin a ref there:

```powershell
$env:IBCS_SKILL_REF = 'main'
irm https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.ps1 | iex
```

```bash
curl -fsSL https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/main/scripts/install-skill.sh | IBCS_SKILL_REF=main bash
```

To install a specific commit reproducibly, use the same user-supplied `<commit-sha>` in the raw script URL and in the ref selection: `-Ref` for PowerShell, `IBCS_SKILL_REF` for bash. The URL selects the installer script; the ref selects the repository archive that the script downloads.

```powershell
$ref = '<commit-sha>'
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/$ref/scripts/install-skill.ps1"))) -Ref $ref
```

```bash
REF='<commit-sha>'
curl -fsSL "https://raw.githubusercontent.com/thedeveloper256/ibcs-standards-skill/$REF/scripts/install-skill.sh" | IBCS_SKILL_REF="$REF" bash
```

Replace `<commit-sha>` with the commit you want to install. To replace an existing install in the pinned examples, add `-Force` for PowerShell or `-s -- --force` for bash.

Ref selection exists only in installers from the commit that introduced `IBCS_SKILL_REF` and later. An older installer script ignores `IBCS_SKILL_REF` and installs `main` (bash), or rejects the unknown `-Ref` parameter (PowerShell). Pin a commit at or after that change.

Both installers accept only refs made of letters, digits, `.`, `_`, `/`, and `-`, and reject any ref containing `..`. An invalid ref stops the installer before it creates a temp directory or downloads anything.

| Harness | Project install | Global install |
|---|---|---|
| OpenCode | `.opencode/skills/ibcs-standards/` | `~/.config/opencode/skills/ibcs-standards/` |
| Claude Code | `.claude/skills/ibcs-standards/` | `~/.claude/skills/ibcs-standards/` |
| Other `SKILL.md`-compatible harness | its configured `skills/ibcs-standards/` | its global skills directory |
| Codex / `AGENTS.md`-based harness | folder anywhere + pointer in `AGENTS.md` | pointer in the global `AGENTS.md` |
| Cursor, Copilot, Windsurf, rules-based editors | folder anywhere + pointer in the rules file | same |

On Windows, the global paths are:

```text
C:\Users\<username>\.config\opencode\skills\ibcs-standards
C:\Users\<username>\.claude\skills\ibcs-standards
```

### OpenCode

```text
<project>\.opencode\skills\ibcs-standards
~/.config/opencode/skills/ibcs-standards
```

OpenCode discovers the project or global skill automatically. In a session, you can also mention `@ibcs-standards` to load it explicitly. Start a new session after copying if it does not appear immediately.

### Claude Code

```text
<project>\.claude\skills\ibcs-standards
~/.claude/skills/ibcs-standards
```

Claude Code discovers both locations and loads `SKILL.md` when the skill matches the task. It reloads changes in these directories automatically. If a newly copied skill does not appear, run `/reload-skills` or restart the session. You can also ask for the skill by name.

### Codex and other `AGENTS.md`-based harnesses

Codex builds differ in native skill discovery. The portable method is a pointer in the project’s `AGENTS.md` (or the equivalent global instruction file):

```markdown
## IBCS reporting

Before any IBCS, business-reporting, dashboard, chart, table, variance, or
scenario task, read `.opencode/skills/ibcs-standards/SKILL.md` and follow the
files it references.
```

Keep the skill folder anywhere in the project and adjust the path in the pointer. If your Codex build supports native skill directories, copy the folder into its configured skills directory instead and keep the pointer as a fallback.

### Cursor, Copilot, Windsurf, and other rules-based editors

These tools do not share a native skill directory. Use their instruction file as the entry point. For example:

- Cursor: add `.cursor/rules/ibcs-standards.mdc` with the pointer above.
- GitHub Copilot: add the pointer to `.github/copilot-instructions.md`.
- Windsurf or another rules-based editor: add it to the editor’s project rules file.
- Any harness that supports a skill directory: point it at the `ibcs-standards` folder directly.

The pointer only needs to tell the agent to read `SKILL.md` first. The skill routes to the relevant references from there.

### Any other `SKILL.md`-compatible harness

Copy the folder into the harness’s skill directory. The layout is standard:

```text
ibcs-standards/
├── SKILL.md
├── assets/
└── references/
```

If the harness accepts a path to a skill directory, point it at this folder. If it only supports instruction files, use the pointer pattern above.

### VS Code

- OpenCode extension: project skill at `.opencode/skills/ibcs-standards/`.
- Claude Code extension: project skill at `.claude/skills/ibcs-standards/`.
- GitHub Copilot: pointer in `.github/copilot-instructions.md`.

Reload the VS Code window or start a new agent session after installing.

### Use it

Open the project, start a session, and ask an IBCS question, for example:

> Design a one-page IBCS dashboard showing 24 months of sales actual vs plan, with the plan gap by product category.

The agent should load `SKILL.md` automatically when the task matches. You can also name the skill explicitly.

## Verify the package

From the repository root:

```powershell
python scripts/verify_skill.py
```

Expected result:

```text
PASS: skill package meets structural checks.
```

The verifier checks `.opencode/` first, then `.claude/`, `.agents/`, and `skills/`. If the skill is installed somewhere else, pass the folder explicitly:

```powershell
python scripts/verify_skill.py --skill-dir "C:\path\to\ibcs-standards"
```

It checks the exact rule counts (SI 14, UN 18, CH 15, SA 14, ST 14, EX 14, CO 16), the 105 mapped rule IDs, the full rule-entry schema including nonempty `See also` fields, numeric source pages, all 35 top-level overviews, rule and completeness-map title and page consistency, skill-local Markdown and asset references, chart and table citations, required bold glossary headwords, hatch-token semantics, and the narrow EX 2.1, CH 5, and pin-wording checks. It also validates JSON, router targets, required sections, and required files.

Run the automated tests as well:

```powershell
python -m unittest discover -s tests -v
```

The tests use temporary state only. `tests/test_verify_skill.py` runs the verifier against throwaway copies of the skill package and mutates them to confirm the checks fail when they should. `tests/test_installers.py` runs both installers against local archive fixtures with stubbed download transport, so it needs no network. Test discovery reports the current test count; this README does not hard-code one.

## Evaluation

The current run (iteration 3) scored 94.0% with the skill and 44.9% without it across five tasks: rule retrieval, page design, audit, encoding, and tool implementation. In that same current run, the page-design task scores 9/9 with a shared legend and full integrity checks.

See [`BENCHMARK.md`](BENCHMARK.md) for the per-task results and caveats. These are development evaluations, not a certification or a guarantee of correctness.

Questions and feedback: [GitHub Discussions](https://github.com/thedeveloper256/ibcs-standards-skill/discussions).

## License and attribution

The repository content is licensed under CC BY-SA 4.0. See [`LICENSE`](LICENSE) and the skill’s [`source-and-license.md`](.opencode/skills/ibcs-standards/references/source-and-license.md).

Source attribution: *International Business Communication Standards (IBCS) Version 2.0*, Rolf Hichert and Jürgen Faisst, IBCS Media, Hilden, 2026, ISBN 978-3-9821414-4-2, licensed under CC BY-SA 4.0. This repository condenses and rewrites the material for closed-book agent use and does not reproduce the source figures or ISO 24896 text.
