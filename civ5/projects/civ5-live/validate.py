#!/usr/bin/env python3
"""Maintenance checks for the recipe/skill layer; not part of known-operation execution."""

import importlib.util
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from civ5_live import ACTION_SEMANTICS, ROOT, MAX_LUA_BODY_BYTES, catalog, render


def semantic_problem(recipe):
    # Legacy observations predate the explicit snapshot classifications.
    observations = {"turn", "player.gold", "snapshot", "types.resolve", "identity",
                    "research.inspect", "production.inspect", "turn.blocking",
                    "frontend.selection", "frontend.saves", "frontend.installed", "frontend.active-mods"}
    readonly = recipe.get("classification") in {"READ_ONLY_SNAPSHOT", "STATE_OBSERVATION"} or recipe["id"] in observations
    value = recipe.get("action_semantics")
    required = not readonly and (recipe["kind"] == "lua" or recipe["id"] in {
        "gold.roundtrip", "frontend.start-modded", "game.start", "game.stop", "game.restart", "exit.confirm"})
    if (required and value not in ACTION_SEMANTICS) or (value is not None and value not in ACTION_SEMANTICS):
        return "missing/invalid action_semantics"
    if (recipe.get("classification") == "SCENARIO_SETUP") != (value == "SCENARIO_SETUP"):
        return "scenario classification/action_semantics mismatch"
    return None


