# Simulation and layout evidence

Keep maintained schematics, RTL, firmware and generator scripts in their source
folders. Keep small, reviewable characterization reports here, grouped under
`characterization/{digital,dac,voice,gf180}/`. Keep selected presentation images
in `images/` and completed audio examples in `audio/`.

Generated layouts, extracted netlists, simulator decks, traces, logs and raw data
belong together under `build/`, which is ignored by Git:

- `build/layout/{generated,banks,selectors,selectors_bbm,vca}`: current layout bundles.
- `build/layout/dac-trials`: earlier placement and switch-area experiments.
- `build/renders/<run-name>`: offline six-voice simulations, including unsuccessful runs.

Reports inside a build bundle stay beside the data they describe. Copy a small
report here when it is useful as a reviewed baseline; retain its conditions and
limitations. Failed characterization reports remain useful diagnostic evidence.
A report's `success` flag is scoped to its stated checks, not chip signoff.
`audio/six_voice_pilot.*` is the completed 40 ms nominal transistor simulation;
it does not establish calibrated pitch, distortion, noise or silicon performance.

Historical tool paths within report payloads describe the original runs; new
scripts use the locations above.

Regenerate artifacts with the existing Make targets. Render instructions are in
[RENDERING.md](../docs/RENDERING.md). Configuration JSON and firmware/vendor
manifests stay with their owning source. Do not blanket-ignore `*.json`.
