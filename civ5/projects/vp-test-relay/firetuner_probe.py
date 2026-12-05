#!/usr/bin/env python3
"""Exercise the relay's shared persistent FireTuner client on Windows."""

import json
import sys
import time

from firetuner_client import FireTunerClient, FireTunerClientError, FireTunerLuaError


def _print_health(client):
    health = client.health()
    print("APP: {!r}".format(health.get("app")))
    print("Lua states:")
    for state in health["states"]:
        print("  {}\t{}".format(state["id"], state["name"]))
    print(
        "Selected InGame: id={} name={!r} connected={} ready={}".format(
            health["state_id"],
            health["state_name"],
            health["connected"],
            health["ready"],
        )
    )


def _run_matrix(client):
    turn_values = [client.execute("return Game.GetGameTurn()") for _ in range(20)]
    print("20 Game.GetGameTurn() queries: {}".format(turn_values))

    scalar = client.execute("return 2 + 2")
    print("Scalar: {} ({})".format(scalar, "PASS" if scalar == 4 else "FAIL"))

    nested = client.execute(
        "return {turn=Game.GetGameTurn(), gold=Players[0]:GetGold(), "
        "player={alive=Players[0]:IsAlive()}}"
    )
    print("Keyed/nested: {}".format(json.dumps(nested, sort_keys=True)))

    try:
        client.execute('return error("firetuner persistent-session probe")')
        print("Lua error response: FAIL (no ERR: response)")
    except FireTunerLuaError as exc:
        print("Lua error response: {}".format(exc))
    print("Query after Lua error: {}".format(client.execute("return Game.GetGameTurn()")))

    original_gold = client.execute("return Players[0]:GetGold()")
    if isinstance(original_gold, bool) or not isinstance(original_gold, int):
        raise FireTunerClientError("GetGold returned a non-integer value: {!r}".format(original_gold))
    if original_gold > 2147483630:
        raise FireTunerClientError("GetGold is too close to the 32-bit limit for a +17 probe")

    mutation_error = None
    restore_error = None
    mutated_gold = None
    try:
        client.execute("Players[0]:SetGold({})".format(original_gold + 17))
        mutated_gold = client.execute("return Players[0]:GetGold()")
        delta = mutated_gold - original_gold if isinstance(mutated_gold, int) else None
        print(
            "Gold mutation: original={}, mutated={}, delta={}, {}".format(
                original_gold,
                mutated_gold,
                delta,
                "PASS" if mutated_gold == original_gold + 17 else "FAIL",
            )
        )
    except FireTunerClientError as exc:
        mutation_error = exc
        print("Gold mutation failed: {}".format(exc))
    finally:
        try:
            client.execute("Players[0]:SetGold({})".format(original_gold))
        except FireTunerClientError as exc:
            restore_error = exc
            print("Gold restoration command failed: {}".format(exc))

    if restore_error is None:
        try:
            restored_gold = client.execute("return Players[0]:GetGold()")
            print(
                "Gold restoration: original={}, restored={}, {}".format(
                    original_gold,
                    restored_gold,
                    "PASS" if restored_gold == original_gold else "FAIL",
                )
            )
        except FireTunerClientError as exc:
            print("Gold restoration could not be verified: {}".format(exc))
    if mutation_error is not None and restore_error is None:
        print("Restoration was attempted and verified after the mutation error.")


def _wait_ready(client, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if client.health()["ready"]:
            return True
        time.sleep(0.05)
    return client.health()["ready"]


def _interactive(client):
    print("Commands: ? <Lua body>, :watch-close [seconds], :health, :quit")
    while True:
        try:
            line = input("firetuner> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if line in (":quit", "quit", "exit"):
            return
        if line == ":health":
            _print_health(client)
            continue
        if line.startswith(":watch-close"):
            parts = line.split()
            try:
                timeout = float(parts[1]) if len(parts) > 1 else 120.0
                if timeout <= 0 or len(parts) > 2:
                    raise ValueError
            except ValueError:
                print("Usage: :watch-close [positive-seconds]")
                continue
            deadline = time.monotonic() + timeout
            print("Waiting on the existing client connection; close Civ V now.")
            while time.monotonic() < deadline:
                health = client.health()
                if not health["connected"]:
                    print("FireTuner disconnected: {}".format(health["last_error"]))
                    return
                time.sleep(0.1)
            print("No disconnect observed before the watch timeout.")
            return
        if line.startswith("?"):
            script = line[1:].strip()
            if not script:
                print("Usage: ? <Lua body>")
                continue
            try:
                result = client.execute(script)
                print(json.dumps(result, ensure_ascii=False, sort_keys=True))
            except FireTunerClientError as exc:
                print("Lua request failed [{}]: {}".format(exc.code, exc))
            continue
        print("Use '? <Lua body>', :health, :watch-close, or :quit.")


def main():
    client = FireTunerClient()
    try:
        client.wait_for_startup(8.0)
        _print_health(client)
        if client.health()["ready"]:
            try:
                _run_matrix(client)
            except FireTunerClientError as exc:
                print("Validation matrix stopped [{}]: {}".format(exc.code, exc))
        else:
            print("No InGame state is ready yet; waiting up to 30 seconds.")
            if _wait_ready(client, 30.0):
                _print_health(client)
                try:
                    _run_matrix(client)
                except FireTunerClientError as exc:
                    print("Validation matrix stopped [{}]: {}".format(exc.code, exc))
        _interactive(client)
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
