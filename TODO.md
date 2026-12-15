# TODO

Working list while the app takes shape. Move items to GitHub Issues once they need discussion.

## Now
- [ ] Compare against xLights' own Import: same mapping imported in xLights vs ours, `--fseqcmp -s`
      (xLights automation API, `importSequence` with a JSON mapping, can produce the reference).
- [ ] Why `PC Spinner Left/Right` and `SpinnerStarFlake` are mapped but stay dark in the render
      (Jav "Gone Gone Gone" → ShowFolder3D).
- [ ] Auto map: vendor `Matrix 2` unused, and `Ribbon` (Custom, category "other") never matched.
- [ ] Auto map: whole-show groups. Vendor `All` picked `02 All No Forest No MT` over `01 Everything`.

## Next
- [ ] Remember choices: save the final mapping per layout (and/or offer to write xLights aliases) so the
      next vendor sequence maps better.
- [ ] Test Auto map across more packages (ShowFolder3D has ~25 `.xsqz`); keep a scorecard per package.
- [ ] Library view: list the vendor packages in a folder with status (mapped / rendered / needs review)
      and per-row actions: preview, render, download, edit mapping.
- [ ] File pickers / drag-and-drop instead of typed paths.
- [ ] Keep sessions across a server restart.
- [ ] Clean up old sessions in the work folder (unpacked packages + renders reached 1.4 GB in one day of testing).

## Later
- [ ] Submodel / strand / node mapping.
- [ ] Render-style conversion between model types.
- [ ] Animated preview of the rendered result (needs per-node model geometry).
- [ ] Faces / singing props: face definitions differ between layouts.
- [ ] macOS: sandboxed xLights can only read bookmarked folders, so the staging folder must live in one.
- [ ] Layout editor; hosted mode (Linux xLights in a container).

## Done
- [x] Skeleton: FastAPI + React, mapping by XML row copy, headless render via installed xLights.
- [x] Auto map v2: aliases, categories, families, shadow models, negated group names, confidence + reasons.
- [x] Coverage map (vendor vs your layout) and lit/dark check after render (`--fseqcmp` vs a dark render).
- [x] Test-phase defaults from `backend/dev_defaults.json` (git-ignored).
