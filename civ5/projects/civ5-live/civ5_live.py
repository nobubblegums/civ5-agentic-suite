#!/usr/bin/env python3
"""Recipe runner for the existing authenticated Windows relay. Standard library only."""

from __future__ import annotations

import argparse
import ipaddress
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request


ROOT = Path(__file__).resolve().parent
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_LUA_BODY_BYTES = 1500  # leaves room for the existing FireTuner query wrapper
TRANSITION_ERRORS = {
    "FIRETUNER_STATE_UNAVAILABLE", "FIRETUNER_STATE_NOT_FOUND",
    "FIRETUNER_UNAVAILABLE", "FIRETUNER_TIMEOUT", "FIRETUNER_PROTOCOL_ERROR",
}
LOGS = {"lua", "database", "xml", "connection", "connection-pipe"}
ACTION_SEMANTICS = {"HUMAN_SEMANTIC", "DIRECT_GAMEPLAY_API", "TEST_INSTRUMENTATION", "SCENARIO_SETUP"}
# Observations predating the catalog's explicit observation classifications.
LEGACY_OBSERVATIONS = {
    "turn", "player.gold", "snapshot", "types.resolve", "identity",
    "research.inspect", "production.inspect", "turn.blocking", "frontend.selection",
    "frontend.saves", "frontend.installed", "frontend.active-mods",
}


class LiveError(RuntimeError):
    def __init__(self, code, message, details=None):
        super().__init__(message)
        self.code = code
        self.details = details


class BatchPlanError(LiveError):
    def __init__(self, error, step):
        super().__init__(error.code, str(error), error.details)
        self.step = step


def batch_failure(phase, error, completed=None, step=None):
    return {"success": False, "phase": phase, "completed": completed or [],
            "failed_step": getattr(error, "step", step),
            "error": {"code": error.code, "message": str(error), "details": error.details}}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def token_from_environment():
    if "VP_RELAY_TOKEN" in os.environ:
        token = os.environ["VP_RELAY_TOKEN"]
    else:
        try:
            token = (Path.home() / ".config/vp-test/token").read_text().strip()
        except OSError as exc:
            raise LiveError("TOKEN_MISSING", "Cannot read ~/.config/vp-test/token") from exc
    if not token or any(ord(c) < 33 or ord(c) > 126 for c in token):
        raise LiveError("TOKEN_INVALID", "The relay token is empty or contains invalid header characters")
    return token


def windows_host():
    try:
        routes = subprocess.check_output(
            ["ip", "-4", "route", "show", "default"], text=True, timeout=3
        ).splitlines()
        words = routes[0].split()
        return str(ipaddress.IPv4Address(words[words.index("via") + 1]))
    except (OSError, subprocess.SubprocessError, IndexError, ValueError) as exc:
        raise LiveError("HOST_DISCOVERY_FAILED", "Cannot discover the Windows host from the WSL default route") from exc


