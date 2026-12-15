import { useMemo, useState } from "react";
import type { Mapping, Source, Target } from "../types";

interface Props {
  sources: Source[];
  targets: Target[];
  mapping: Mapping;
  onChange: (mapping: Mapping) => void;
}

/** One row per vendor source; each source can go to several of the user's models/groups. */
export function MappingTable({ sources, targets, mapping, onChange }: Props) {
  const [filter, setFilter] = useState("");

  const targetsBySource = useMemo(() => {
    const out: Record<string, string[]> = {};
    for (const [target, srcs] of Object.entries(mapping)) {
      for (const s of srcs) (out[s] ??= []).push(target);
    }
    return out;
  }, [mapping]);

  const targetNames = useMemo(() => new Set(targets.map((t) => t.name)), [targets]);

  const assign = (source: string, target: string) => {
    if (!targetNames.has(target)) return;
    const current = mapping[target] ?? [];
    if (current.includes(source)) return;
    onChange({ ...mapping, [target]: [...current, source] });
  };

  const unassign = (source: string, target: string) => {
    const rest = (mapping[target] ?? []).filter((s) => s !== source);
    const next = { ...mapping };
    if (rest.length) next[target] = rest;
    else delete next[target];
    onChange(next);
  };

  const shown = sources.filter((s) => s.name.toLowerCase().includes(filter.toLowerCase()));
  const mappedCount = sources.filter((s) => targetsBySource[s.name]?.length).length;

  return (
    <div>
      <div className="row">
        <input placeholder="Filter vendor rows…" value={filter} onChange={(e) => setFilter(e.target.value)} />
        <span className="muted">
          {mappedCount} of {sources.length} vendor rows mapped
        </span>
      </div>
      <datalist id="targets">
        {targets.map((t) => (
          <option key={t.name} value={t.name}>
            {t.isGroup ? "Group" : t.kind}
          </option>
        ))}
      </datalist>
      <table className="mapping">
        <thead>
          <tr>
            <th>Vendor row</th>
            <th className="num">Effects</th>
            <th>Your models / groups</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((s) => (
            <tr key={s.name} className={targetsBySource[s.name]?.length ? "" : "unmapped"}>
              <td>{s.name}</td>
              <td className="num">{s.effects}</td>
              <td>
                {(targetsBySource[s.name] ?? []).map((t) => (
                  <span key={t} className="chip">
                    {t}
                    <button title="Remove" onClick={() => unassign(s.name, t)}>
                      ×
                    </button>
                  </span>
                ))}
                <input
                  className="add"
                  list="targets"
                  placeholder="add…"
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      assign(s.name, e.currentTarget.value);
                      e.currentTarget.value = "";
                    }
                  }}
                  onChange={(e) => {
                    // Picking from the datalist fills the exact name: assign straight away.
                    if (targetNames.has(e.currentTarget.value)) {
                      assign(s.name, e.currentTarget.value);
                      e.currentTarget.value = "";
                    }
                  }}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
