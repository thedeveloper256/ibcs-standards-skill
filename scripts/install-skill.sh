#!/usr/bin/env bash
set -euo pipefail

REPO="thedeveloper256/ibcs-standards-skill"
REF="${IBCS_SKILL_REF:-main}"
TARGET=".opencode/skills/ibcs-standards"
GLOBAL=0
FORCE=0

while [ "$#" -gt 0 ]; do
  case "$1" in
    --global)
      GLOBAL=1
      shift
      ;;
    --force)
      FORCE=1
      shift
      ;;
    --*)
      echo "Unknown option: $1" >&2
      exit 2
      ;;
    *)
      TARGET="$1"
      shift
      ;;
  esac
done

ref_pattern='^[A-Za-z0-9._/-]+$'
if [[ ! "$REF" =~ $ref_pattern || "$REF" == *..* ]]; then
  echo "Invalid ref '$REF'. Use a branch, tag, or commit SHA (letters, digits, '.', '_', '/', '-'; no '..')." >&2
  exit 2
fi

if [ "$GLOBAL" -eq 1 ]; then
  TARGET="$HOME/.config/opencode/skills/ibcs-standards"
fi

# --force deletes the target, so only a folder named exactly ibcs-standards may be used.
target_trimmed="$TARGET"
while [ "${target_trimmed%[/\\]}" != "$target_trimmed" ]; do
  target_trimmed="${target_trimmed%[/\\]}"
done
target_leaf="${target_trimmed##*[/\\]}"
if [ "$target_leaf" != "ibcs-standards" ]; then
  echo "Target folder must be named ibcs-standards" >&2
  exit 2
fi
# Use the same trimmed path that passed the guard for every later operation, so
# a trailing slash cannot make rm/cp act on a symlink's target.
TARGET="$target_trimmed"

TMP="$(mktemp -d)"
cleanup() {
  rm -rf "$TMP"
}
trap cleanup EXIT

curl -fsSL "https://github.com/$REPO/archive/$REF.tar.gz" -o "$TMP/repo.tar.gz"
tar -xzf "$TMP/repo.tar.gz" -C "$TMP"

SOURCE_ROOT="$(find "$TMP" -maxdepth 1 -type d -name 'ibcs-standards-skill-*' | head -n 1)"
if [ -z "$SOURCE_ROOT" ]; then
  echo "The downloaded archive is empty." >&2
  exit 1
fi

SOURCE="$SOURCE_ROOT/.opencode/skills/ibcs-standards"
if [ ! -d "$SOURCE" ]; then
  echo "The skill folder was not found in the downloaded archive." >&2
  exit 1
fi

if [ -e "$TARGET" ] || [ -L "$TARGET" ]; then
  if [ "$FORCE" -eq 1 ]; then
    if [ -L "$TARGET" ]; then
      # Remove only the link itself, never the directory it points to.
      rm -f "$TARGET"
    else
      rm -rf "$TARGET"
    fi
  else
    echo "Target already exists: $TARGET. Re-run with --force to replace it." >&2
    exit 1
  fi
fi

mkdir -p "$(dirname "$TARGET")"
cp -R "$SOURCE" "$TARGET"
echo "Installed the IBCS skill to $TARGET"