class Relay:
    def __init__(self, timeout=10, *, host=None, token=None, opener=None):
        # No URL/host/port CLI options. The injected arguments are test seams.
        self._token = token_from_environment() if token is None else token
        self._base = "http://%s:8765" % ipaddress.IPv4Address(host or windows_host())
        self.timeout = timeout
        self._opener = opener or urllib.request.build_opener(
            urllib.request.ProxyHandler({}), NoRedirect()
        )

    def _request(self, path, body=None, post=False):
        headers = {"Authorization": "Bearer " + self._token, "Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        elif post:
            data = b""
        req = urllib.request.Request(self._base + path, data=data, headers=headers, method="POST" if post else "GET")
        try:
            with self._opener.open(req, timeout=self.timeout) as response:
                payload = response.read(MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as exc:
            payload = exc.read(MAX_RESPONSE_BYTES + 1)
            try:
                error = json.loads(payload).get("error", {})
            except (ValueError, AttributeError):
                error = {}
            raise LiveError(error.get("code", "RELAY_HTTP_ERROR"), error.get("message", "Relay HTTP %s" % exc.code)) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LiveError("RELAY_UNREACHABLE", "The existing relay on TCP 8765 did not respond") from exc
        if len(payload) > MAX_RESPONSE_BYTES:
            raise LiveError("RESPONSE_TOO_LARGE", "Relay response exceeded the client limit")
        try:
            result = json.loads(payload)
        except ValueError as exc:
            raise LiveError("INVALID_RESPONSE", "Relay returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise LiveError("INVALID_RESPONSE", "Relay response must be an object")
        if result.get("success") is False:
            error = result.get("error", {})
            raise LiveError(error.get("code", "RELAY_ERROR"), error.get("message", "Relay operation failed"))
        return result

    def health(self):
        return self._request("/health")

    def require_firetuner(self, connected=True):
        health = self.health()
        if health.get("backend") != "firetuner":
            raise LiveError("WRONG_BACKEND", "This workflow requires backend firetuner; no fallback is allowed")
        ft = health.get("firetuner", {})
        if connected and not (ft.get("connected") and ft.get("session_ready", ft.get("connected"))):
            raise LiveError("FIRETUNER_NOT_READY", "FireTuner has no connected, handshaken session", ft)
        return health

    def states(self):
        result = self._request("/firetuner/states")
        if result.get("backend") != "firetuner":
            raise LiveError("WRONG_BACKEND", "State discovery requires the FireTuner backend")
        return result

    def lua(self, script, *, state=None, state_id=None):
        body = {"script": script}
        if state is not None:
            body["state"] = state
        if state_id is not None:
            body["state_id"] = state_id
        return self._request("/lua", body, post=True).get("result")

    def game(self, action):
        if action not in {"status", "start", "stop", "restart"}:
            raise LiveError("INVALID_ACTION", "Unknown fixed lifecycle operation")
        return self._request("/game/" + action, post=action != "status")

    def logs(self, name, cursor=None):
        if name not in LOGS:
            raise LiveError("INVALID_LOG", "Unknown whitelisted log name")
        if cursor is not None and (type(cursor) is not int or cursor < 0):
            raise LiveError("INVALID_CURSOR", "Cursor must be a nonnegative byte offset")
        return self._request("/logs/" + name + ("?cursor=%d" % cursor if cursor is not None else ""))


def lua_literal(value):
    if value is None:
        return "nil"
    if type(value) is bool:
        return "true" if value else "false"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(value):
            raise LiveError("INVALID_PARAMETER", "Non-finite Lua number")
        return str(value)
    if isinstance(value, str):
        # Lua 5.1 has decimal byte escapes, not JSON's \u escapes.
        return '"' + "".join(
            chr(b) if 32 <= b < 127 and b not in (34, 92) else "\\%03d" % b
            for b in value.encode("utf-8")
        ) + '"'
    raise LiveError("INVALID_PARAMETER", "Unsupported recipe parameter type")


def catalog():
    return json.loads((ROOT / "recipes.json").read_text())["recipes"]


def context_info(name=None):
    """Offline path/action lookup; never creates a relay or probes Lua globals."""
    index = json.loads((ROOT / "ui-contexts.json").read_text())
    if name is None:
        return {"contexts": sorted(index["contexts"]), "lookup": index["lookup"]}
    matches = [(key, entry) for key, entry in index["contexts"].items()
               if name == key or name in entry.get("aliases", [])]
    if not matches:
        raise LiveError("UNKNOWN_CONTEXT", "No recorded context; use states, then inspect its exact Lua/XML pair")
    key, entry = matches[0]
    roots = json.loads((ROOT / "corpus.json").read_text())["roots"]
    for source in entry["sources"]:
        for kind in ("lua", "xml"):
            ref = source[kind]
            ref["absolute_path"] = str(Path(roots[ref["root"]]).expanduser() / ref["path"])
    recipes = {r["id"]: r for r in catalog()}
    for action in entry["actions"]:
        action["runtime"] = {rid: recipes[rid]["runtime"] for rid in action["recipes"]}
        action["action_semantics"] = {rid: recipes[rid].get("action_semantics") for rid in action["recipes"]}
    return {"context": key, "requested": name, "authority": index["authority"], **entry}


def parameter_values(recipe, params, *, deferred=()):
    """Validate supplied/defaulted values; batch preflight may defer explicit refs."""
    specs = recipe.get("parameters", {})
    unknown = set(params) - set(specs)
    if unknown:
        raise LiveError("INVALID_PARAMETER", "Unknown parameters: " + ", ".join(sorted(unknown)))
    values = {}
    for name, spec in specs.items():
        if name in deferred and name in params:
            continue
        value = params.get(name, spec.get("default"))
        if value is None and spec.get("required"):
            raise LiveError("INVALID_PARAMETER", "Missing parameter: " + name)
        if value is not None:
            expected = {"integer": int, "boolean": bool, "string": str}[spec["type"]]
            if type(value) is not expected:
                raise LiveError("INVALID_PARAMETER", name + " has the wrong type")
            if expected is int and not -2147483648 <= value <= 2147483647:
                raise LiveError("INVALID_PARAMETER", name + " exceeds the 32-bit Lua API range")
            if expected is str and len(value.encode("utf-8")) > 256:
                raise LiveError("INVALID_PARAMETER", name + " is too long")
            if expected is int and (value < spec.get("minimum", -2147483648) or value > spec.get("maximum", 2147483647)):
                raise LiveError("INVALID_PARAMETER", name + " is outside the recipe's range")
            if "choices" in spec and value not in spec["choices"]:
                raise LiveError("INVALID_PARAMETER", name + " is not an allowed value")
        values[name] = value
    if recipe.get("id") == "scenario.player.resource.adjust":
        if values.get("delta") == 0:
            raise LiveError("INVALID_PARAMETER", "delta must be nonzero")
        if {"expected_total", "delta"} <= values.keys() and abs(values["expected_total"] + values["delta"]) > 1000000:
            raise LiveError("INVALID_PARAMETER", "Resulting resource total is outside the recipe's range")
    return values


def render(recipe, params, *, deferred=()):
    values = parameter_values(recipe, params, deferred=deferred)
    # During batch preflight, omit unresolved declarations. This is a source-size
    # lower bound, never executable input or a guessed replacement value.
    prefix = "local P={" + ",".join('["%s"]=%s' % (k, lua_literal(v)) for k, v in values.items()) + "};\n"
    if recipe.get("classification") == "SCENARIO_SETUP":
        prefix += 'assert(not Game.IsNetworkMultiPlayer(),"single-player setup only");assert(Game.GetPausePlayer()==-1,"game paused/loading");\n'
    source = prefix + "".join((ROOT / path).read_text() + "\n" for path in recipe.get("fragments", []))
    source += (ROOT / recipe["template"]).read_text()
    if len(source.encode("utf-8")) > MAX_LUA_BODY_BYTES:
        raise LiveError("SCRIPT_TOO_LARGE", "Recipe exceeds the existing FireTuner source budget")
    return source


def batch_reference(value, index, parameter):
    """Recognize only a whole parameter value of the form {$ref: {step, path}}."""
    if not isinstance(value, dict) or "$ref" not in value:
        return None
    ref = value["$ref"]
    if (set(value) != {"$ref"} or not isinstance(ref, dict) or set(ref) != {"step", "path"}
            or type(ref["step"]) is not int or not 1 <= ref["step"] < index
            or not isinstance(ref["path"], list) or not ref["path"]
            or any(not (isinstance(key, str) or (type(key) is int and key >= 0)) for key in ref["path"])):
        raise LiveError("INVALID_BATCH_REFERENCE", "Use an earlier one-based step and a nonempty path of object keys or nonnegative array indices",
                        {"parameter": parameter, "reference": value})
    return ref


def batch_reference_value(ref, completed, parameter):
    details = {"parameter": parameter, "reference": {"$ref": ref}}
    if not 1 <= ref["step"] <= len(completed):
        raise LiveError("INVALID_BATCH_REFERENCE", "Reference source has not completed successfully", details)
    value = completed[ref["step"] - 1]["result"]
    for offset, key in enumerate(ref["path"]):
        if isinstance(value, dict) and isinstance(key, str) and key in value:
            value = value[key]
        elif isinstance(value, list) and type(key) is int and 0 <= key < len(value):
            value = value[key]
        else:
            raise LiveError("INVALID_BATCH_REFERENCE", "Reference path is missing or does not match the result container",
                            {**details, "path_offset": offset})
    return value


class Runner:
    def __init__(self, relay, *, clock=time.monotonic, sleep=time.sleep):
        self.relay = relay
        self.recipes = {r["id"]: r for r in catalog()}
        self.clock = clock
        self.sleep = sleep
        self.trace = []

    def frontend_state(self, recipe):
        found = []
        for state in self.relay.states().get("states", []):
            if state["name"] not in recipe["states"]:
                continue
            probe = 'return ContextPtr ~= nil and (%s) and %s' % (
                recipe["capability"], "not ContextPtr:IsHidden()" if recipe.get("visible", True) else "true"
            )
            try:
                if self.relay.lua(probe, state_id=state["id"]) is True:
                    found.append(state["id"])
            except LiveError as exc:
                if exc.code not in TRANSITION_ERRORS:
                    raise
        if len(found) != 1:
            raise LiveError("CONTEXT_NOT_READY" if not found else "AMBIGUOUS_CONTEXT", recipe["id"] + " needs exactly one matching context", found)
        return found[0]

    def prepare(self, recipe_id, params=None, *, deferred=()):
        """Shared offline dispatch, parameter and source-budget checks."""
        if recipe_id not in self.recipes:
            raise LiveError("UNKNOWN_RECIPE", "Use list/show to select a recorded recipe")
        recipe = self.recipes[recipe_id]
        if recipe.get("execution_policy") == "research-only":
            raise LiveError(
                "RESEARCH_ONLY_RECIPE",
                "This candidate is not a verified automatic operation; read its recorded evidence before any further live probe",
                {"recipe": recipe_id, "runtime": recipe["runtime"]},
            )
        if recipe["kind"] != "lua":
            raise LiveError("WORKFLOW_RECIPE", "Use the command in this recipe's mechanism field")
        source = render(recipe, params or {}, deferred=deferred)
        if recipe_id == "ui.discussion.resolve" and (params or {}).get("action") == "decline" and (params or {}).get("authorize_decline") is not True:
            raise LiveError("UI_AUTHORIZATION_REQUIRED", "Friendship decline requires authorize_decline=true")
        if recipe.get("state") != "InGame":
            # Runtime context discovery still happens immediately before dispatch.
            guard = 'assert(ContextPtr ~= nil and (%s)%s,"context changed");' % (
                recipe["capability"], ' and not ContextPtr:IsHidden()' if recipe.get("visible", True) else ""
            )
            source = guard + source
            if len(source.encode("utf-8")) > MAX_LUA_BODY_BYTES:
                raise LiveError("SCRIPT_TOO_LARGE", "Guarded recipe exceeds the FireTuner source budget")
        return recipe, source

    def validate_batch(self, plan):
        """Check all static inputs and reference syntax without contacting the game."""
        if not isinstance(plan, list) or not plan:
            raise LiveError("INVALID_BATCH_PLAN", "Batch must be a nonempty JSON array")
        for index, item in enumerate(plan, 1):
            step = {"index": index, "input": item}
            try:
                if (not isinstance(item, dict) or set(item) - {"recipe", "params"}
                        or not isinstance(item.get("recipe"), str)
                        or not isinstance(item.get("params", {}), dict)
                        or any(not isinstance(k, str) for k in item.get("params", {}))):
                    raise LiveError("INVALID_BATCH_PLAN", "Each step needs recipe (string) and optional params (object), with no other fields")
                step = {"index": index, "recipe": item["recipe"], "params": item.get("params", {})}
                deferred = set()
                for name, value in step["params"].items():
                    if batch_reference(value, index, name) is not None:
                        if name in {"authorize_decline", "disposable"} or (step["recipe"] == "ui.discussion.resolve" and name == "action"):
                            raise LiveError("INVALID_BATCH_REFERENCE", "Authorization and diplomacy response choices must be literal",
                                            {"parameter": name, "reference": value})
                        deferred.add(name)
                recipe, _ = self.prepare(step["recipe"], step["params"], deferred=deferred)
                if recipe.get("execution_policy", "normal") != "normal":
                    raise LiveError("BATCH_POLICY_BLOCKED", "Batch requires normal execution policy")
                observation = (recipe.get("classification") in {"READ_ONLY_SNAPSHOT", "STATE_OBSERVATION"}
                               or recipe["id"] in LEGACY_OBSERVATIONS)
                if not (observation and not recipe.get("action_semantics")) and not (recipe.get("verify") or recipe.get("scenario_verify") or recipe.get("ui_verify")):
                    raise LiveError("BATCH_UNVERIFIABLE_RECIPE", "Batch mutations require an existing independent Runner postcondition check")
            except LiveError as exc:
                raise BatchPlanError(exc, step) from exc

    def run_batch(self, plan):
        """Run each prevalidated operation once; retain partial results on failure."""
        try:
            self.validate_batch(plan)
        except LiveError as exc:
            return batch_failure("validation", exc)
        completed = []
        for index, item in enumerate(plan, 1):
            step = {"index": index, "recipe": item["recipe"], "params": item.get("params", {})}
            trace_start = len(self.trace)
            try:
                refs = {name: ref for name, value in step["params"].items()
                        if (ref := batch_reference(value, index, name)) is not None}
                params = step["params"]
                if refs:
                    params = step["resolved_params"] = {}
                    recipe = self.recipes[step["recipe"]]
                    for name, value in step["params"].items():
                        if name in refs:
                            value = batch_reference_value(refs[name], completed, name)
                            try:
                                parameter_values(recipe, {**step["params"], name: value}, deferred=set(recipe.get("parameters", {})) - {name})
                            except LiveError as exc:
                                raise LiveError("INVALID_BATCH_REFERENCE", str(exc),
                                                {"parameter": name, "reference": step["params"][name], "cause": exc.code}) from exc
                        params[name] = value
                result = self.run(step["recipe"], params)
                if not isinstance(result, dict) or result.get("success") is False:
                    raise LiveError("BATCH_INVALID_RESULT", "Recipe returned no verifiable result object", result)
                completed.append({**step, "result": result})
            except (Exception, KeyboardInterrupt) as exc:
                # Preserve progress even on malformed replies or local interruption.
                # Neither an uncertain write nor a failed read causes a replay.
                if not isinstance(exc, LiveError):
                    exc = LiveError("BATCH_INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "BATCH_EXECUTION_ERROR",
                                    "Batch stopped; inspect game state before further mutations",
                                    {"exception": type(exc).__name__, "message": str(exc)})
                if self.trace[trace_start:]:
                    step["trace"] = self.trace[trace_start:]
                return batch_failure("execution", exc, completed, step)
        return {"success": True, "phase": "execution", "completed": completed, "failed_step": None, "error": None}

    def observe_expected(self, recipe, result, *, ui=False):
        """One independent read; an uncertain write is never replayed."""
        prefix = "UI" if ui else "SCENARIO"
        if (not isinstance(result, dict) or not isinstance(result.get("observe"), dict)
                or not isinstance(result.get("expected"), dict) or not result["expected"]):
            raise LiveError(prefix + "_INVALID_RESULT",
                            ("UI action" if ui else "Setup") + " may have completed; no verifiable acknowledgement. Do not replay",
                            {"action": result})
        try:
            observed = self.run(recipe["ui_verify" if ui else "scenario_verify"], result["observe"])
        except LiveError as exc:
            details = {"action": result, "error": exc.code}
            if ui:
                details["details"] = exc.details
            raise LiveError(prefix + "_OBSERVATION_FAILED",
                            ("UI action" if ui else "Setup") + " may have completed; observation failed. Do not replay automatically",
                            details) from exc
        if not isinstance(observed, dict) or not all(key in observed and type(observed[key]) is type(value) and observed[key] == value
                   for key, value in result["expected"].items()):
            raise LiveError(prefix + "_VERIFICATION_FAILED", ("UI" if ui else "Setup") + " postcondition did not match; no automatic rollback or retry",
                            {"action": result, "observed": observed})
        if ui:
            return {"action": result, "observed": observed}
        return {"classification": "SCENARIO_SETUP", "action": result, "observed": observed,
                "warning": recipe["bypasses"], "rollback": recipe["rollback"]}

    def run(self, recipe_id, params=None, *, request_timeout=None):
        recipe, source = self.prepare(recipe_id, params)
        if recipe.get("state") == "InGame":
            result = self.relay.lua(source, state="InGame")
            if recipe.get("classification") == "READ_ONLY_SNAPSHOT":
                if (not isinstance(result, dict) or result.get("schema") != 1
                        or type(result.get("turn")) is not int or type(result.get("player")) is not int):
                    raise LiveError("INVALID_SNAPSHOT", "Snapshot must identify its schema, game turn and selected player")
            for field in recipe.get("list_fields", []):
                # Native helper encodes an empty Lua table as {}. Normalize
                # only fields declared as lists; preserve ordinary objects.
                if result.get(field) == {}:
                    result[field] = []
                if not isinstance(result.get(field), list):
                    raise LiveError("INVALID_SNAPSHOT", "Expected a list field: " + field)
            if recipe.get("scenario_verify"):
                return self.observe_expected(recipe, result)
            if recipe.get("verify"):
                if recipe_id == "unit.found-city-action":
                    def founding_state():
                        units = self.run("snapshot.units", {"player": result["player"], "after": result["unit"] - 1, "limit": 1})
                        cursor = -1
                        for _ in range(50):
                            cities = self.run("snapshot.cities", {"player": result["player"], "after": cursor, "limit": 50})
                            if units["turn"] != result["turn"] or cities["turn"] != result["turn"]:
                                raise LiveError("OBSERVATION_CONFLICT", "Turn changed after founding; inspect state without replaying")
                            city = next((c for c in cities["items"] if c["x"] == result["x"] and c["y"] == result["y"] and c["owner"] == result["player"]), None)
                            if city or not cities["more"]:
                                return {"city": city, "unit_consumed": not any(u["id"] == result["unit"] for u in units["items"])}
                            cursor = cities["next_after"]
                        raise LiveError("OBSERVATION_LIMIT", "City verification exceeded its page bound; inspect without replaying")
                    observed = self.wait(founding_state, lambda s: s["city"] is not None and s["unit_consumed"], 5, "independent founding verification")
                    return {"action": result, "observed": observed}
                observation_params = {"player": result["player"]}
                if "city" in result:
                    observation_params["city"] = result["city"]
                def observed_effect(s):
                    if recipe_id == "production.automation":
                        same_target = all(s.get(key) == result[key] for key in ("player", "city", "turn"))
                        queue_preserved = not result["before_queue"] or s["queue"] == result["before_queue"]
                        production_ready = not result["enabled"] or (bool(s["queue"]) and s.get("is_production") is True)
                        return same_target and s.get("enabled") is result["enabled"] and queue_preserved and production_ready
                    if recipe_id == "research.choose":
                        return s["turn"] == result["turn"] and s["current"] == result["id"] and any(t["id"] == result["id"] for t in s["queue"])
                    if recipe_id == "production.choose":
                        queue = [{"order": o["order"], "item": o["item"]} for o in s["queue"]]
                        return s["turn"] == result["turn"] and queue == result["before_queue"] + [{"order": result["order"], "item": result["id"]}]
                    if recipe_id == "research.queue":
                        present = any(t["id"] == result["id"] for t in s["queue"])
                        return present and ((params or {}).get("append", False) or s["current"] == result["id"])
                    present = any(o["item"] == result["id"] and o["order"] == result["order"] for o in s["queue"])
                    return present and ((params or {}).get("append", True) or s["building"] == result["id"])
                observed = self.wait(
                    lambda: self.run(recipe["verify"], observation_params), observed_effect, 5, "independent queue verification"
                )
                return {"action": result, "observed": observed}
            return result
        sid = self.frontend_state(recipe)
        entry = {"recipe": recipe_id, "state_id": sid, "status": "sent"}
        self.trace.append(entry)
        previous_timeout = self.relay.timeout
        self.relay.timeout = request_timeout or recipe.get("request_timeout_seconds", previous_timeout)
        try:
            result = self.relay.lua(source, state_id=sid)
            entry["status"] = "acknowledged"
        except LiveError as exc:
            entry.update(status="error", error=exc.code)
            raise
        finally:
            self.relay.timeout = previous_timeout
        return self.observe_expected(recipe, result, ui=True) if recipe.get("ui_verify") else result

    def wait(self, operation, predicate, timeout, description):
        deadline = self.clock() + timeout
        last = None
        while self.clock() < deadline:
            try:
                last = operation()
                if predicate(last):
                    return last
            except LiveError as exc:
                if exc.code not in TRANSITION_ERRORS | {"CONTEXT_NOT_READY", "RELAY_UNREACHABLE"}:
                    raise
                last = {"error": exc.code}
            self.sleep(min(0.2, max(0, deadline - self.clock())))
        raise LiveError("WAIT_TIMEOUT", "Timed out waiting for " + description, last)

    def wait_ingame(self, timeout=90, complete_loading=False):
        gate_completed = False
        def observe():
            nonlocal gate_completed
            if complete_loading and not gate_completed:
                try:
                    gate_completed = self.run("frontend.complete-load") is True
                except LiveError as exc:
                    if exc.code not in TRANSITION_ERRORS | {"CONTEXT_NOT_READY"}:
                        raise
            snapshot = self.run("snapshot")
            snapshot["load_gate_completed"] = gate_completed
            return snapshot
        return self.wait(
            observe,
            lambda s: s.get("pause_player") == -1 and s.get("player") is not None and (gate_completed or not complete_loading),
            timeout, "an unpaused InGame context after the normal load gate",
        )

    def require_vp_mods(self, selection):
        profile = json.loads((ROOT / "corpus.json").read_text())
        versions = {m["id"]: m for m in selection["mods"]}
        expected = "(" + profile["vp_version"] + ")"
        if any(mid not in versions or expected not in (versions[mid].get("teaser") or "")
               for mid in profile["vp_mod_ids"].values()):
            raise LiveError("WRONG_MOD_SELECTION", "Expected current-profile CP and VP mod metadata; the helper never changes the selected list", selection)

    def start_modded(self, timeout=120, resume_from=None):
        if any(s["name"] == "InGame" for s in self.relay.states().get("states", [])):
            raise LiveError("GAME_ALREADY_LOADED", "Start this recipe from frontend; use the fixed restart operation if discarding the game is authorized")
        deadline = self.clock() + timeout
        steps = ["frontend.mods-open", "frontend.mods-continue", "frontend.mods-single", "frontend.mods-setup", "frontend.mods-start"]
        if resume_from is not None:
            if resume_from not in steps:
                raise LiveError("INVALID_STAGE", "Resume must name a recorded frontend stage")
            steps = steps[steps.index(resume_from):]
        completed = []
        for step in steps:
            self.wait(lambda: self.frontend_state(self.recipes[step]), lambda sid: True,
                      min(30, max(0, deadline - self.clock())), step)
            if step == "frontend.mods-continue":
                self.require_vp_mods(self.run("frontend.selection"))
            if step == "frontend.mods-single":
                self.require_vp_mods(self.run("frontend.active-mods"))
            try:
                self.run(step, request_timeout=max(1, min(self.recipes[step].get("request_timeout_seconds", 10), deadline - self.clock())))
            except LiveError as exc:
                if exc.code not in TRANSITION_ERRORS | {"RELAY_UNREACHABLE"}:
                    raise
                # A screen teardown may close a command before its reply.
                # Observe the next screen; never replay a mutating step.
            completed.append(step)
        snapshot = self.wait_ingame(max(0, deadline - self.clock()), complete_loading=True)
        self.require_vp_mods(self.run("identity"))
        return {"steps": completed, "snapshot": snapshot, "contexts": self.trace}

    def gold_roundtrip(self, player=None, delta=17):
        if type(delta) is not int or delta <= 0 or delta > 1000000:
            raise LiveError("INVALID_DELTA", "Gold test delta must be a positive integer no larger than 1000000")
        before = self.run("player.gold", {"player": player})
        if before["gold_times100"] % 100:
            raise LiveError(
                "FRACTIONAL_GOLD_UNSUPPORTED",
                "Exposed SetGold cannot restore fractional hundredths; no mutation was sent",
                before,
            )
        params = {"player": before["player"], "turn": before["turn"], "expected": before["gold_times100"], "delta": delta}
        expected = before["gold_times100"] + delta * 100
        if expected > 2147483647:
            raise LiveError("INVALID_DELTA", "Gold test would exceed the treasury range")
        changed = None
        restored = None
        try:
            self.run("gold.change", params)
            changed = self.run("player.gold", {"player": before["player"]})
            if changed["gold_times100"] != expected or changed["turn"] != before["turn"]:
                raise LiveError("DELTA_CHECK_FAILED", "Independent gold read did not match the requested delta", changed)
        finally:
            current = self.run("player.gold", {"player": before["player"]})
            if current["turn"] == before["turn"] and current["gold_times100"] == expected:
                self.run("gold.change", {**params, "expected": expected, "delta": -delta})
            elif current["turn"] != before["turn"] or current["gold_times100"] != before["gold_times100"]:
                raise LiveError("RESTORATION_CONFLICT", "Game state changed concurrently; do not guess a gold restoration", {"before": before, "current": current})
            restored = self.run("player.gold", {"player": before["player"]})
            if restored["gold_times100"] != before["gold_times100"] or restored["turn"] != before["turn"]:
                raise LiveError("RESTORATION_CHECK_FAILED", "Independent restoration check failed", restored)
        return {"original": before, "mutated": changed, "restored": restored, "delta_passed": True, "restoration_passed": True}

    def capture_snapshot(self, player=None, limit=20):
        # Adapt Civ5MCP.GetGameState composition, not its bridge or fog policy.
        # See helper-sources.json and THIRD_PARTY_NOTICES.md (Cory Todd, MIT).
        if type(limit) is not int or not 1 <= limit <= 50:
            raise LiveError("INVALID_PARAMETER", "Snapshot page limit must be between 1 and 50")
        def ingame_ids():
            return sorted(s["id"] for s in self.relay.states().get("states", []) if s["name"] == "InGame")
        before = ingame_ids()
        if len(before) != 1:
            raise LiveError("CONTEXT_NOT_READY", "Snapshot needs one current InGame context", before)
        head = self.run("snapshot.player", {"player": player})
        parts = {name: self.run("snapshot." + name, {"player": head["player"], "limit": limit})
                 for name in ("cities", "units", "techs", "resources")}
        tail = self.run("snapshot.player", {"player": head["player"]})
        after = ingame_ids()
        samples = [head, *parts.values(), tail]
        stable = before == after and all(s["turn"] == head["turn"] and s["player"] == head["player"] for s in samples)
        stable = stable and head["team"] == tail["team"] and head["active_player"] == tail["active_player"]
        return {"schema": 1, "atomic": False, "same_turn_and_context": stable,
                "context_before": before, "context_after": after, "player": head["player"],
                "turn_before": head["turn"], "turn_after": tail["turn"],
                "summary_before": head, **parts, "summary_after": tail,
                "warning": "Bounded first pages; follow next_after when more=true. Same-turn reads are not an atomic snapshot."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["list", "show", "context-info", "health", "states", "game", "run", "batch", "capture", "start-modded", "wait-ingame", "wait-turn", "gold-roundtrip", "logs"])
    parser.add_argument("argument", nargs="?")
    parser.add_argument("--param", action="append", default=[], help="name=JSON-value; strings may be supplied without JSON quotes")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--player", type=int)
    parser.add_argument("--delta", type=int, default=17)
    parser.add_argument("--limit", type=int, default=20, help="Maximum rows per capture page (1..50)")
    parser.add_argument("--cursor", type=int)
    parser.add_argument("--cursor-only", action="store_true", help="logs only: return log/cursor/reset without log text")
    parser.add_argument("--compact", action="store_true", help="health only: return relay/backend, FireTuner connection/session and InGame availability")
    parser.add_argument("--resume-from", help="Recorded frontend stage observed after an uncertain transition; completed actions are not replayed")
    args = parser.parse_args()
    try:
        if args.cursor_only and args.command != "logs":
            raise LiveError("INVALID_PARAMETER", "--cursor-only is only supported for logs")
        if args.compact and args.command != "health":
            raise LiveError("INVALID_PARAMETER", "--compact is only supported for health")
        if args.command == "batch":
            runner = Runner(None)
            phase = "validation"
            try:
                if args.param or args.argument is None:
                    raise LiveError("INVALID_BATCH_PLAN", "Use batch PLAN.json; parameters belong in the file")
                try:
                    plan = json.loads(Path(args.argument).read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    raise LiveError("INVALID_BATCH_PLAN", "Cannot read batch JSON file", str(exc)) from exc
                runner.validate_batch(plan)
                phase = "connection"
                runner.relay = Relay(timeout=min(10, max(1, args.timeout)))
                runner.relay.require_firetuner()
                result = runner.run_batch(plan)
            except LiveError as exc:
                result = batch_failure(phase, exc)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0 if result["success"] else 1
        if args.command == "context-info":
            result = context_info(args.argument)
        elif args.command in {"list", "show"}:
            recipes = catalog()
            result = [{"id": r["id"], "kind": r["kind"], "classification": r.get("classification"), "action_semantics": r.get("action_semantics"), "runtime": r["runtime"]["status"], "execution_policy": r.get("execution_policy", "normal")} for r in recipes] if args.command == "list" else next((r for r in recipes if r["id"] == args.argument), None)
            if result is None:
                raise LiveError("UNKNOWN_RECIPE", "Recipe not found")
        else:
            relay = Relay(timeout=min(10, max(1, args.timeout)))
            if args.command == "health":
                result = relay.require_firetuner(connected=False)
                if args.compact:
                    ft = result.get("firetuner", {})
                    result = {"relay": result.get("relay"), "backend": result["backend"],
                              "firetuner": {"connected": ft.get("connected", False),
                                            "session_ready": ft.get("session_ready", False),
                                            "ingame_available": ft.get("default_state_available", False)}}
            elif args.command == "states":
                result = relay.states()
            elif args.command == "logs":
                result = relay.logs(args.argument, args.cursor)
                if args.cursor_only:
                    result = {key: result[key] for key in ("log", "cursor", "reset")}
            elif args.command == "game":
                relay.require_firetuner(connected=False)
                # Fixed lifecycle stop may legitimately wait for its bounded fallback.
                relay.timeout = 45
                result = relay.game(args.argument)
            else:
                runner = Runner(relay)
                relay.require_firetuner()
                if args.command == "run":
                    params = {}
                    for item in args.param:
                        name, sep, value = item.partition("=")
                        if not sep:
                            raise LiveError("INVALID_PARAMETER", "Use --param name=value")
                        try:
                            params[name] = json.loads(value)
                        except ValueError:
                            params[name] = value
                    result = runner.run(args.argument, params)
                elif args.command == "start-modded":
                    result = runner.start_modded(args.timeout, args.resume_from)
                elif args.command == "wait-ingame":
                    result = runner.wait_ingame(args.timeout)
                elif args.command == "gold-roundtrip":
                    result = runner.gold_roundtrip(args.player, args.delta)
                elif args.command == "capture":
                    result = runner.capture_snapshot(args.player, args.limit)
                else:
                    old = int(args.argument) if args.argument is not None else runner.run("turn")["turn"]
                    result = runner.wait(lambda: runner.run("turn"), lambda s: s["turn"] > old, args.timeout, "a turn greater than %d" % old)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except LiveError as exc:
        print(json.dumps({"success": False, "error": {"code": exc.code, "message": str(exc), "details": exc.details}}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
