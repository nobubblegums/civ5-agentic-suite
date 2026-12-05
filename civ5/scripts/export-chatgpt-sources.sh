#!/usr/bin/env bash
set -euo pipefail

# export-chatgpt-sources.sh
#
# Export canonical Vox Populi / Civ5 Codex and civ5-live sources into a flat,
# upload-friendly directory for the ChatGPT Project.
#
# Canonical sources are never modified.
# Python 3 rewrites links between exported Markdown files for the flat layout.
#
# Default roots:
#   Codex:     ~/.codex
#   VP:        ~/civ5
#   civ5-live: ~/civ5/projects/civ5-live
#
# Default output:
#   ~/civ5/chatgpt-sources/generated/
#
# Environment overrides:
#   CODEX_HOME=/path/to/.codex
#   VP_ROOT=/path/to/civ5
#   VP_CHATGPT_EXPORT_ROOT=/path/to/output-parent
#
# Skill policy:
#   - AGENTS.md is exported from its fixed canonical path.
#   - Every <skill>/SKILL.md under ~/.codex/skills is discovered automatically.
#   - SKILL_INCLUDE may optionally restrict discovery.
#   - SKILL_EXCLUDE removes matching skills.
#   - Exclusion wins over inclusion.
#
# Edit SKILL_EXCLUDE below to omit OpenAI/default/unrelated skills.
# Entries use shell glob syntax, for example:
#   "pdfs"
#   "slides"
#   "openai-*"
#   "*-router"
#
# The generated directory is replaced atomically after a successful export,
# so files removed from the canonical/export set do not linger as stale copies.

CODEX_ROOT="${CODEX_HOME:-$HOME/.codex}"
VP_ROOT="${VP_ROOT:-$HOME/civ5}"
LIVE_ROOT="$VP_ROOT/projects/civ5-live"

EXPORT_ROOT="${VP_CHATGPT_EXPORT_ROOT:-$VP_ROOT/chatgpt-sources}"
OUT="$EXPORT_ROOT/generated"

# ---------------------------------------------------------------------------
# Skill export policy
# ---------------------------------------------------------------------------

# Empty = consider every discovered skill.
SKILL_INCLUDE=(
)

# Exclusion wins over inclusion.
#
# Add the exact directory names (or shell-glob patterns) of default OpenAI
# skills you do not want mirrored into the ChatGPT Project.
SKILL_EXCLUDE=(
	.system
    # Examples:
    # "pdfs"
    # "slides"
    # "spreadsheets"
    # "docs"
    # "openai-*"
)

# ---------------------------------------------------------------------------
# Fixed source policy
# ---------------------------------------------------------------------------
#
# Record format:
#   source_path|export_filename|required_or_optional|category
#
# Keep this list explicit. Do not replace it with broad recursive copying.
#
# civ5-live implementation internals such as lua/, tests/, validation/, and
# relay source are deliberately not exported here. Add a file only if normal
# VP ChatGPT sessions benefit from having it available.

