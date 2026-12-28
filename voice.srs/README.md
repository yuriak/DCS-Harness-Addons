# Short radio announcements

Core 2.x with generated [DCS-gRPC 9bb12cf SrsService](https://github.com/DCS-gRPC/rust-server/blob/9bb12cfb31bd9ccc364f38fa6d835ba6a371a969/protos/dcs/srs/v0/srs.proto).
Use an existing SRS server and configured DCS-gRPC TTS provider. A missing listener
can use group text. Without the optional package, use Core F10 directly.

## Quick start

Run in the Core checkout with the resident active. Replace the path if needed.

```sh
python tools/src/py/dcs_harness.py --args-json '{"path":"../DCS-Harness-Addons/voice.srs"}' addons link
python tools/src/py/dcs_harness.py --args-json '{"id":"voice.srs"}' addons plan
python tools/src/py/dcs_harness.py --args-json '{"id":"voice.srs","trust":"REVIEWED_DIGEST"}' addons enable
python tools/src/py/dcs_harness.py --args-json '{"id":"voice.srs","command":"probe"}' addons run
python tools/src/py/dcs_harness.py --args-json '{"id":"voice.srs","command":"clients"}' addons run
```

Resolve the group ID and coalition in the current session. Confirm the intended listeners
and frequency. After `session attach` and explicit player authorization through `control resume`,
supply those returned identities and a new operation ID at the outer level.

```sh
python tools/src/py/dcs_harness.py --args-json '{"id":"voice.srs","command":"say","guard":{"session_epoch":"CURRENT","generation":2,"workspace_id":"WORKSPACE","resident_instance_id":"RESIDENT","operation_id":"voice-01"},"args":{"group_id":41,"coalition":"blue","frequency":251000000,"text":"Gate one."}}' addons run
```

The optional provider is one of win, azure, aws or gcloud with an existing default
voice. Omit it to inherit the DCS-gRPC configuration. Optional position is an object
with lat, lon in degrees and alt in MSL metres. A group ID limits fallback text.
Radio can reach other tuned listeners. Probe the actual descriptor with
`grpc describe dcs.srs.v0.SrsService Transmit`. The native `grpc call` request uses
the same guard and these fields inside its arguments.

```json
{"service":"dcs.srs.v0.SrsService","method":"Transmit","request":{"coalition":"COALITION_BLUE","frequency":251000000,"ssml":"Gate one.","plaintext":"Gate one.","async":false},"timeout":5}
```

Use GetClients with an empty request first. A known missing service, an empty list
or no tuned group listener falls back to scoped text. The queue serializes across
sources sharing a frequency and session, admits up to 32 requests in total and
expires waiting work after 12 real seconds. Each call uses a five-second RPC deadline.
A timeout after submission has unknown effect. Inspect events and logs before
considering further action. Duration, text visibility and hearing are separate evidence.
A value of 251 Hz is refused. Never paste credentials into a request.

Mute, pause or take over to interrupt waiting work. Resume requires a fresh
guard. The previous queue cannot regain permission even after a quick resume.
A missing or stale guard blocks transmission and fallback text. An in-progress transmission may continue.
Use `--args-json '{"id":"voice.srs"}' addons disable`, then link with `replace:true`
and review the new digest for upgrades. SRS remains player-owned.
