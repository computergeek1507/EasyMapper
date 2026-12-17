# Architecture

```
Browser UI (React)  ──HTTP──  backend (FastAPI, 127.0.0.1 only)  ──spawns──►  xLights --headless
                                │
                                ├─ package.py  open .xsq / extract .xsqz/.zip (zip-slip checked)
                                ├─ layout.py   your xlights_rgbeffects.xml: models, groups, submodels
                                ├─ sequence.py vendor .xsq: rows with effects, timing tracks
                                ├─ matcher.py  the mapping plan, when the package has the vendor layout
                                ├─ automap.py  name-based suggestions, for a bare .xsq
                                ├─ shapes.py   position of every light, for the two layout drawings
                                ├─ xmap.py     xLights Import dialog .xmap read/write
                                ├─ remap.py    write the mapped .xsq
                                └─ render.py   stage a show folder, run xLights, collect .fseq
```

## Mapping: target → sources

A mapping is `{your model or group: [vendor row, ...]}`, the same direction as xLights'
Import dialog and `.xmap` files (column 1 = your model, column 4 = vendor row).

- **One to one / one to many:** the vendor `<Element>` row (all its layers, submodel
  and strand layers) is copied under your model's name.
- **Many to one:** later sources' layers are appended as extra layers.
- **Submodels and strands:** either side may be `Model/Submodel` or `Model/Strand`. Once a model has submodel
  rows of its own, only those are used; otherwise vendor submodel effects follow where the names match.
- Unmapped vendor rows are dropped; timing tracks are kept as they are.

### Why copying rows works

Every `<Effect>` refers to the shared `<EffectDB>` (settings) and `<ColorPalettes>`
tables by index (`ref=`, `palette=`). Moving whole rows between names leaves those tables
and indexes untouched, so no re-indexing is needed.

### Whole-house groups

The top rows of a sequence are backgrounds and the bottom rows draw over everything. A vendor background never goes
to an "Override" group, nor the reverse. The vendor's side is its row position; the user's side is the group name
("override", "last", "bottom") or where the group sits in the sequences of the show folder.

### What changes inside the effects

- A single vendor prop on a group gets the "Per Model" render style, and a group effect on a single prop loses it
  (as xLights' Import does).
- A singing prop uses a face it really has. Picture faces it lacks are stored in the sequence
  (`<FaceDefinitions>`, pictures in `<SequenceMedia>`), so they survive a reopen.

`matcher.py` is a copy of `map_vendor.py` from the xlights-mcp-server `vendor-mapping` skill: change both together.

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
- 2026-12-17: two songs mapped onto a 404-model layout match xLights 2026.22's own Import of the same `.xmap`,
  apart from two moving head channels.

## Known limits / next steps

1. Node mapping (xmap rows with the node column).
2. Previews: per-model GIF/clip of the mapped result before rendering everything.
3. Uploads/file pickers in the UI (today paths are typed in; the app is local).
4. macOS: the sandboxed xLights can only read bookmarked folders, so staging must sit
   in a folder xLights has access to.
5. Later: layout editor, hosted mode (Linux xLights in a container).
