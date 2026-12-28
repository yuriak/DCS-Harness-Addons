# Tacview evidence

Use a separately installed [DMS Tacview](https://github.com/Mooker97/dcs-ai-dynamic-missions/tree/ca26138cc47aeb6c3ec37e3e6b2436b4df9a6672/packages/dms-tacview) CLI. No upstream code or models are bundled. Check access and the upstream license locally. If unavailable use Core debrief summarize with Harness events alone.

```sh
python tools/src/py/dcs_harness.py --args-json '{"id":"evidence.dms","command":"summarize","args":{"executable":"/opt/dms/bin/dms-tacview","path":"/tmp/flight.txt.acmi","facts":true}}' addons run > acmi.json
```

Replace absolute paths. Probe takes only executable. Omit facts for a summary. The native equivalents are `dms-tacview summarize flight.txt.acmi --json --facts` and `dms-tacview summarize flight.zip.acmi --json --player TestFlight --points points.json`. Optional points are objects with name, lon, lat and radius_m. sample_dt and track_sample pass through to their dashed CLI options. No player is assumed. Only assign session_id after verifying identity. Pass acmi.json into Core debrief summarize as acmi and add explicit clock alignment when available. DMS facts are algorithmic estimates subject to recording quality, sampling and time offset. Failure or missing data leaves the Harness evidence intact.

## Local lifecycle

From Core use `addons import` with a path to this folder, then `addons plan` with id `evidence.dms`. Review the listed source and effects and pass that id and the exact digest as trust to `addons enable`. Use `addons disable` and then `addons remove` with the same id to unregister. For updates disable, import with replace set to true and review the new plan. Keep private outputs and independent installations under player control.
