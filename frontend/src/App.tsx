import { useEffect, useState } from "react";
import { api } from "./api";
import { MappingTable } from "./components/MappingTable";
import type { Health, Mapping, Session } from "./types";

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [session, setSession] = useState<Session | null>(null);
  const [showDir, setShowDir] = useState(localStorage.getItem("showDir") ?? "");
  const [seqPath, setSeqPath] = useState("");
  const [xmapPath, setXmapPath] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.health().then(setHealth).catch((e) => setError(String(e)));
  }, []);

  // Poll while a render runs.
  useEffect(() => {
    if (session?.render.state !== "running") return;
    const t = setInterval(() => api.get(session.id).then(setSession).catch(() => {}), 1000);
    return () => clearInterval(t);
  }, [session?.id, session?.render.state]);

  const run = async (fn: () => Promise<Session>) => {
    setError("");
    setBusy(true);
    try {
      setSession(await fn());
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const openShow = () => {
    localStorage.setItem("showDir", showDir);
    run(() => api.createSession(showDir.trim()));
  };

  const setMapping = (m: Mapping) => session && run(() => api.setMapping(session.id, m));

  const r = session?.render;

  return (
    <main>
      <header>
        <h1>seqmapper</h1>
        <span className="muted">
          {health === null ? "…" : health.xlights ? `xLights: ${health.xlights}` : "xLights not found: set SEQMAPPER_XLIGHTS"}
        </span>
      </header>

      {error && <div className="error">{error}</div>}

      <section>
        <h2>1. Your show folder</h2>
        <div className="row">
          <input className="path" value={showDir} onChange={(e) => setShowDir(e.target.value)} placeholder="E:\\MyShow" />
          <button disabled={busy || !showDir} onClick={openShow}>
            Open
          </button>
        </div>
        {session && (
          <p className="muted">
            {session.targets.filter((t) => !t.isGroup).length} models, {session.targets.filter((t) => t.isGroup).length} groups
          </p>
        )}
      </section>

      {session && (
        <section>
          <h2>2. Vendor sequence</h2>
          <div className="row">
            <input className="path" value={seqPath} onChange={(e) => setSeqPath(e.target.value)} placeholder="C:\\Downloads\\Song.xsqz" />
            <button disabled={busy || !seqPath} onClick={() => run(() => api.loadSequence(session.id, seqPath.trim()))}>
              Load
            </button>
          </div>
          {session.sequence && (
            <p className="muted">
              {session.sequence.sources.length} rows with effects · {session.sequence.timingTracks.length} timing tracks ·{" "}
              {session.sequence.frameMs} ms frames · {session.sequence.durationS.toFixed(1)} s
            </p>
          )}
        </section>
      )}

      {session?.sequence && (
        <section>
          <h2>3. Map</h2>
          <div className="row">
            <button disabled={busy} onClick={() => run(() => api.automap(session.id))}>
              Auto map
            </button>
            <button disabled={busy} onClick={() => setMapping({})}>
              Clear
            </button>
            <input className="path" value={xmapPath} onChange={(e) => setXmapPath(e.target.value)} placeholder="Load .xmap from path" />
            <button disabled={busy || !xmapPath} onClick={() => run(() => api.loadXmap(session.id, xmapPath.trim()))}>
              Load .xmap
            </button>
            <a className="button" href={api.xmapUrl(session.id)}>
              Save .xmap
            </a>
          </div>
          <MappingTable
            sources={session.sequence.sources}
            targets={session.targets}
            mapping={session.mapping}
            onChange={setMapping}
          />
        </section>
      )}

      {session?.sequence && r && (
        <section>
          <h2>4. Render</h2>
          <div className="row">
            <button
              disabled={busy || r.state === "running" || Object.keys(session.mapping).length === 0}
              onClick={() => run(() => api.render(session.id))}
            >
              {r.state === "running" ? "Rendering…" : "Render .fseq"}
            </button>
            {r.state === "done" && (
              <>
                <span>Done in {r.seconds}s</span>
                <a className="button" href={api.downloadUrl(session.id, "fseq")}>
                  Download .fseq
                </a>
                <a className="button" href={api.downloadUrl(session.id, "xsq")}>
                  Download mapped .xsq
                </a>
              </>
            )}
            {r.state === "failed" && <span className="error-text">Render failed {r.error}</span>}
          </div>
          {r.logTail && (
            <details>
              <summary>xLights log</summary>
              <pre>{r.logTail}</pre>
            </details>
          )}
        </section>
      )}
    </main>
  );
}