def validate():
    problems = []
    corpus = json.loads((ROOT / "corpus.json").read_text())
    roots = {k: Path(v).expanduser() for k, v in corpus["roots"].items()}
    approved_project_roots = {
        "baseline/vox-populi/5.4.8", "game/Sid Meier's Civilization V", "game/Sid Meier's Civilization V SDK",
        "external/tooling/vox-deorum", "external/tooling/civ-v-linux-mcp", "external/tooling/civ5-mcp",
        "external/tooling/Verns-Civ5-VP-Toolkit", "external/tooling/universal-modder", "external/tooling/civ5-automation",
        "projects/vp-test-relay", "dirty-wip/crashlogs", "external/mods/InGame Editor+ (v 46)",
    }
    project = Path.home() / "civ5"
    for alias, path in roots.items():
        if not path.exists():
            problems.append("Missing corpus root: " + str(path))
        if path.is_relative_to(project) and str(path.relative_to(project)) not in approved_project_roots:
            problems.append("Unapproved corpus root: " + str(path))
    if roots["vp"] != project / "baseline/vox-populi/5.4.8":
        problems.append("Wrong current VP authority")
    head = subprocess.check_output(["git", "-C", str(roots["vp"]), "rev-parse", "HEAD"], text=True).strip()
    if head != corpus["vp_commit"]:
        problems.append("VP source revision changed; review recipe evidence")
    if subprocess.check_output(["git", "-C", str(roots["vp"]), "status", "--porcelain"], text=True):
        problems.append("Current authoritative VP checkout is no longer clean")

    provenance = json.loads((ROOT / "helper-sources.json").read_text())["repositories"]
    for origin, source in provenance.items():
        directory = roots[origin]
        license_file = directory / source["license_file"]
        if not license_file.is_file() or hashlib.sha256(license_file.read_bytes()).hexdigest() != source["license_sha256"]:
            problems.append(origin + ": reviewed license changed or disappeared")
        for selection in source["selected"]:
            path = directory / selection["path"]
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != selection["sha256"]:
                problems.append(origin + ": selected source changed; review provenance: " + str(path))
            elif any(symbol not in path.read_text(encoding="utf-8-sig", errors="replace") for symbol in selection["symbols"]):
                problems.append(origin + ": selected source symbol missing: " + str(path))

    spec = importlib.util.spec_from_file_location("relay_firetuner_budget", roots["relay"] / "firetuner_client.py")
    transport = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = transport
    spec.loader.exec_module(transport)  # defines classes; does not create a client/socket
    required = {"id", "kind", "vp_version", "prerequisites", "success", "wait", "failures", "evidence", "runtime", "mechanism"}
    ids = set()
    rendered = []
    for recipe in catalog():
        key = recipe["id"]
        if key in ids:
            problems.append("Duplicate recipe: " + key)
        ids.add(key)
        if not required <= recipe.keys():
            problems.append("Incomplete recipe: " + key)
        issue = semantic_problem(recipe)
        if issue:
            problems.append(key + ": " + issue)
        if recipe.get("reuse"):
            for origin in recipe["reuse"]["repositories"]:
                if provenance[origin]["mode"] != "ADAPTED_WITH_NOTICE":
                    problems.append(key + ": copying from a reference-only source")
            for field in ("inventory", "notices"):
                if not (ROOT / recipe["reuse"][field]).is_file():
                    problems.append(key + ": missing provenance/notice file")
        if recipe.get("classification") == "SCENARIO_SETUP":
            metadata = {"bypasses", "side_effects", "rollback", "scenario_verify"}
            if not metadata <= recipe.keys():
                problems.append(key + ": incomplete setup/bypass/rollback contract")
            if not (recipe.get("ige_adaptation") or recipe.get("implementation_origin")):
                problems.append(key + ": missing setup implementation origin")
            if recipe.get("runtime", {}).get("status") != "NOT_TESTED" and not recipe["runtime"].get("evidence"):
                problems.append(key + ": runtime claim lacks evidence")
            observation = next((r for r in catalog() if r["id"] == recipe.get("scenario_verify")), None)
            if not observation or observation.get("classification") != "STATE_OBSERVATION":
                problems.append(key + ": missing independent state observation")
            if not any(e["root"] == "vp" and e["label"] == "SOURCE_VERIFIED" for e in recipe["evidence"]):
                problems.append(key + ": setup requires current VP evidence")
            if recipe.get("ige_adaptation") and not any(e["root"] == "ige" and e["label"] == "REFERENCE_ONLY" for e in recipe["evidence"]):
                problems.append(key + ": missing IGE pattern provenance")
        if recipe.get("ui_verify"):
            observation = next((r for r in catalog() if r["id"] == recipe["ui_verify"]), None)
            if (recipe.get("classification") != "UI_ACTION" or recipe.get("visible") is not True
                    or not observation or observation.get("classification") != "STATE_OBSERVATION"
                    or observation.get("visible") is not False
                    or observation.get("states") != recipe.get("states")
                    or observation.get("parameters") != {}):
                problems.append(key + ": invalid independent UI observation contract")
        if recipe["runtime"].get("evidence") and not (ROOT / recipe["runtime"]["evidence"]).is_file():
            problems.append(key + ": missing runtime evidence")
        for evidence in recipe["evidence"]:
            path = roots[evidence["root"]] / evidence["path"]
            if not path.is_file():
                problems.append(key + ": missing evidence " + str(path))
            elif evidence["symbol"] not in path.read_text(encoding="utf-8-sig", errors="replace"):
                problems.append(key + ": source symbol missing: " + evidence["symbol"])
        if recipe["kind"] == "lua":
            params = {}
            for name, field in recipe["parameters"].items():
                if field.get("required"):
                    params[name] = field["choices"][0] if field.get("choices") else {"integer": max(1, field.get("minimum", 1)), "string": "EXAMPLE", "boolean": True}[field["type"]]
            try:
                source = render(recipe, params)
            except Exception as exc:
                problems.append(key + ": cannot render: " + str(exc))
                continue
            if "states" in recipe:
                source = 'assert(ContextPtr ~= nil and (%s)%s,"context changed");' % (
                    recipe["capability"], ' and not ContextPtr:IsHidden()' if recipe.get("visible", True) else ""
                ) + source
            if len(source.encode()) > MAX_LUA_BODY_BYTES:
                problems.append(key + ": guarded body too large")
            if len(transport._wrap_query(source).encode()) > transport.MAX_LUA_SOURCE_BYTES:
                problems.append(key + ": exceeds real FireTuner wrapped-command limit")
            if key.startswith(("scenario.", "snapshot.")):
                bindings = {"p": "Player", "u": "Unit", "c": "City", "q": "Plot", "t": "Team", "Game": "Game", "Map": "Map"}
                calls = re.findall(r'\b(p|u|c|q|t):([A-Z]\w*)\s*\(', source)
                calls += re.findall(r'\b(Game|Map)\.([A-Z]\w*)\s*\(', source)
                for owner, method in calls:
                    binding = roots["vp"] / ("CvGameCoreDLL_Expansion2/Lua/CvLua" + bindings[owner] + ".cpp")
                    if not re.search(r"\bMethod\(" + re.escape(method) + r"\)", binding.read_text()):
                        problems.append(key + ": no current registration for " + owner + ":" + method)
                if recipe.get("api_contract") is not None:
                    declared = {(a["class_name"], a["method"]) for a in recipe["api_contract"]}
                    actual = {(bindings[owner], method) for owner, method in calls}
                    if declared != actual:
                        problems.append(key + ": API provenance differs from rendered source calls")
                    if recipe.get("classification") != "READ_ONLY_SNAPSHOT":
                        problems.append(key + ": imported snapshot lost read-only classification")
                    if re.search(r':(?:Set|Change|Init|Kill|Push|Pop|Acquire|Convert|DoTask)\w*\s*\(', source):
                        problems.append(key + ": mutation call in a read-only snapshot")
            rendered.append((key, source))
    expected = {"states", "game.start", "game.stop", "game.restart", "exit.confirm", "frontend.start-modded", "wait.ingame", "turn", "player.gold", "snapshot", "types.resolve", "gold.roundtrip", "research.inspect", "research.queue", "production.inspect", "production.queue", "turn.end", "turn.wait"}
    if not expected <= ids:
        problems.append("Missing required recipes: " + str(expected - ids))
    if not {"scenario.player.resource.inspect", "scenario.player.resource.adjust"} <= ids:
        problems.append("Missing guarded player-resource operations")

    contexts = json.loads((ROOT / "ui-contexts.json").read_text())["contexts"]
    context_names = set()
    for name, entry in contexts.items():
        for key in [name] + entry.get("aliases", []):
            if key in context_names:
                problems.append("Duplicate context name/alias: " + key)
            context_names.add(key)
        for source in entry["sources"]:
            for kind in ("lua", "xml"):
                ref = source[kind]
                path = roots[ref["root"]] / ref["path"]
                if not path.is_file():
                    problems.append(name + ": missing paired " + kind + " file: " + str(path))
        for action in entry["actions"]:
            if not set(action["recipes"]) <= ids:
                problems.append(name + ": unknown action recipe")

    skill_names = ["vp-live-test", "civ5-lua-research", "civ5-runtime-control", "vp-audit", "vp-db-validation", "vp-final-verification", "vp-modmod", "vp-upstream-change"]
    documents = list(ROOT.glob("*.md"))
    documents += list((ROOT / "docs").glob("*.md"))
    references = Path.home() / ".codex/references/civ5"
    documents += list(references.glob("*.md"))
    if not (references / "source-map.md").is_file():
        problems.append("Source map not installed")
    for name in skill_names:
        path = Path.home() / ".codex/skills" / name / "SKILL.md"
        if not path.is_file():
            problems.append("Missing workflow skill: " + name)
            continue
        text = path.read_text()
        documents.append(path)
        if re.search(r"(?<!baseline/)vox-populi(?:/|`)", text):
            problems.append("Stale checkout pointer in skill: " + name)
        if re.search(r"(?:~/|\$HOME/|/home/[^/]+/)work/vp(?:/|[`\s]|$)", text):
            problems.append("Obsolete workspace pointer in skill: " + name)
        if name in skill_names[:3] and "../../references/civ5/source-map.md" not in text:
            problems.append("Source map not discoverable from " + name)
        if ".codex/Civ5DebugDatabase.db" in text or ".codex/references/VP_Modding_Guide.txt" in text:
            problems.append("Obsolete reference path in " + name)
    for doc in documents:
        text = doc.read_text()
        for raw in re.findall(r'\]\((<[^>]+>|[^)\s]+)\)', text):
            target = raw.strip("<>")
            if target.startswith(("http:", "https:", "#", "plugin:", "app:")):
                continue
            target = target.split("#", 1)[0]
            target = re.sub(r":\d+$", "", target)
            path = Path(target).expanduser()
            if not path.is_absolute():
                path = doc.parent / path
            if not path.exists():
                problems.append(str(doc) + ": broken link " + raw)
        for line in text.splitlines():
            if re.search(r"\b(rg|find)\b", line) and re.search(r'(?:~/civ5|\$HOME/civ5|' + re.escape(str(project)) + r')["`\s]*$', line.strip()):
                problems.append(str(doc) + ": broad workspace search example")

    compiler = shutil.which("luac5.1")
    if compiler:
        with tempfile.TemporaryDirectory(prefix="civ5-lua-check-") as temp:
            for key, source in rendered:
                path = Path(temp) / (key + ".lua")
                path.write_text(source)
                result = subprocess.run([compiler, "-p", str(path)], capture_output=True, text=True)
                if result.returncode:
                    problems.append(key + ": Lua 5.1 syntax: " + result.stderr)
    report = {
        "status": "FAIL" if problems else "STATIC_VALIDATED",
        "recipes": len(ids), "lua_templates": len(rendered),
        "source_revision": head,
        "lua51_compilation": "passed" if compiler else "NOT_TESTED: luac5.1 unavailable",
        "problems": problems,
    }
    print(json.dumps(report, indent=2))
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(validate())
