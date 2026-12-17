# xMatch

(The code, the commands and this repository are still called `seqmapper`.)

Map a vendor xLights sequence (`.xsqz`, `.zip` or `.xsq`) onto **your** layout and
render the `.fseq`, on your own machine.

xMatch does the mapping itself and hands the rendering to the xLights you already
have installed (`xLights --headless`). It doesn't change xLights or link against it.

## Requirements

- xLights 2026.x installed (`--headless` support). It's found at the usual install
  location, or set `SEQMAPPER_XLIGHTS` to the executable.
- Python 3.11+
- Node 20+ (only to build or develop the UI)

## Run it

```powershell
# backend
cd backend
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"

# UI (build once; the backend serves it)
cd ..\frontend
npm install
npm run build

# start: open http://127.0.0.1:8765
..\backend\.venv\Scripts\seqmapper
```

### Develop

- Backend: `cd backend && .venv\Scripts\seqmapper` (port 8765, `SEQMAPPER_PORT` to change)
- UI with hot reload: `cd frontend && npm run dev` (http://localhost:5173, proxies `/api`)
- Tests: `cd backend && .venv\Scripts\python -m pytest`
- Real render test against installed xLights: set `SEQMAPPER_IT=1` and run pytest again

Working files (extracted packages, staged show folders, renders) go to
`%LOCALAPPDATA%\seqmapper` (`SEQMAPPER_WORK` to change). Nothing is written to your
show folder.

## Scorecard

`python -m seqmapper.scorecard <show folder> <folder with packages>` maps every package onto your layout and
onto the vendor's own layout (which should come back close to 100%). Run it before and after changing the matcher.

## How it works

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
