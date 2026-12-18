# Developing EasyMapper

## The matcher has two homes

`backend/seqmapper/matcher.py` is an exact copy of `.claude/skills/vendor-mapping/scripts/map_vendor.py` in
[xlights-mcp-server](https://github.com/derwin12/xlights-mcp-server) (the `vendor-mapping` skill). Change one,
copy it to the other, and keep the skill's `SKILL.md` decision tree in step. The engine is generic: no show's prop
names in the code; anything specific to one show goes in that show's `show_mapping.json`.

## Changing a rule

1. Review a song: `backend\.venv\Scripts\python tools\look.py <package> --layout <show>\xlights_rgbeffects.xml`
   (every vendor row and where it lands), or open it in the app.
2. Change `matcher.py` for every layout, not just the one in front of you.
3. Before/after over all test songs (one package path per line in `tools/songs.txt`, git-ignored):
   `backend\.venv\Scripts\python tools\compare.py --layout <show>\xlights_rgbeffects.xml`
   Only what the change was meant to move may move; no song may lose effects or lit props by accident.
4. A test in `backend/tests/test_matcher.py` with a small made-up layout, then `python -m pytest` in `backend`.
5. Restart the app (`backend\.venv\Scripts\seqmapper.exe`) and look at the song again.

## Releasing

Bump `backend/seqmapper/__init__.py` and `backend/pyproject.toml`, push, then push a tag `vX.Y.Z`. GitHub Actions
tests, builds `EasyMapper.exe` and `EasyMapper-mac.zip` and attaches both to a release. A local build: `python packaging\build_app.py [outdir]`
(close any running EasyMapper.exe first, or give another output folder).

## Rendering check

After a render the app runs `xLights --fseqcmp` against an all-dark render to mark props that never lit (they
blink red). xLights can print a log line into the middle of that table (a controller it cannot reach);
`render.parse_cmp` recovers such rows by name prefix and channel count.
