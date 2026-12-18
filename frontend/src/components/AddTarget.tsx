import { useMemo, useRef, useState } from "react";
import type { Mapping, Target } from "../types";

type Kind = "all" | "group" | "prop" | "part";
interface Option { name: string; kind: Kind; label: string; parts: number; sub?: string }

interface Props {
  source: string;          // the vendor row this box adds to: its words bring the likeliest targets to the top
  targets: Target[];
  mapping: Mapping;
  taken: string[];
  onPick: (target: string) => void;
}

const MAX = 80;
const FILLER = new Set(["group", "grp", "all", "the", "and", "of"]);
const wordsOf = (s: string) => s.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w && !FILLER.has(w));

/** "+ add" with a filtered list: every typed word must appear in the name, narrowed by kind.
 *  A prop with submodels opens to its parts (▸ button or →); ← or Backspace in an empty box goes back. */
export function AddTarget({ source, targets, mapping, taken, onPick }: Props) {
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [kind, setKind] = useState<Kind>("all");
  const [onlyEmpty, setOnlyEmpty] = useState(false);
  const [inside, setInside] = useState<string | null>(null);     // the prop whose parts are listed
  const [cursor, setCursor] = useState(0);
  const box = useRef<HTMLDivElement>(null);

  // Built and filtered only while this row's list is open: the table has a box per row and re-renders on every hover.
  const options = useMemo<Option[]>(
    () => open ? [
      ...targets.map((t) => ({ name: t.name, kind: (t.isGroup ? "group" : "prop") as Kind, label: t.isGroup ? "Group" : t.kind, parts: t.submodels.length })),
      ...targets.flatMap((t) => t.submodels.map((s) => ({ name: `${t.name}/${s}`, kind: "part" as Kind, label: "Submodel", parts: 0, sub: s }))),
    ] : [],
    [targets, open],
  );

  const hits = useMemo(() => {
    const words = text.toLowerCase().split(/\s+/).filter(Boolean);
    // the vendor row's own name: what it is made of ("... - Front Spiral GROUP" -> front, spiral, ...)
    const hint = new Set(wordsOf(source.includes("/") ? source.split("/").slice(1).join(" ") : source));
    const near = (o: Option) => wordsOf(o.sub ?? o.name).filter((w) => hint.has(w)).length;
    const list = options.filter((o) => {
      if (taken.includes(o.name) || (onlyEmpty && mapping[o.name]?.length)) return false;
      if (inside !== null) return o.kind === "part" && o.name.startsWith(inside + "/") && words.every((w) => o.sub!.toLowerCase().includes(w));
      if (kind !== "all" && o.kind !== kind) return false;
      if (kind === "all" && o.kind === "part" && !words.length) return false;   // parts stay inside their prop until you type
      return words.every((w) => o.name.toLowerCase().includes(w));
    });
    return list.map((o, i) => ({ o, i, n: near(o) })).sort((a, b) => b.n - a.n || a.i - b.i).map((x) => x.o);
  }, [options, text, kind, taken, onlyEmpty, mapping, inside, source]);
  const shown = hits.slice(0, MAX);

  const pick = (name: string) => {
    onPick(name);
    setText("");
    setCursor(0);
  };
  const enter = (prop: string) => { setInside(prop); setText(""); setCursor(0); };
  const leave = () => { setInside(null); setCursor(0); };

  return (
    <div
      className="addtarget"
      ref={box}
      onBlur={(e) => {
        if (!box.current?.contains(e.relatedTarget as Node)) { setOpen(false); setInside(null); }
      }}
    >
      <input
        className="add"
        placeholder={inside ? "filter parts" : "+ add"}
        value={text}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          setText(e.target.value);
          setCursor(0);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          const cur = shown[cursor];
          if (e.key === "ArrowDown") { e.preventDefault(); setCursor((c) => Math.min(c + 1, shown.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setCursor((c) => Math.max(c - 1, 0)); }
          else if (e.key === "ArrowRight" && cur?.parts && !text) { e.preventDefault(); enter(cur.name); }
          else if ((e.key === "ArrowLeft" || e.key === "Backspace") && inside && !text) { e.preventDefault(); leave(); }
          else if (e.key === "Enter" && cur) { e.preventDefault(); pick(cur.name); }
          else if (e.key === "Escape") { if (inside) leave(); else setOpen(false); }
        }}
      />
      {open && (
        <div className="addlist" tabIndex={-1}>
          {inside ? (
            <div className="addkinds">
              <button onMouseDown={(e) => e.preventDefault()} onClick={leave}>← back</button>
              <span className="addinside">Parts of <b>{inside}</b></span>
            </div>
          ) : (
            <div className="addkinds">
              {(["all", "group", "prop", "part"] as Kind[]).map((k) => (
                <button key={k} className={kind === k ? "on" : ""} onMouseDown={(e) => e.preventDefault()} onClick={() => { setKind(k); setCursor(0); }}>
                  {{ all: "All", group: "Groups", prop: "Props", part: "Submodels" }[k]}
                </button>
              ))}
              <label className="muted check" onMouseDown={(e) => e.preventDefault()}>
                <input type="checkbox" checked={onlyEmpty} onChange={(e) => setOnlyEmpty(e.target.checked)} /> Only empty
              </label>
            </div>
          )}
          {shown.map((o, i) => (
            <div
              key={o.name}
              className={"addopt" + (i === cursor ? " cur" : "")}
              onMouseDown={(e) => e.preventDefault()}
              onMouseEnter={() => setCursor(i)}
              onClick={() => pick(o.name)}
            >
              <span>{inside ? o.sub : o.name}</span>
              <span className="addside">
                <span className="muted">{o.label}</span>
                {o.parts > 0 && kind !== "part" && (
                  <button className="addparts" title="Show this prop's submodels (→)"
                    onMouseDown={(e) => e.preventDefault()} onClick={(e) => { e.stopPropagation(); enter(o.name); }}>
                    ▸ {o.parts} part{o.parts === 1 ? "" : "s"}
                  </button>
                )}
              </span>
            </div>
          ))}
          <div className="muted addcount">
            {hits.length === 0 ? "No match" : hits.length > MAX ? `${MAX} of ${hits.length}: type more to narrow` : `${hits.length} match${hits.length === 1 ? "" : "es"}`}
            {!inside && kind === "all" && !text && " · ▸ opens a prop's submodels, or type a part's name"}
          </div>
        </div>
      )}
    </div>
  );
}
