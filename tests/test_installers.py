"""End-to-end tests for scripts/install-skill.ps1 and scripts/install-skill.sh.

The installers are exercised as real subprocesses. Network transport is stubbed:

* PowerShell defines an ``Invoke-WebRequest`` function that copies a local zip
  fixture and records the requested Uri/OutFile.
* Bash finds a fake ``curl`` earlier on PATH that copies a local tar.gz fixture
  and records its URL.

Real ``Expand-Archive`` / ``tar`` extraction is allowed to run against those
local fixtures. All temp state (TEMP, HOME, USERPROFILE, TMPDIR, install
targets) lives under a per-test directory, so no real user temp or global
install location is used.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PS_SCRIPT = ROOT / "scripts" / "install-skill.ps1"
SH_SCRIPT = ROOT / "scripts" / "install-skill.sh"

REPO = "thedeveloper256/ibcs-standards-skill"
SKILL_MARKER = "fixture-marker.txt"
MARKER_TEXT = "fixture-marker-payload\n"
STUB_MISSING = "IBCS_CURL_STUB_MISSING"
INVALID_REFS = ["../evil", "main?x=1", "a b", "v1..2", "main;rm -rf x"]
SLASH_REF = "release/v1.0"
SKILL_NAME = "ibcs-standards"
NAME_GUARD_MESSAGE = "Target folder must be named ibcs-standards"
HOME_MISMATCH_EXIT = 97

PS_EXE = shutil.which("powershell") or shutil.which("pwsh")
BASH_EXE = shutil.which("bash")


def _is_wsl_bash() -> bool:
    if not BASH_EXE or os.name != "nt":
        return False
    try:
        result = subprocess.run(
            [BASH_EXE, "-c", "uname -s"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except OSError:
        return False
    return result.returncode == 0 and result.stdout.strip() == "Linux"


IS_WSL = _is_wsl_bash()


def build_fixture_tree(base: Path) -> Path:
    """Create the unpacked fixture with a single top-level project directory."""
    top = base / "ibcs-standards-skill-fixture"
    skill = top / ".opencode" / "skills" / "ibcs-standards"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Fixture IBCS skill\n", encoding="utf-8")
    (skill / SKILL_MARKER).write_text(MARKER_TEXT, encoding="utf-8")
    (top / "ARCHIVE_MARKER.txt").write_text("archive-top-level\n", encoding="utf-8")
    return top


def make_zip(top: Path, destination: Path) -> Path:
    with zipfile.ZipFile(destination, "w") as archive:
        for path in sorted(top.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(top.parent).as_posix())
    return destination


def make_tar_gz(top: Path, destination: Path) -> Path:
    with tarfile.open(destination, "w:gz") as archive:
        archive.add(top, arcname=top.name)
    return destination


class _InstallerCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self._temp.cleanup)
        self.root = Path(self._temp.name)
        self.work = self.root / "work"
        self.home = self.root / "home"
        self.work.mkdir()
        self.home.mkdir()

        self.zip_fixture = make_zip(
            build_fixture_tree(self.root / "zip-src"), self.root / "fixture.zip"
        )
        self.tar_fixture = make_tar_gz(
            build_fixture_tree(self.root / "tar-src"), self.root / "fixture.tar.gz"
        )

    def target_for(self, case: str) -> Path:
        """Install target for a test case; the leaf must be the skill folder name."""
        return self.work / case / SKILL_NAME

    def assert_installed(self, target: Path, marker: str = MARKER_TEXT) -> None:
        self.assertTrue((target / "SKILL.md").is_file(), msg=f"missing SKILL.md in {target}")
        marker_file = target / SKILL_MARKER
        self.assertTrue(marker_file.is_file(), msg=f"missing {SKILL_MARKER} in {target}")
        self.assertEqual(marker_file.read_text(encoding="utf-8"), marker)


@unittest.skipUnless(PS_EXE, "PowerShell is not available")
class PowerShellInstallerTest(_InstallerCase):
    def setUp(self) -> None:
        super().setUp()
        self.temp_dir = self.root / "temp"
        self.temp_dir.mkdir()
        self.log = self.root / "ps-download.log"
        self.wrapper = self.root / "invoke-installer.ps1"
        self.wrapper.write_text(
            "\n".join(
                [
                    "$ErrorActionPreference = 'Stop'",
                    "$Params = @{}",
                    "if ($env:IBCS_INSTALLER_ARGS) {",
                    "    $Json = $env:IBCS_INSTALLER_ARGS | ConvertFrom-Json",
                    "    foreach ($Property in $Json.PSObject.Properties) {",
                    "        $Params[$Property.Name] = $Property.Value",
                    "    }",
                    "}",
                    "# Refuse to run anywhere except the temp home the test set up.",
                    "if (-not ($HOME -ieq $env:IBCS_EXPECT_HOME)) {",
                    "    [Console]::Error.WriteLine(\"HOME mismatch: '$HOME' is not '$env:IBCS_EXPECT_HOME'\")",
                    f"    exit {HOME_MISMATCH_EXIT}",
                    "}",
                    "function Invoke-WebRequest {",
                    "    param([string]$Uri, [string]$OutFile, [switch]$UseBasicParsing)",
                    "    $line = \"$Uri`t$OutFile\"",
                    "    $encoding = New-Object System.Text.UTF8Encoding($false)",
                    "    [System.IO.File]::AppendAllText($env:IBCS_STUB_LOG, $line + [Environment]::NewLine, $encoding)",
                    "    Copy-Item -LiteralPath $env:IBCS_STUB_FIXTURE -Destination $OutFile -Force",
                    "}",
                    "try {",
                    "    & $env:IBCS_INSTALLER @Params",
                    "    exit 0",
                    "} catch {",
                    "    [Console]::Error.WriteLine($_.Exception.Message)",
                    "    exit 1",
                    "}",
                    "",
                ]
            ),
            encoding="utf-8",
        )

    def run_installer(
        self, args: list[str], ref_env: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["TEMP"] = str(self.temp_dir)
        env["TMP"] = str(self.temp_dir)
        env["HOME"] = str(self.home)
        env["USERPROFILE"] = str(self.home)
        env["IBCS_EXPECT_HOME"] = str(self.home)
        env["IBCS_INSTALLER"] = str(PS_SCRIPT)
        env["IBCS_STUB_LOG"] = str(self.log)
        env["IBCS_STUB_FIXTURE"] = str(self.zip_fixture)
        env["IBCS_INSTALLER_ARGS"] = json.dumps(self.parse_params(args))
        env.pop("IBCS_SKILL_REF", None)
        if ref_env is not None:
            env["IBCS_SKILL_REF"] = ref_env
        return subprocess.run(
            [
                PS_EXE,
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(self.wrapper),
            ],
            cwd=str(self.work),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )

    @staticmethod
    def parse_params(args: list[str]) -> dict[str, object]:
        """Turn ['-Target', path, '-Force'] into a splattable parameter dict."""
        params: dict[str, object] = {}
        index = 0
        while index < len(args):
            token = args[index]
            if token.startswith("-"):
                name = token.lstrip("-")
                next_index = index + 1
                if next_index < len(args) and not args[next_index].startswith("-"):
                    params[name] = args[next_index]
                    index += 2
                else:
                    params[name] = True
                    index += 1
            else:
                index += 1
        return params

    def downloads(self) -> list[tuple[str, str]]:
        if not self.log.exists():
            return []
        records = []
        for line in self.log.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            uri, out_file = line.split("\t", 1)
            records.append((uri, out_file))
        return records

    def temp_leftovers(self) -> list[str]:
        return [
            path.name
            for path in self.temp_dir.iterdir()
            if path.name.startswith("ibcs-standards-skill-")
        ]

    def test_archive_lives_in_unique_temp_tree_and_preexisting_zip_survives(self) -> None:
        preexisting = self.temp_dir / "ibcs-standards-skill.zip"
        preexisting.write_bytes(b"pre-existing-archive")

        target = self.target_for("installed-skill")
        result = self.run_installer(["-Target", str(target)])
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        records = self.downloads()
        self.assertEqual(len(records), 1, msg=f"downloads: {records}")
        uri, out_file = records[0]
        self.assertEqual(uri, f"https://github.com/{REPO}/archive/main.zip")

        archive_path = Path(out_file)
        self.assertTrue(
            archive_path.parent.name.startswith("ibcs-standards-skill-"),
            msg=f"archive not in a unique extraction dir: {archive_path}",
        )
        self.assertNotEqual(
            archive_path.parent,
            self.temp_dir,
            msg="archive was written straight into TEMP instead of a unique temp tree",
        )
        self.assertEqual(
            archive_path.parent.parent,
            self.temp_dir,
            msg=f"unique temp tree is not inside TEMP: {archive_path.parent}",
        )
        self.assertFalse(archive_path.exists(), msg="unique temp tree was not cleaned up")
        self.assertFalse(
            archive_path.parent.exists(),
            msg=f"unique tempRoot directory was not removed: {archive_path.parent}",
        )
        self.assertTrue(preexisting.exists(), msg="pre-existing archive was deleted")
        self.assertEqual(preexisting.read_bytes(), b"pre-existing-archive")
        self.assert_installed(target)

    def test_default_target_installs_relative_to_working_directory(self) -> None:
        result = self.run_installer([])
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        target = self.work / ".opencode" / "skills" / "ibcs-standards"
        self.assertTrue(
            (self.work / ".opencode" / "skills").is_dir(),
            msg="installer did not create the target parent directories",
        )
        self.assert_installed(target)

    def test_global_installs_under_user_profile_home(self) -> None:
        result = self.run_installer(["-Global"])
        if result.returncode == HOME_MISMATCH_EXIT:
            self.fail(
                "wrapper $HOME did not match the temp home; refusing to run -Global "
                f"(nothing was installed):\n{result.stdout}{result.stderr}"
            )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        installed = self.home / ".config" / "opencode" / "skills" / "ibcs-standards"
        self.assert_installed(installed)

    def test_ref_env_selects_archive_url(self) -> None:
        target = self.target_for("env-ref-skill")
        result = self.run_installer(["-Target", str(target)], ref_env="v1.2.3")
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        records = self.downloads()
        self.assertEqual(len(records), 1, msg=f"downloads: {records}")
        self.assertEqual(records[0][0], f"https://github.com/{REPO}/archive/v1.2.3.zip")
        self.assert_installed(target)

    def test_explicit_ref_overrides_environment(self) -> None:
        target = self.target_for("explicit-ref-skill")
        result = self.run_installer(
            ["-Target", str(target), "-Ref", "deadbeefcafe"], ref_env="v-env"
        )
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        records = self.downloads()
        self.assertEqual(len(records), 1, msg=f"downloads: {records}")
        self.assertEqual(
            records[0][0], f"https://github.com/{REPO}/archive/deadbeefcafe.zip"
        )
        self.assert_installed(target)

    def test_default_ref_is_main(self) -> None:
        target = self.target_for("default-ref-skill")
        result = self.run_installer(["-Target", str(target)])
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        records = self.downloads()
        self.assertEqual(len(records), 1, msg=f"downloads: {records}")
        self.assertEqual(records[0][0], f"https://github.com/{REPO}/archive/main.zip")
        self.assert_installed(target)

    def test_force_is_required_to_replace_existing_target(self) -> None:
        target = self.target_for("existing-skill")
        target.mkdir(parents=True)
        (target / SKILL_MARKER).write_text("old-install\n", encoding="utf-8")

        blocked = self.run_installer(["-Target", str(target)])
        self.assertNotEqual(blocked.returncode, 0, msg="installer replaced target without -Force")
        self.assertEqual((target / SKILL_MARKER).read_text(encoding="utf-8"), "old-install\n")

        forced = self.run_installer(["-Target", str(target), "-Force"])
        self.assertEqual(forced.returncode, 0, msg=forced.stdout + forced.stderr)
        self.assert_installed(target)

    def test_force_refuses_folder_not_named_ibcs_standards(self) -> None:
        victim = self.work / "victim"
        victim.mkdir()
        sentinel = victim / "sentinel.txt"
        sentinel.write_text("keep me\n", encoding="utf-8")

        result = self.run_installer(["-Target", str(victim), "-Force"])
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, msg=output)
        self.assertIn(NAME_GUARD_MESSAGE, output)
        self.assertTrue(sentinel.is_file(), msg="-Force deleted a folder not named ibcs-standards")
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me\n")
        self.assertEqual(self.downloads(), [], msg="installer downloaded for a refused target")
        self.assertEqual(self.temp_leftovers(), [], msg="temp tree created for a refused target")

    def test_empty_ref_is_rejected(self) -> None:
        target = self.target_for("empty-ref")
        result = self.run_installer(["-Target", str(target), "-Ref", ""])
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, msg=output)
        self.assertIn("cannot be empty", output)
        self.assertEqual(self.downloads(), [], msg="installer downloaded with an empty ref")
        self.assertFalse(target.exists(), msg=f"target created for an empty ref: {target}")

    def assert_rejected(self, result: subprocess.CompletedProcess[str], target: Path) -> None:
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, msg=output)
        self.assertIn("Invalid ref", output)
        self.assertEqual(self.downloads(), [], msg="installer downloaded with an invalid ref")
        self.assertFalse(target.exists(), msg=f"target created for an invalid ref: {target}")
        leftovers = self.temp_leftovers()
        self.assertEqual(leftovers, [], msg=f"temp tree created for an invalid ref: {leftovers}")

    def test_invalid_env_ref_is_rejected_before_download(self) -> None:
        for index, ref in enumerate(INVALID_REFS):
            with self.subTest(ref=ref):
                target = self.target_for(f"invalid-env-{index}")
                result = self.run_installer(["-Target", str(target)], ref_env=ref)
                self.assert_rejected(result, target)

    def test_invalid_explicit_ref_overrides_valid_env_and_is_rejected(self) -> None:
        target = self.target_for("invalid-explicit")
        result = self.run_installer(
            ["-Target", str(target), "-Ref", "../../other/repo"], ref_env="main"
        )
        self.assert_rejected(result, target)

    def test_slash_ref_is_accepted(self) -> None:
        target = self.target_for("slash-ref-skill")
        result = self.run_installer(["-Target", str(target)], ref_env=SLASH_REF)
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        records = self.downloads()
        self.assertEqual(len(records), 1, msg=f"downloads: {records}")
        self.assertEqual(records[0][0], f"https://github.com/{REPO}/archive/{SLASH_REF}.zip")
        self.assert_installed(target)


@unittest.skipUnless(BASH_EXE, "bash is not available")
class BashInstallerTest(_InstallerCase):
    def setUp(self) -> None:
        super().setUp()
        self.tmp_dir = self.root / "tmp"
        self.tmp_dir.mkdir()
        self.stub_bin = self.root / "stub-bin"
        self.stub_bin.mkdir()
        self.log = self.root / "bash-download.log"
        curl = self.stub_bin / "curl"
        curl.write_text(
            "\n".join(
                [
                    "#!/bin/sh",
                    'url=""',
                    'out=""',
                    "while [ \"$#\" -gt 0 ]; do",
                    "  case \"$1\" in",
                    "    -o) out=\"$2\"; shift 2 ;;",
                    "    -*) shift ;;",
                    "    *) url=\"$1\"; shift ;;",
                    "  esac",
                    "done",
                    "printf '%s\\n' \"$url\" >> \"$IBCS_CURL_LOG\"",
                    "cp \"$IBCS_FIXTURE_TAR\" \"$out\"",
                    "",
                ]
            ),
            encoding="utf-8",
            newline="\n",
        )
        chmod = subprocess.run(
            [
                BASH_EXE,
                "-c",
                f"chmod +x {shlex.quote(self.to_bash_path(curl))} && "
                f"test -x {shlex.quote(self.to_bash_path(curl))}",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if chmod.returncode != 0:
            self.skipTest("cannot create an executable curl stub in this environment")

    def to_bash_path(self, path: Path | str) -> str:
        text = str(path)
        if os.name != "nt":
            return text
        if IS_WSL:
            result = subprocess.run(
                [BASH_EXE, "-c", f'wslpath -a {shlex.quote(text)}'],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if result.returncode == 0 and result.stdout.strip():
                return result.stdout.strip()
            return text.replace("\\", "/")
        # Git Bash / MSYS / Cygwin: a "C:/..." form would split PATH entries at
        # the drive colon, so convert to the POSIX "/c/..." form.
        result = subprocess.run(
            [BASH_EXE, "-c", f"cygpath -u {shlex.quote(text)}"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        posix = text.replace("\\", "/")
        drive = re.match(r"^([A-Za-z]):(/.*)?$", posix)
        if drive:
            return f"/{drive.group(1).lower()}{drive.group(2) or '/'}"
        return posix

    def run_installer(
        self, args: list[str], ref_env: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        # WSL's bash.exe drops argv entries after -c and almost all inherited
        # environment variables, and its launcher expands "$..." in the -c
        # string before the inner shell runs. Every dynamic value is therefore
        # written into a runner script, and the -c string contains no "$".
        bash_args = [
            arg if arg.startswith("-") else self.to_bash_path(arg) for arg in args
        ]
        assignments = {
            "HOME": self.to_bash_path(self.home),
            "TMPDIR": self.to_bash_path(self.tmp_dir),
            "PATH": f"{self.to_bash_path(self.stub_bin)}:/usr/local/bin:/usr/bin:/bin",
            "IBCS_CURL_LOG": self.to_bash_path(self.log),
            "IBCS_FIXTURE_TAR": self.to_bash_path(self.tar_fixture),
        }
        if ref_env is not None:
            assignments["IBCS_SKILL_REF"] = ref_env
        exports = " ".join(
            f"{name}={shlex.quote(value)}" for name, value in assignments.items()
        )
        quoted_args = " ".join(shlex.quote(arg) for arg in bash_args)
        stub_curl = self.to_bash_path(self.stub_bin / "curl")
        runner = self.root / "run-installer.sh"
        runner.write_text(
            "\n".join(
                [
                    f"export {exports}",
                    # Refuse to run unless curl resolves to the stub, so a real
                    # curl can never reach the network.
                    f"stub={shlex.quote(stub_curl)}",
                    'resolved="$(command -v curl || true)"',
                    'if [ "$resolved" != "$stub" ]; then',
                    f'  echo "{STUB_MISSING}: $resolved" >&2',
                    "  exit 97",
                    "fi",
                    f"exec bash {shlex.quote(self.to_bash_path(SH_SCRIPT))} {quoted_args}",
                    "",
                ]
            ),
            encoding="utf-8",
            newline="\n",
        )
        command = f"bash {shlex.quote(self.to_bash_path(runner))}"
        self.assertNotIn("$", command)
        env = os.environ.copy()
        env.pop("IBCS_SKILL_REF", None)
        result = subprocess.run(
            [BASH_EXE, "-c", command],
            cwd=str(self.work),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if STUB_MISSING in result.stderr:
            self.fail(f"curl stub is not first on PATH; refusing to run:\n{result.stderr}")
        leftovers = sorted(path.name for path in self.tmp_dir.iterdir())
        self.assertEqual(
            leftovers,
            [],
            msg=f"installer left its mktemp tree behind: {leftovers}",
        )
        return result

    def downloads(self) -> list[str]:
        if not self.log.exists():
            return []
        return [line for line in self.log.read_text(encoding="utf-8").splitlines() if line]

    def test_ref_env_selects_tar_gz_archive_and_installs(self) -> None:
        target = self.target_for("bash-skill")
        result = self.run_installer([str(target)], ref_env="v2.0.0")
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        self.assertEqual(
            self.downloads(), [f"https://github.com/{REPO}/archive/v2.0.0.tar.gz"]
        )
        self.assert_installed(target)

    def test_default_ref_is_main(self) -> None:
        target = self.target_for("bash-default-skill")
        result = self.run_installer([str(target)])
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        self.assertEqual(self.downloads(), [f"https://github.com/{REPO}/archive/main.tar.gz"])
        self.assert_installed(target)

    def test_default_target_installs_relative_to_working_directory(self) -> None:
        result = self.run_installer([])
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        target = self.work / ".opencode" / "skills" / "ibcs-standards"
        self.assertTrue(
            (self.work / ".opencode" / "skills").is_dir(),
            msg="installer did not create the target parent directories",
        )
        self.assert_installed(target)

    def test_global_installs_under_home(self) -> None:
        result = self.run_installer(["--global"])
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        installed = self.home / ".config" / "opencode" / "skills" / "ibcs-standards"
        self.assert_installed(installed)

    def test_force_is_required_to_replace_existing_target(self) -> None:
        target = self.target_for("bash-existing-skill")
        target.mkdir(parents=True)
        (target / SKILL_MARKER).write_text("old-install\n", encoding="utf-8")

        blocked = self.run_installer([str(target)])
        self.assertNotEqual(blocked.returncode, 0, msg="installer replaced target without --force")
        self.assertEqual((target / SKILL_MARKER).read_text(encoding="utf-8"), "old-install\n")

        forced = self.run_installer([str(target), "--force"])
        self.assertEqual(forced.returncode, 0, msg=forced.stdout + forced.stderr)
        self.assert_installed(target)

    def test_force_refuses_folder_not_named_ibcs_standards(self) -> None:
        victim = self.work / "victim"
        victim.mkdir()
        sentinel = victim / "sentinel.txt"
        sentinel.write_text("keep me\n", encoding="utf-8")

        result = self.run_installer([str(victim), "--force"])
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, msg=output)
        self.assertIn(NAME_GUARD_MESSAGE, output)
        self.assertTrue(sentinel.is_file(), msg="--force deleted a folder not named ibcs-standards")
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me\n")
        self.assertEqual(self.downloads(), [], msg="installer downloaded for a refused target")

    def test_force_with_trailing_slash_replaces_link_not_its_target(self) -> None:
        real = self.work / "real-skill"
        real.mkdir()
        sentinel = real / "sentinel.txt"
        sentinel.write_text("keep me\n", encoding="utf-8")

        case_dir = self.work / "case"
        case_dir.mkdir()
        link = case_dir / SKILL_NAME
        try:
            os.symlink(real, link, target_is_directory=True)
        except OSError:
            self.skipTest("symlink creation is not permitted on this platform")

        result = self.run_installer([str(link) + "/", "--force"])
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, msg=output)
        self.assertTrue(sentinel.is_file(), msg="--force followed the link and deleted its target")
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep me\n")
        self.assertFalse(link.is_symlink(), msg="link was not replaced by a real directory")
        self.assertTrue(link.is_dir(), msg=f"no directory installed at {link}")
        self.assert_installed(link)
        self.assertFalse(
            (link / SKILL_NAME).exists(), msg="skill was nested inside ibcs-standards/ibcs-standards"
        )

    def test_unknown_option_is_rejected(self) -> None:
        result = self.run_installer(["--bogus"])
        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 2, msg=output)
        self.assertIn("Unknown option", output)
        self.assertEqual(self.downloads(), [], msg="installer downloaded for an unknown option")

    def test_invalid_env_ref_is_rejected_before_download(self) -> None:
        for index, ref in enumerate(INVALID_REFS):
            with self.subTest(ref=ref):
                target = self.target_for(f"bash-invalid-{index}")
                result = self.run_installer([str(target)], ref_env=ref)
                output = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, msg=output)
                self.assertIn("Invalid ref", output)
                self.assertEqual(self.downloads(), [], msg="installer downloaded with an invalid ref")
                self.assertFalse(target.exists(), msg=f"target created for an invalid ref: {target}")

    def test_slash_ref_is_accepted(self) -> None:
        target = self.target_for("bash-slash-ref-skill")
        result = self.run_installer([str(target)], ref_env=SLASH_REF)
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)

        self.assertEqual(
            self.downloads(), [f"https://github.com/{REPO}/archive/{SLASH_REF}.tar.gz"]
        )
        self.assert_installed(target)


if __name__ == "__main__":
    unittest.main()
