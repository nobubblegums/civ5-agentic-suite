import json
import queue
import socket
import struct
import threading
import time
import unittest

from firetuner_client import (
    FIRETUNER_ADDRESS,
    FRAME_HEADER,
    JSON_SENTINEL,
    TAG_COMMAND,
    TAG_HANDSHAKE,
    TAG_OUTPUT,
    FireTunerClient,
    FireTunerAmbiguousState,
    FireTunerStateNotFound,
    FireTunerLuaError,
    FireTunerNotReady,
    FireTunerProtocolError,
    FireTunerStateUnavailable,
    FireTunerTimeout,
    FireTunerUnavailable,
)


def frame_bytes(tag, payload):
    body = payload.encode("utf-8") + b"\x00"
    return FRAME_HEADER.pack(len(body), tag) + body


def states_payload(states):
    fields = []
    for state_id, name in states:
        fields.extend((str(state_id), name))
    return "\x00".join(fields) + "\x00"


class ScriptedFireTunerSocket:
    def __init__(self, state_frames=None, command_handler=None, fragment_size=None):
        self.state_frames = state_frames or [[(1, "Main State"), (245, "InGame")]]
        self.command_handler = command_handler
        self.fragment_size = fragment_size
        self._incoming = queue.Queue()
        self._timeout = 0.1
        self._carry = b""
        self._closed = False
        self._lock = threading.Lock()
        self.sent = []

    def settimeout(self, timeout):
        self._timeout = timeout

    def sendall(self, data):
        length, tag = FRAME_HEADER.unpack_from(data)
        raw_payload = data[FRAME_HEADER.size:]
        if len(raw_payload) != length:
            raise AssertionError("client sent a frame with the wrong payload length")
        if raw_payload.endswith(b"\x00"):
            raw_payload = raw_payload[:-1]
        payload = raw_payload.decode("utf-8", "replace")
        with self._lock:
            self.sent.append((tag, payload))

        if tag == TAG_HANDSHAKE and payload == "APP:":
            self.feed_frame(TAG_HANDSHAKE, "Civ5\x00Sid Meier's Civilization V\x00")
        elif tag == TAG_HANDSHAKE and payload == "LSQ:":
            for state_frame in self.state_frames:
                self.feed_frame(TAG_HANDSHAKE, states_payload(state_frame))
        elif tag == TAG_COMMAND:
            _, state_id, source = payload.split(":", 2)
            if self.command_handler:
                self.command_handler(self, int(state_id), source)
            elif "function __hjson" in source:
                self.feed_frame(TAG_COMMAND, "")
            else:
                self.reply_json(4, state_name="InGame")

    def feed_bytes(self, data):
        fragment = self.fragment_size or len(data) or 1
        for offset in range(0, len(data), fragment):
            self._incoming.put(data[offset : offset + fragment])

    def feed_frame(self, tag, payload):
        self.feed_bytes(frame_bytes(tag, payload))

    def feed_json(self, value, state_name="InGame", chunk_size=3500):
        encoded = json.dumps(value, separators=(",", ":"))
        chunks = [encoded[index : index + chunk_size] for index in range(0, len(encoded), chunk_size)]
        for chunk in chunks:
            self.feed_frame(TAG_OUTPUT, "O\x00%s: %s%s" % (state_name, JSON_SENTINEL, chunk))
        self.feed_frame(TAG_COMMAND, "")

    def reply_json(self, value, state_name="InGame", chunk_size=3500):
        self.feed_json(value, state_name, chunk_size)

    def feed_eof(self):
        self._incoming.put(b"")

    def feed_reset(self):
        self._incoming.put(ConnectionResetError("mock TCP reset"))

    def recv(self, size):
        if self._carry:
            data, self._carry = self._carry[:size], self._carry[size:]
            return data
        if self._closed:
            return b""
        try:
            item = self._incoming.get(timeout=self._timeout)
        except queue.Empty:
            raise socket.timeout()
        if isinstance(item, BaseException):
            raise item
        if not item:
            return b""
        data, self._carry = item[:size], item[size:]
        return data

    def shutdown(self, how):
        self.feed_eof()

    def close(self):
        self._closed = True


