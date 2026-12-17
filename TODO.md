# TODO

Working list while the app takes shape. Move items to GitHub Issues once they need discussion.

## Now
- [ ] Moving head dimmer strands: xLights' Import keeps 22 of 86 effects, we keep all; check which looks right.
- [ ] `MH-6` and `BigBulb - 1` are mapped but stay dark in the render (ShowFolderQA).

## Next
- [ ] Remember choices: save the final mapping per layout (and/or offer to write xLights aliases) so the
      next vendor sequence maps better.
- [ ] Library view: list the vendor packages in a folder with status (mapped / rendered / needs review)
      and per-row actions: preview, render, download, edit mapping.
- [ ] File pickers / drag-and-drop instead of typed paths.
- [ ] Keep sessions across a server restart.
- [ ] Clean up old sessions in the work folder (unpacked packages + renders reached 1.4 GB in one day of testing).

## Later
- [ ] Node mapping (submodels and strands are done).
- [ ] Animated preview of the rendered result (needs per-node model geometry).
- [ ] macOS: sandboxed xLights can only read bookmarked folders, so the staging folder must live in one.
- [ ] Layout editor; hosted mode (Linux xLights in a container).

## Done
- [x] Matcher shared with the xlights-mcp-server `vendor-mapping` skill (`matcher.py`): type, name, size, submodels.
- [x] Submodel and strand rows, "Per Model" render style, singing faces (own face, or the vendor's pictures stored
      in the sequence).
- [x] Compared with xLights' own Import on two songs: same result apart from two moving head channels.
- [x] `PC Spinner Left/Right` and `SpinnerStarFlake` stayed dark because they are inactive in the layout; now skipped.
- [x] Scorecard over a folder of packages (`python -m seqmapper.scorecard`).
- [x] Skeleton: FastAPI + React, mapping by XML row copy, headless render via installed xLights.
- [x] Auto map v2: aliases, categories, families, shadow models, negated group names, confidence + reasons.
- [x] Coverage map (vendor vs your layout) and lit/dark check after render (`--fseqcmp` vs a dark render).
- [x] Test-phase defaults from `backend/dev_defaults.json` (git-ignored).
