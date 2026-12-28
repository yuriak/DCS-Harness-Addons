# Three temperatures from one source

This is a reading-only example for Core 2.0. No account, module, executable entry or enabled adapter is needed to read it. For authoring install Core authoring and either use Mission Editor manually or enable author.sortie. Use absolute paths from a fresh folder.

1. Create a baseline with `python tools/src/py/dcs_harness.py --args-json '{"aircraft":"Su-27","output":"/tmp/baseline.miz","markers":true}' mission create`. Read the returned checks and retain the source digest.
2. For each entry in variants.json, start from the same immutable baseline. Follow the author.sortie weather recipe with its temperature and a fresh output. Alternatively change only temperature on a copy in Mission Editor. Save the manually edited file separately.
3. For the cold variant run `python tools/src/py/dcs_harness.py --args-json '{"base":"/tmp/baseline.miz","path":"/tmp/cold.miz","allow":["/mission/weather/season/temperature"],"expect":{"/mission/weather/season/temperature":13}}' mission diff`. Look for exactly one semantic change from 20 to 13, the same Player and unchanged script digests. Repeat with 5 and 30. Original bytes must remain identical. Archive, data, object and live checks are separate.
4. Counterexample for review. On a separate copy change the aircraft and remove one startup action in the editor. Save and diff. Use mission accept with the same base, path and allow, both returned digests, the aircraft change_id and a specific reason. Pass the returned sidecar as history to mission verify. The deleted action must still be unexpected. Restore it from a fresh copy, review the new diff and request a fresh approval. An earlier sidecar cannot authorize a different file.
5. If the output differs in unrelated fields or pydcs cannot read it, keep the original and comparison. Return to the editor or inspect the data with readback=false. Leave unknown evidence explicit. After manually loading the selected file, use session attach to check the new world and player. Stop there unless the player asks for further action.

## Local lifecycle

From Core use `addons import` with a path to this folder, then `addons plan` with id `examples.weather-remix`. Review the listed source and effects and pass that id and the exact digest as trust to `addons enable`. Use `addons disable` and then `addons remove` with the same id to unregister. For updates disable, import with replace set to true and review the new plan. Keep private outputs and independent installations under player control.