class FireTunerClientTests(unittest.TestCase):
    def make_client(
        self,
        state_frames=None,
        command_handler=None,
        fragment_size=None,
        command_timeout=1.0,
        connector=None,
        reconnect_cooldown=0.5,
    ):
        peer = ScriptedFireTunerSocket(state_frames, command_handler, fragment_size)
        connect_calls = []
        if connector is None:
            def connector(address, timeout):
                connect_calls.append((address, timeout))
                return peer
        client = FireTunerClient(
            connector=connector,
            connect_timeout=0.2,
            handshake_timeout=0.5,
            command_timeout=command_timeout,
            reconnect_cooldown=reconnect_cooldown,
            lsq_quiet_seconds=0.01,
        )
        self.addCleanup(client.close)
        self.assertTrue(client.wait_for_startup(2.0))
        return client, peer, connect_calls

    def wait_until(self, predicate, timeout=1.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return True
            time.sleep(0.01)
        return bool(predicate())

    def test_fragmented_header_payload_app_lsq_and_dynamic_sparse_state(self):
        client, peer, calls = self.make_client(
            state_frames=[
                [(1, "Main State"), (245, "InGame")],
                [(17, "Options"), (901, "InGame"), (999, "InGameOverlay")],
            ],
            fragment_size=2,
        )
        health = client.health()
        self.assertEqual(calls[0][0], FIRETUNER_ADDRESS)
        self.assertEqual(health["app"], "Civ5 | Sid Meier's Civilization V")
        self.assertTrue(health["connected"])
        self.assertTrue(health["session_ready"])
        self.assertFalse(health["ready"])
        self.assertTrue(health["default_state_available"])
        self.assertEqual(health["default_state_count"], 2)
        self.assertTrue(health["default_state_ambiguous"])
        self.assertIsNone(health["state_id"])
        self.assertEqual([item["id"] for item in health["states"]], [1, 17, 245, 901, 999])
        self.assertEqual([payload for tag, payload in peer.sent if tag == TAG_HANDSHAKE], ["APP:", "LSQ:"])

    def test_duplicate_exact_ingame_names_require_an_explicit_id(self):
        client, peer, _ = self.make_client(
            state_frames=[[(22, "InGame"), (611, "InGame"), (900, "InGameOverlay")]]
        )
        self.assertTrue(client.health()["default_state_ambiguous"])
        with self.assertRaises(FireTunerAmbiguousState):
            client.execute("return 2 + 2")
        self.assertEqual(client.execute("return 2 + 2", state_id=611), 4)
        command = [payload for tag, payload in peer.sent if tag == TAG_COMMAND and payload.startswith("CMD:")][-1]
        self.assertTrue(command.startswith("CMD:611:"), command[:24])

    def test_exact_name_selects_requested_frontend_state(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            else:
                peer.reply_json({"context": "Main State"}, state_name="Main State")

        client, peer, _ = self.make_client(
            state_frames=[[(0, "Main State"), (245, "InGame")]],
            command_handler=handler,
        )
        self.assertEqual(client.execute("return 4", state="Main State"), {"context": "Main State"})
        command = [payload for tag, payload in peer.sent if tag == TAG_COMMAND and payload.startswith("CMD:")][-1]
        self.assertTrue(command.startswith("CMD:0:"), command[:24])

    def test_explicit_state_id_executes_that_state(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            else:
                peer.reply_json({"id": state_id}, state_name="Menu")

        client, peer, _ = self.make_client(
            state_frames=[[(42, "Menu"), (245, "InGame")]],
            command_handler=handler,
        )
        self.assertEqual(client.execute("return 4", state_id=42), {"id": 42})
        command = [payload for tag, payload in peer.sent if tag == TAG_COMMAND and payload.startswith("CMD:")][-1]
        self.assertTrue(command.startswith("CMD:42:"), command[:24])

    def test_missing_named_or_numeric_state_is_reported(self):
        client, peer, _ = self.make_client(
            state_frames=[[(245, "InGame"), (0, "Main State")]]
        )
        with self.assertRaises(FireTunerStateNotFound):
            client.execute("return 4", state="Does Not Exist")
        with self.assertRaises(FireTunerStateNotFound):
            client.execute("return 4", state_id=999)
        queries = [
            payload for tag, payload in peer.sent
            if tag == TAG_COMMAND and payload.startswith("CMD:")
            and "function __hjson" not in payload
        ]
        self.assertEqual(queries, [])

    def test_duplicate_exact_names_are_ambiguous_for_named_selection(self):
        client, _, _ = self.make_client(
            state_frames=[[(7, "Menu"), (8, "Menu"), (245, "InGame")]]
        )
        with self.assertRaises(FireTunerAmbiguousState) as caught:
            client.execute("return 4", state="Menu")
        self.assertIn("specify state_id", str(caught.exception))

    def test_target_by_name_uses_new_id_after_async_state_update(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            else:
                peer.reply_json(4, state_name="Menu")

        client, peer, _ = self.make_client(
            state_frames=[[(42, "Menu"), (245, "InGame")]],
            command_handler=handler,
        )
        peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(0, "Main State"), (811, "Menu"), (245, "InGame")]))
        self.assertTrue(self.wait_until(lambda: any(item["id"] == 811 for item in client.health()["states"])))
        self.assertEqual(client.execute("return 4", state="Menu"), 4)
        command = [payload for tag, payload in peer.sent if tag == TAG_COMMAND and payload.startswith("CMD:")][-1]
        self.assertTrue(command.startswith("CMD:811:"), command[:24])

    def test_disappeared_explicit_state_id_is_rejected_before_dispatch(self):
        client, peer, _ = self.make_client(
            state_frames=[[(42, "Menu"), (245, "InGame")]]
        )
        peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(245, "InGame")]))
        self.assertTrue(self.wait_until(lambda: all(item["id"] != 42 for item in client.health()["states"])))
        with self.assertRaises(FireTunerStateNotFound):
            client.execute("return 4", state_id=42)

    def test_lua_scalar_keyed_nested_and_chunked_json_results(self):
        big_value = "v" * 9000

        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            elif "return 2 + 2" in source:
                peer.reply_json(4)
            elif "return {" in source:
                peer.reply_json({"foo": 123, "player": {"gold": 123, "alive": True}, "blob": big_value})
            else:
                peer.reply_json(None)

        client, peer, _ = self.make_client(command_handler=handler)
        self.assertEqual(client.execute("return 2 + 2"), 4)
        first_user_command = [
            payload for tag, payload in peer.sent
            if tag == TAG_COMMAND and payload.startswith("CMD:")
            and "function __hjson" not in payload
        ][-1]
        self.assertTrue(first_user_command.startswith("CMD:245:"), first_user_command[:24])
        result = client.execute("return {foo=123, player={gold=123, alive=true}}")
        self.assertEqual(result["foo"], 123)
        self.assertEqual(result["player"], {"gold": 123, "alive": True})
        self.assertEqual(result["blob"], big_value)

    def test_native_error_is_structured_and_next_command_succeeds(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            elif 'return error("deliberate")' in source:
                peer.feed_frame(TAG_COMMAND, 'ERR: deliberate failure: ' + ("x" * 3000))
            else:
                peer.reply_json(8)

        client, _, _ = self.make_client(command_handler=handler)
        with self.assertRaises(FireTunerLuaError) as caught:
            client.execute('return error("deliberate")')
        self.assertTrue(str(caught.exception).startswith("ERR: deliberate failure:"))
        self.assertLessEqual(len(str(caught.exception)), 2048)
        self.assertEqual(client.execute("return 8"), 8)
        self.assertTrue(client.health()["connected"])

    def test_ambient_output_and_l_state_update_do_not_corrupt_query(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
                return
            peer.feed_frame(TAG_OUTPUT, "O\x00InGame: ambient shutdown diagnostic")
            peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(1, "Main State"), (245, "InGame")]))
            peer.reply_json({"turn": 12, "gold": 91})

        client, _, _ = self.make_client(command_handler=handler)
        self.assertEqual(client.execute("return {turn=12, gold=91}"), {"turn": 12, "gold": 91})
        self.assertEqual(client.health()["last_event"], "InGame: ambient shutdown diagnostic")

    def test_unexpected_tag_is_ignored_without_losing_query_response(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
                return
            peer.feed_frame(77, "unrecognized-but-well-framed")
            peer.reply_json(14)

        client, _, _ = self.make_client(command_handler=handler)
        self.assertEqual(client.execute("return 14"), 14)
        self.assertEqual(client.health()["last_event"], "unexpected tag 77 frame")

    def test_async_state_disappearance_and_new_dynamic_id(self):
        client, peer, _ = self.make_client(state_frames=[[(1, "Main State"), (245, "InGame")]])
        peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(1, "Main State")]))
        self.assertTrue(self.wait_until(lambda: client.health()["connected"] and not client.health()["ready"]))
        self.assertIsNone(client.health()["state_id"])
        peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(1, "Main State"), (777, "InGame")]))
        self.assertTrue(self.wait_until(lambda: client.health()["state_id"] == 777))
        self.assertTrue(client.health()["ready"])
        self.assertEqual(client.execute("return 4", state="InGame"), 4)
        command = [payload for tag, payload in peer.sent if tag == TAG_COMMAND and payload.startswith("CMD:")][-1]
        self.assertTrue(command.startswith("CMD:777:"), command[:24])

    def test_pending_state_disappearance_is_applied_before_dispatch(self):
        client, peer, _ = self.make_client(state_frames=[[(1, "Main State"), (245, "InGame")]])
        peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(1, "Main State")]))
        with self.assertRaises(FireTunerNotReady):
            client.execute("return 4")
        user_commands = [
            payload for tag, payload in peer.sent
            if tag == TAG_COMMAND and payload.startswith("CMD:")
            and "local __f = function()" in payload
        ]
        self.assertEqual(user_commands, [])

    def test_state_lost_during_command_fails_and_next_command_uses_new_id(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            elif "return 1" in source:
                peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(1, "Main State")]))
                peer.feed_frame(TAG_COMMAND, "")
            else:
                peer.reply_json(2)

        client, peer, _ = self.make_client(command_handler=handler)
        with self.assertRaises(FireTunerStateUnavailable):
            client.execute("return 1")
        peer.feed_frame(TAG_OUTPUT, "L\x00" + states_payload([(1, "Main State"), (912, "InGame")]))
        self.assertTrue(self.wait_until(lambda: client.health()["state_id"] == 912))
        self.assertEqual(client.execute("return 2"), 2)
        command_ids = [
            int(payload.split(":", 2)[1])
            for tag, payload in peer.sent
            if tag == TAG_COMMAND and payload.startswith("CMD:")
            and "local __f = function()" in payload
        ]
        self.assertEqual(command_ids[-2:], [245, 912])

    def test_closing_keeps_tcp_connected_but_not_ready_then_eof_disconnects(self):
        client, peer, _ = self.make_client()
        peer.feed_frame(TAG_OUTPUT, "O\x00Closing")
        self.assertTrue(self.wait_until(lambda: client.health()["closing"]))
        self.assertTrue(client.health()["connected"])
        self.assertFalse(client.health()["ready"])
        peer.feed_eof()
        self.assertTrue(self.wait_until(lambda: not client.health()["connected"]))
        self.assertFalse(client.health()["ready"])

    def test_tcp_eof_and_reset_are_detected(self):
        client, peer, _ = self.make_client()
        peer.feed_eof()
        self.assertTrue(self.wait_until(lambda: not client.health()["connected"]))

        reset_client, reset_peer, _ = self.make_client()
        reset_peer.feed_reset()
        self.assertTrue(self.wait_until(lambda: not reset_client.health()["connected"]))
        self.assertIn("mock TCP reset", reset_client.health()["last_error"])

    def test_command_timeout_closes_desynchronized_socket(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            # Deliberately withhold output/completion for the user query.

        client, _, _ = self.make_client(command_handler=handler, command_timeout=0.08)
        with self.assertRaises(FireTunerTimeout):
            client.execute("return 4", timeout=0.08)
        self.assertFalse(client.health()["connected"])

    def test_malformed_oversized_frame_disconnects(self):
        client, peer, _ = self.make_client()
        peer.feed_bytes(FRAME_HEADER.pack(0xFFFFFFFF, TAG_OUTPUT))
        self.assertTrue(self.wait_until(lambda: not client.health()["connected"]))
        self.assertIn("size limit", client.health()["last_error"])

    def test_connected_without_ingame_is_not_ready(self):
        client, _, _ = self.make_client(
            state_frames=[[(0, "Main State"), (4, "InGameOverlay")]]
        )
        self.assertTrue(client.health()["connected"])
        self.assertTrue(client.health()["session_ready"])
        self.assertFalse(client.health()["default_state_available"])
        self.assertFalse(client.health()["ready"])
        with self.assertRaises(FireTunerNotReady):
            client.execute("return 4")

    def test_connected_without_ingame_can_execute_frontend_state(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
            else:
                peer.reply_json("menu-ok", state_name="Main State")

        client, _, _ = self.make_client(
            state_frames=[[(0, "Main State"), (4, "LoadScreen")]],
            command_handler=handler,
        )
        self.assertEqual(client.execute("return 'menu-ok'", state="Main State"), "menu-ok")

    def test_firetuner_unavailable_is_reported_without_killing_client(self):
        calls = []

        def connector(address, timeout):
            calls.append(address)
            raise ConnectionRefusedError("not listening")

        client = FireTunerClient(
            connector=connector,
            connect_timeout=0.1,
            handshake_timeout=0.1,
            command_timeout=0.1,
            reconnect_cooldown=0.05,
        )
        self.addCleanup(client.close)
        self.assertTrue(client.wait_for_startup(1))
        self.assertFalse(client.health()["connected"])
        self.assertTrue(self.wait_until(lambda: len(calls) >= 2, timeout=0.5))
        with self.assertRaises(FireTunerUnavailable):
            client.execute("return 4", timeout=0.1)
        self.assertGreaterEqual(len(calls), 2)

    def test_json_helper_is_reinstalled_if_lua_state_lost_it(self):
        calls = {"query": 0, "helper": 0}

        def handler(peer, state_id, source):
            if "function __hjson" in source:
                calls["helper"] += 1
                peer.feed_frame(TAG_COMMAND, "")
            elif "return 5" in source and calls["query"] == 0:
                calls["query"] += 1
                peer.feed_frame(TAG_COMMAND, "ERR: attempt to call global '__hjson'")
            else:
                calls["query"] += 1
                peer.reply_json(5)

        client, _, _ = self.make_client(command_handler=handler)
        self.assertEqual(client.execute("return 5"), 5)
        self.assertEqual(calls, {"query": 2, "helper": 2})

    def test_concurrent_http_style_calls_are_serialized_on_one_socket(self):
        def handler(peer, state_id, source):
            if "function __hjson" in source:
                peer.feed_frame(TAG_COMMAND, "")
                return
            if "return 10" in source:
                peer.reply_json(10)
            else:
                peer.reply_json(20)

        client, peer, calls = self.make_client(command_handler=handler)
        barrier = threading.Barrier(3)
        results = {}

        def run(value):
            barrier.wait()
            results[value] = client.execute("return %d" % value)

        threads = [threading.Thread(target=run, args=(value,)) for value in (10, 20)]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=2)
        self.assertEqual(results, {10: 10, 20: 20})
        self.assertEqual(len(calls), 1)
        queries = [payload for tag, payload in peer.sent if tag == TAG_COMMAND and payload.startswith("CMD:")
                   and "function __hjson" not in payload]
        self.assertEqual(len(queries), 2)

    def test_later_request_can_establish_new_session_after_eof(self):
        first = ScriptedFireTunerSocket()
        second = ScriptedFireTunerSocket(
            command_handler=lambda peer, state_id, source: (
                peer.feed_frame(TAG_COMMAND, "") if "function __hjson" in source else peer.reply_json(6)
            )
        )
        sockets = [first, second]
        calls = []

        def connector(address, timeout):
            calls.append(address)
            if not sockets:
                raise ConnectionRefusedError("no new game")
            return sockets.pop(0)

        client = FireTunerClient(
            connector=connector,
            connect_timeout=0.2,
            handshake_timeout=0.5,
            command_timeout=1,
            reconnect_cooldown=0,
            lsq_quiet_seconds=0.01,
        )
        self.addCleanup(client.close)
        self.assertTrue(client.wait_for_startup(2))
        first.feed_eof()
        self.assertTrue(self.wait_until(lambda: not client.health()["connected"]))
        self.assertEqual(client.execute("return 6"), 6)
        self.assertEqual(len(calls), 2)
        self.assertEqual(client.health()["state_id"], 245)

    def test_worker_reconnects_to_new_game_without_relay_restart(self):
        first = ScriptedFireTunerSocket()
        second = ScriptedFireTunerSocket(
            state_frames=[[(0, "Main State"), (811, "InGame")]],
            command_handler=lambda peer, state_id, source: (
                peer.feed_frame(TAG_COMMAND, "") if "function __hjson" in source else peer.reply_json(7)
            ),
        )
        sockets = [first, second]
        calls = []

        def connector(address, timeout):
            calls.append(address)
            if not sockets:
                raise ConnectionRefusedError("new game not listening yet")
            return sockets.pop(0)

        client = FireTunerClient(
            connector=connector,
            connect_timeout=0.1,
            handshake_timeout=0.2,
            command_timeout=0.5,
            reconnect_cooldown=0.03,
            lsq_quiet_seconds=0.005,
        )
        self.addCleanup(client.close)
        self.assertTrue(client.wait_for_startup(1))
        self.assertTrue(client.health()["connected"])
        first.feed_eof()
        self.assertTrue(
            self.wait_until(
                lambda: client.health()["connected"] and client.health()["state_id"] == 811,
                timeout=1.0,
            )
        )
        self.assertEqual(client.execute("return 7"), 7)
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
