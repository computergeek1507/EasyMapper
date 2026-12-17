import { memo, useMemo, useState } from "react";
import { sourceColor } from "../colors";
import type { ChoiceInfo, Mapping, Source, Target } from "../types";

interface Props {
  sources: Source[];
  targets: Target[];
  mapping: Mapping;
  choices: Record<string, ChoiceInfo[]>;
  highlight: string | null;
  onHighlight: (source: string | null) => void;
  onChange: (mapping: Mapping) => void;
  ignored: string[];
  onIgnore: (source: string, ignored: boolean) => void;
}

/** Every model, group and submodel as suggestions; kept apart because hovering re-renders the table. */
const TargetList = memo(function TargetList({ targets }: { targets: Target[] }) {
  return (
    <datalist id="targets">
      {targets.map((t) => (
        <option key={t.name} value={t.name}>
          {t.isGroup ? "Group" : t.kind}
        </option>
      ))}
      {targets.flatMap((t) => t.submodels.map((s) => <option key={`${t.name}/${s}`} value={`${t.name}/${s}`}>Submodel</option>))}
    </datalist>
  );
});

/** One row per vendor source; each can go to several of the user's models/groups. */
export function MappingTable({ sources, targets, mapping, choices, highlight, onHighlight, onChange, ignored, onIgnore }: Props) {
  const [filter, setFilter] = useState("");
  const [onlyReview, setOnlyReview] = useState(false);
  const [showParts, setShowParts] = useState(false);

  const targetsBySource = useMemo(() => {
    const out: Record<string, string[]> = {};
    for (const [target, srcs] of Object.entries(mapping)) for (const s of srcs) (out[s] ??= []).push(target);
    return out;
  }, [mapping]);

  const targetNames = useMemo(() => new Set(targets.flatMap((t) => [t.name, ...t.submodels.map((s) => `${t.name}/${s}`)])), [targets]);
  const groups = useMemo(() => new Set(targets.filter((t) => t.isGroup).map((t) => t.name)), [targets]);

  const confidenceOf = (target: string, source: string): ChoiceInfo | undefined =>
    choices[target]?.find((c) => c.source === source);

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

  const isIgnored = (s: Source) => ignored.includes(s.parent ?? s.name);

  const needsReview = (s: Source) =>
    (!targetsBySource[s.name]?.length && !isIgnored(s)) ||
    (targetsBySource[s.name] ?? []).some((t) => confidenceOf(t, s.name)?.confidence === "low");

  const shown = sources.filter(
    (s) => (showParts || onlyReview || !s.parent || filter !== "") && s.name.toLowerCase().includes(filter.toLowerCase()) && (!onlyReview || needsReview(s)),
  );

  return (
    <div>
      <div className="row">
        <input placeholder="Filter vendor rows…" value={filter} onChange={(e) => setFilter(e.target.value)} />
        <label className="muted check">
          <input type="checkbox" checked={onlyReview} onChange={(e) => setOnlyReview(e.target.checked)} /> Only rows to review
        </label>
        <label className="muted check">
          <input type="checkbox" checked={showParts} onChange={(e) => setShowParts(e.target.checked)} /> Show submodels ({sources.filter((s) => s.parent).length})
        </label>
      </div>
      <TargetList targets={targets} />
      <table className="mapping">
        <thead>
          <tr>
            <th>Vendor row</th>
            <th className="num">Effects</th>
            <th>Goes to</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((s) => {
            const mapped = targetsBySource[s.name] ?? [];
            return (
              <tr
                key={s.name}
                className={(mapped.length ? "" : "unmapped ") + (highlight === s.name ? "hl" : "")}
                onMouseEnter={() => onHighlight(s.name)}
                onMouseLeave={() => onHighlight(null)}
              >
                <td className={s.parent ? "part" : ""}>
                  <span className="swatch" style={{ background: sourceColor(s.name) }} />
                  {s.name}
                </td>
                <td className="num">{s.effects}</td>
                <td>
                  {mapped.length === 0 && <span className="badge none">{isIgnored(s) ? "ignored" : "not used"}</span>}
                  {mapped.map((t) => {
                    const c = confidenceOf(t, s.name);
                    return (
                      <span key={t} className={`chip ${c?.confidence ?? "manual"}`} title={c ? `${c.confidence}: ${c.reason}` : "set by you"}>
                        {groups.has(t) && <span className="g">G</span>}
                        {t}
                        <button title="Remove" onClick={() => unassign(s.name, t)}>
                          ×
                        </button>
                      </span>
                    );
                  })}
                  <input
                    className="add"
                    list="targets"
                    placeholder="+ add"
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        assign(s.name, e.currentTarget.value);
                        e.currentTarget.value = "";
                      }
                    }}
                    onChange={(e) => {
                      if (targetNames.has(e.currentTarget.value)) {
                        assign(s.name, e.currentTarget.value);
                        e.currentTarget.value = "";
                      }
                    }}
                  />
                  {!s.parent && (
                    <button className="link" title="Leave this vendor prop and its submodels out of auto map" onClick={() => onIgnore(s.name, !isIgnored(s))}>
                      {isIgnored(s) ? "use again" : "ignore"}
                    </button>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
