# Architecture

```
Browser UI (React)  ──HTTP──  backend (FastAPI, 127.0.0.1 only)  ──spawns──►  xLights --headless
                                │
                                ├─ package.py  open .xsq / extract .xsqz/.zip (zip-slip checked)
                                ├─ layout.py   your xlights_rgbeffects.xml: models, groups, submodels
                                ├─ sequence.py vendor .xsq: rows with effects, timing tracks
                                ├─ automap.py  name-based suggestions
                                ├─ xmap.py     xLights Import dialog .xmap read/write
                                ├─ remap.py    write the mapped .xsq
                                └─ render.py   stage a show folder, run xLights, collect .fseq
```

## Mapping: target → sources

A mapping is `{your model or group: [vendor row, ...]}`, the same direction as xLights'
Import dialog and `.xmap` files (column 1 = your model, column 4 = vendor row).

- **One to one / one to many:** the vendor `<Element>` row (all its layers, submodel
  and strand layers) is copied under your model's name.
- **Many to one:** later sources' model-level `<EffectLayer>`s are appended as extra
  layers. Their submodel/strand layers aren't merged yet (reported as a warning).
- Unmapped vendor rows are dropped; timing tracks are kept as they are.

### Why copying rows works

Every `<Effect>` refers to the shared `<EffectDB>` (settings) and `<ColorPalettes>`
tables by index (`ref=`, `palette=`). Moving whole rows between names leaves those tables
and indexes untouched, so no re-indexing is needed.

## Rendering

The render folder is built so the vendor's media resolves the way it did in the
vendor's own show:

- **Package (`.xsqz`/`.zip`):** the extracted package's show root (the folder holding
  its `xlights_rgbeffects.xml`) becomes the show folder. Your
  `xlights_rgbeffects.xml` / `xlights_networks.xml` replace the vendor's (theirs is
  kept as `vendor_xlights_rgbeffects.xml`), and the mapped `.xsq` is written next to the
  vendor's.
- **Bare `.xsq`:** a fresh folder holds your layout and the mapped sequence. The
  sequence's own folder is passed as the media directory (`-m`).

Then `xLights --headless -s <show> --outputdir <out> [-m <media>] <mapped.xsq>`
(exit code 0 = success).

## Validated (2026-12-14, xLights 2026.x on Windows)

- Jav "Gone Gone Gone" BASIC `.xsqz` (video, shader, mp3) rendered headless against
  its own layout in ~17 s with no dialogs.
- The same package mapped onto a 390-model layout (21 group/model mappings)
  rendered in ~11 s to 144k channels. `--fseqcmp` against an empty-mapping render showed
  exactly the mapped models and their group members lit.
- Still to do: byte comparison against xLights' own Import dialog with the same `.xmap`.

## Known limits / next steps

1. Compare against xLights' Import result (`xLights --fseqcmp -s <show> a.fseq b.fseq`)
   and adopt its row-order rule where mapped targets share pixels.
2. Submodel / strand / node mapping (xmap rows with strand/node columns).
3. Smarter auto map: the vendor layout (kept in the package) gives model types and
   sizes, so match on type and pixel count, not only name.
4. Effect render-style conversion between model types (xLights' "convert render style").
5. Previews: per-model GIF/clip of the mapped result before rendering everything.
6. Uploads/file pickers in the UI (today paths are typed in; the app is local).
7. macOS: the sandboxed xLights can only read bookmarked folders, so staging must sit
   in a folder xLights has access to.
8. Later: layout editor, hosted mode (Linux xLights in a container).
