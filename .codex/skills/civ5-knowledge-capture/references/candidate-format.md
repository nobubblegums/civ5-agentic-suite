# Discovery record format

One JSON object per `<id>.json` under `~/civ5/knowledge/discoveries/pending/`.
There is no top-level `status`.

## Capture fields

All seven fields are required; strings must be nonempty and `evidence` must
contain at least one object. The filename stem equals `id`. Use a unique
`YYYYMMDD-HHMMSS-short-slug` ID (a unique suffix may be added).

```json
{
  "id": "20261027-231455-production-queue",
  "profile": "VP 5.4.8",
  "category": "runtime_contract",
  "claim": "Concise resolved reusable contract.",
  "novelty": "missing",
  "evidence": [{"kind": "runtime", "summary": "Direct observation and recorded run reference, if available."}],
  "candidate_destination": "recipes.json"
}
```

- `profile`: actual applicable version/tooling identity, never an assumed VP version.
- `category`: `runtime_contract`, `ui_route`, `api_contract`, `source_mapping`,
  `failure_mode` or `tooling_contract`.
- `claim`: resolved contract including material preconditions/limits.
- `novelty`: `missing`, `extends_current` or `contradicts_current`.
- `evidence`: objects with nonempty string `kind` and `summary`. Common kinds are
  `runtime`, `source` and `shipped_lua`; identify the actual observation or
  path/symbol and scope. A source read is not a live test.
- `candidate_destination`: obvious artifact/path or `unassigned`; a hint, not an
  authority decision. Capture does not investigate destinations.

Capture omits `review`. Never invent a source/run/profile. Keep records concise;
do not paste logs, search history or session state dumps. The example profile
is illustrative.