SOURCES=(
    "$CODEX_ROOT/AGENTS.md|codex__AGENTS.md|required|Codex policy"

    "$CODEX_ROOT/references/civ5/lookup.md|reference__civ5-lookup.md|required|Reference"
    "$CODEX_ROOT/references/civ5/source-map.md|reference__civ5-source-map.md|required|Reference"
    "$CODEX_ROOT/skills/civ5-knowledge-capture/references/candidate-format.md|reference__civ5-candidate-format.md|required|Reference"
    "$CODEX_ROOT/vp_references/VP_Modding_Guide.txt|reference__VP_Modding_Guide.txt|required|Reference"

    "$LIVE_ROOT/CIV5_LIVE_CAPABILITIES.md|civ5-live__CIV5_LIVE_CAPABILITIES.md|optional|civ5-live"
    "$LIVE_ROOT/README.md|civ5-live__README.md|required|civ5-live"
    "$LIVE_ROOT/recipes.json|civ5-live__recipes.json|required|civ5-live"
    "$LIVE_ROOT/ui-contexts.json|civ5-live__ui-contexts.json|required|civ5-live"
    "$LIVE_ROOT/helper-sources.json|civ5-live__helper-sources.json|required|civ5-live"
    "$LIVE_ROOT/corpus.json|civ5-live__corpus.json|required|civ5-live"
    "$LIVE_ROOT/civ5_live.py|civ5-live__civ5_live.py|required|civ5-live"
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

matches_any_pattern() {
    local value="$1"
    shift || true

    local pattern
    for pattern in "$@"; do
        [[ "$value" == $pattern ]] && return 0
    done

    return 1
}

should_export_skill() {
    local skill="$1"

    if (( ${#SKILL_INCLUDE[@]} > 0 )); then
        matches_any_pattern "$skill" "${SKILL_INCLUDE[@]}" || return 1
    fi

    if (( ${#SKILL_EXCLUDE[@]} > 0 )); then
        matches_any_pattern "$skill" "${SKILL_EXCLUDE[@]}" && return 1
    fi

    return 0
}

display_path() {
    local p="$1"

    if [[ "$p" == "$HOME/"* ]]; then
        printf '~/%s' "${p#"$HOME/"}"
    else
        printf '%s' "$p"
    fi
}

sanitize_export_name() {
    local name="$1"
    name="${name//\//__}"
    name="${name// /_}"
    printf '%s' "$name"
}

rewrite_export_links() {
    local src="$1" dest="$2"

    # Only references to explicitly exported files change; keep other targets
    # and fragments intact. Work on the staged copy, never the canonical source.
    python3 - "$src" "$dest" "${SOURCES[@]}" <<'PY'
from pathlib import Path
import re
import sys
from urllib.parse import unquote

source, target = map(Path, sys.argv[1:3])
export_names = {}
for spec in sys.argv[3:]:
    path, name, _, _ = spec.split("|", 3)
    path = Path(path)
    if path.is_file():
        export_names[path.resolve()] = name

def replace_link(match):
    raw = match.group(2)
    angled = raw.startswith("<") and raw.endswith(">")
    href = raw[1:-1] if angled else raw
    if href.startswith("#") or re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", href):
        return match.group(0)
    path, separator, fragment = href.partition("#")
    path = Path(unquote(path)).expanduser()
    if not path.is_absolute():
        path = source.parent / path
    name = export_names.get(path.resolve())
    if name is None:
        return match.group(0)
    href = name + separator + fragment
    if angled:
        href = "<" + href + ">"
    return match.group(1) + href + match.group(3)

original = target.read_bytes().decode("utf-8")
rewritten = re.sub(r"(\]\()(<[^>]+>|[^)\s]+)(\))", replace_link, original)
if rewritten != original:
    target.write_bytes(rewritten.encode("utf-8"))
PY
}

EXPORTED_SKILLS=()
EXCLUDED_SKILLS=()

discover_skills() {
    local skills_root="$CODEX_ROOT/skills"
    local skill_file skill_name safe_name dest

    if [[ ! -d "$skills_root" ]]; then
        echo "ERROR: skills directory missing: $skills_root" >&2
        return 1
    fi

    while IFS= read -r -d '' skill_file; do
        skill_name="$(basename "$(dirname "$skill_file")")"

        if ! should_export_skill "$skill_name"; then
            EXCLUDED_SKILLS+=("$skill_name")
            continue
        fi

        safe_name="$(sanitize_export_name "$skill_name")"
        dest="skill__${safe_name}.md"

        SOURCES+=(
            "$skill_file|$dest|required|Codex skill"
        )
        EXPORTED_SKILLS+=("$skill_name")
    done < <(
        find "$skills_root" \
            -mindepth 2 \
            -maxdepth 2 \
            -type f \
            -name 'SKILL.md' \
            -print0 |
        sort -z
    )
}

# ---------------------------------------------------------------------------
# Discovery
# ---------------------------------------------------------------------------

discover_skills

# ---------------------------------------------------------------------------
# Stage export
# ---------------------------------------------------------------------------

mkdir -p "$EXPORT_ROOT"

STAGE="$(mktemp -d "$EXPORT_ROOT/.generated.XXXXXX")"

cleanup() {
    if [[ -n "${STAGE:-}" && -d "$STAGE" ]]; then
        rm -rf "$STAGE"
    fi
}
trap cleanup EXIT

required_missing=0
optional_missing=0
copied=0

manifest_tmp="$STAGE/SOURCE_MANIFEST.md"

generated_at="$(date --iso-8601=seconds)"

cat > "$manifest_tmp" <<EOF
# Vox Populi ChatGPT Project Source Manifest

**GENERATED FILE — DO NOT EDIT MANUALLY**

Generated: $generated_at

These files are mirrors of canonical local sources used by the Vox Populi
development environment. The generated copies exist only for ChatGPT Project
context. Canonical local files remain authoritative.
Markdown links between exported files use their flat export filenames;
canonical sources are unchanged.

## Canonical roots

- Codex: \`$(display_path "$CODEX_ROOT")\`
- VP workspace: \`$(display_path "$VP_ROOT")\`
- civ5-live: \`$(display_path "$LIVE_ROOT")\`

## Authority / usage

- ChatGPT Project Instructions provide project-wide routing and authority rules.
- \`codex__AGENTS.md\` and relevant \`skill__*.md\` files describe current
  Codex policy and workflows.
- \`civ5-live__CIV5_LIVE_CAPABILITIES.md\` is the preferred entry point for
  designing normal live Civ V tests when present.
- Raw civ5-live files are available for exact recipe contracts or implementation
  details when needed.
- Historical project chats are contextual evidence, not authoritative policy
  when they conflict with current exported sources.
- Regenerate these copies from canonical files rather than editing them.

## Exported files

| Exported file | Category | Canonical path | Export bytes | Source SHA256 | Export SHA256 |
|---|---|---|---:|---|---|
EOF

declare -A DEST_SEEN=()

for spec in "${SOURCES[@]}"; do
    IFS='|' read -r src dest requirement category <<< "$spec"

    if [[ -n "${DEST_SEEN[$dest]:-}" ]]; then
        echo "ERROR: duplicate export filename: $dest" >&2
        echo "  first: ${DEST_SEEN[$dest]}" >&2
        echo "  again: $src" >&2
        exit 1
    fi
    DEST_SEEN["$dest"]="$src"

    if [[ ! -f "$src" ]]; then
        if [[ "$requirement" == "required" ]]; then
            printf 'ERROR: required source missing: %s\n' "$src" >&2
            required_missing=$((required_missing + 1))
        else
            printf 'WARN: optional source missing: %s\n' "$src" >&2
            optional_missing=$((optional_missing + 1))
        fi
        continue
    fi

    cp -- "$src" "$STAGE/$dest"
    if [[ "$src" == *.md ]]; then
        rewrite_export_links "$src" "$STAGE/$dest"
    fi

    source_sha="$(sha256sum "$src" | awk '{print $1}')"
    export_sha="$(sha256sum "$STAGE/$dest" | awk '{print $1}')"
    bytes="$(stat -c '%s' "$STAGE/$dest")"
    pretty_src="$(display_path "$src")"

    printf '| `%s` | %s | `%s` | %s | `%s` | `%s` |\n' \
        "$dest" "$category" "$pretty_src" "$bytes" "$source_sha" "$export_sha" \
        >> "$manifest_tmp"

    copied=$((copied + 1))
done

if (( required_missing > 0 )); then
    echo >&2
    echo "Export aborted: $required_missing required source(s) missing." >&2
    exit 1
fi

{
    echo
    echo "## Skill discovery"
    echo

    echo "### Exported skills"
    echo
    if (( ${#EXPORTED_SKILLS[@]} > 0 )); then
        for skill in "${EXPORTED_SKILLS[@]}"; do
            echo "- \`$skill\`"
        done
    else
        echo "_None._"
    fi

    echo
    echo "### Excluded skills"
    echo
    if (( ${#EXCLUDED_SKILLS[@]} > 0 )); then
        for skill in "${EXCLUDED_SKILLS[@]}"; do
            echo "- \`$skill\`"
        done
    else
        echo "_None._"
    fi

    echo
    echo "## Deliberately excluded content"
    echo
    echo "This export intentionally does not recursively mirror:"
    echo
    echo "- Codex session history or logs;"
    echo "- authentication tokens or secrets;"
    echo "- discovery pending/archive working state;"
    echo "- SQLite databases;"
    echo "- civ5-live Lua implementation templates;"
    echo "- civ5-live tests and fixtures;"
    echo "- historical validation output;"
    echo "- relay implementation;"
    echo "- arbitrary files merely because they exist under a source root."
    echo
    echo "Supply those separately only when a task specifically requires them."
    echo
    echo "## Synchronization"
    echo
    echo "Run the exporter again after canonical policy/tooling changes, then replace"
    echo "the corresponding files in the ChatGPT Project."
    echo
    echo "Source SHA256 identifies the canonical input; Export SHA256 verifies the"
    echo "upload copy after Markdown link rewriting."
} >> "$manifest_tmp"

# Replace previous export only after the new export is complete.
OLD_OUT=""
if [[ -e "$OUT" ]]; then
    OLD_OUT="$EXPORT_ROOT/.generated.previous.$$"
    mv "$OUT" "$OLD_OUT"
fi

if mv "$STAGE" "$OUT"; then
    STAGE=""
    if [[ -n "$OLD_OUT" && -e "$OLD_OUT" ]]; then
        rm -rf "$OLD_OUT"
    fi
else
    echo "ERROR: failed to install generated export." >&2

    if [[ -n "$OLD_OUT" && -e "$OLD_OUT" ]]; then
        mv "$OLD_OUT" "$OUT"
    fi

    exit 1
fi

echo
echo "ChatGPT Project source export complete."
echo "Output: $OUT"
echo "Files copied: $copied"

if (( optional_missing > 0 )); then
    echo "Optional files not present: $optional_missing"
fi

echo
echo "Skills exported:"
if (( ${#EXPORTED_SKILLS[@]} > 0 )); then
    printf '  %s\n' "${EXPORTED_SKILLS[@]}"
else
    echo "  (none)"
fi

echo
echo "Skills excluded:"
if (( ${#EXCLUDED_SKILLS[@]} > 0 )); then
    printf '  %s\n' "${EXCLUDED_SKILLS[@]}"
else
    echo "  (none)"
fi

echo
echo "Upload the generated files from:"
echo "  $OUT"
