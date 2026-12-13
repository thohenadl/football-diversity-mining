// Freie Pivot-Auswertung über die Faktentabelle: Zeilen (1–2 Dimensionen) × Spalten, Kennzahl als Heatmap.
import { useMemo, useState } from "react";
import { DIMENSIONS, FLAGS, pct, stat, type Fact, type Flag } from "./data";
import { useTip } from "./charts";

type Measure = { key: string; label: string; value: (rows: Fact[]) => number | null; fmt: (v: number | null) => string };

const MEASURES: Measure[] = [
  { key: "n", label: "Anzahl Spieler", value: (r) => r.length, fmt: (v) => (v === null ? "–" : String(v)) },
  ...FLAGS.flatMap((f): Measure[] => [
    { key: `share:${f.key}`, label: `Anteil: ${f.label}`, value: (r) => stat(r, f.key as Flag).share, fmt: (v) => pct(v) },
    { key: `yes:${f.key}`, label: `Anzahl: ${f.short}`, value: (r) => stat(r, f.key as Flag).yes, fmt: (v) => (v === null ? "–" : String(v)) },
    { key: `cov:${f.key}`, label: `Abdeckung: ${f.short}`, value: (r) => stat(r, f.key as Flag).coverage, fmt: (v) => pct(v) },
  ]),
];

const dim = (k: string) => DIMENSIONS.find((d) => d.key === k)!;

export function Pivot({ rows }: { rows: Fact[] }) {
  const [r1, setR1] = useState("league");
  const [r2, setR2] = useState("");
  const [col, setCol] = useState("rank_bucket");
  const [mKey, setMKey] = useState("share:foreign_born");
  const [minN, setMinN] = useState(1);
  const [sort, setSort] = useState<"label" | "value">("label");
  const tip = useTip();
  const m = MEASURES.find((x) => x.key === mKey)!;
  const isShare = mKey.startsWith("share:") || mKey.startsWith("cov:");

  const model = useMemo(() => {
    const rowKey = (f: Fact) => [dim(r1).get(f), r2 ? dim(r2).get(f) : ""].join("\u0000");
    const colKey = (f: Fact) => (col ? dim(col).get(f) : "Gesamt");
    const cells = new Map<string, Fact[]>();
    const rowAll = new Map<string, Fact[]>();
    const colAll = new Map<string, Fact[]>();
    for (const f of rows) {
      const rk = rowKey(f), ck = colKey(f);
      const add = (map: Map<string, Fact[]>, k: string) => { const l = map.get(k); if (l) l.push(f); else map.set(k, [f]); };
      add(cells, rk + "\u0001" + ck); add(rowAll, rk); add(colAll, ck);
    }
    const cols = [...colAll.keys()].sort((a, b) => a.localeCompare(b, "de", { numeric: true }));
    let rks = [...rowAll.keys()].filter((k) => rowAll.get(k)!.length >= minN);
    rks.sort(sort === "label"
      ? (a, b) => a.localeCompare(b, "de", { numeric: true })
      : (a, b) => (m.value(rowAll.get(b)!) ?? -1) - (m.value(rowAll.get(a)!) ?? -1));
    const values = rks.flatMap((rk) => cols.map((c) => { const l = cells.get(rk + "\u0001" + c); return l && l.length >= minN ? m.value(l) : null; }));
    const max = Math.max(0, ...values.filter((v): v is number => v !== null));
    return { cells, rowAll, colAll, cols, rks, max };
  }, [rows, r1, r2, col, m, minN, sort]);

  const cell = (list: Fact[] | undefined) => {
    if (!list || list.length < minN) return { v: null as number | null, style: {} };
    const v = m.value(list);
    const t = v === null || !model.max ? 0 : v / model.max;
    // Sequentiell, ein Farbton: Deckkraft des Blau nach Wert; Text bleibt in Textfarbe
    return { v, style: { background: `color-mix(in srgb, var(--seq) ${Math.round(t * 85)}%, transparent)`, color: t > 0.55 ? "var(--on-seq)" : undefined } };
  };

  const exportCsv = () => {
    const head = [dim(r1).label, ...(r2 ? [dim(r2).label] : []), ...model.cols, "Gesamt"];
    const lines = [head, ...model.rks.map((rk) => [
      ...rk.split("\u0000").slice(0, r2 ? 2 : 1),
      ...model.cols.map((c) => cell(model.cells.get(rk + "\u0001" + c)).v ?? ""),
      m.value(model.rowAll.get(rk)!) ?? "",
    ])];
    const csv = lines.map((l) => l.map((x) => `"${String(x).replace(/"/g, '""')}"`).join(";")).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + csv], { type: "text/csv" }));
    a.download = "pivot.csv";
    a.click();
  };

  const tipFor = (label: string, list: Fact[] | undefined) => {
    if (!list) return null;
    return (
      <>
        <b>{label}</b>
        <div>{m.label}: {m.fmt(m.value(list))}</div>
        <div>Spieler: {list.length}</div>
        {isShare && FLAGS.filter((f) => mKey.endsWith(f.key)).map((f) => {
          const s = stat(list, f.key);
          return <div key={f.key}>ja: {s.yes} · bekannt: {s.known} · Abdeckung {pct(s.coverage)}</div>;
        })}
      </>
    );
  };

  const Sel = ({ value, set, allowEmpty }: { value: string; set: (v: string) => void; allowEmpty?: string }) => (
    <select value={value} onChange={(e) => set(e.target.value)}>
      {allowEmpty && <option value="">{allowEmpty}</option>}
      {DIMENSIONS.map((d) => <option key={d.key} value={d.key}>{d.label}</option>)}
    </select>
  );

  return (
    <section>
      <div className="controls">
        <label>Zeilen <Sel value={r1} set={setR1} /></label>
        <label>dann <Sel value={r2} set={setR2} allowEmpty="—" /></label>
        <label>Spalten <Sel value={col} set={setCol} allowEmpty="— (nur Gesamt)" /></label>
        <label>Kennzahl
          <select value={mKey} onChange={(e) => setMKey(e.target.value)}>
            {MEASURES.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}
          </select>
        </label>
        <label>min. Spieler je Zelle <input type="number" min={1} value={minN} onChange={(e) => setMinN(Math.max(1, Number(e.target.value)))} /></label>
        <label>Sortierung
          <select value={sort} onChange={(e) => setSort(e.target.value as "label" | "value")}>
            <option value="label">nach Name</option><option value="value">nach Gesamt</option>
          </select>
        </label>
        <button onClick={exportCsv}>CSV exportieren</button>
      </div>
      <div className="pivot-wrap">
        <table className="pivot">
          <thead>
            <tr>
              <th>{dim(r1).label}</th>
              {r2 && <th>{dim(r2).label}</th>}
              {col && model.cols.map((c) => <th key={c} className="num">{c}</th>)}
              <th className="num total">Gesamt</th>
            </tr>
          </thead>
          <tbody>
            {model.rks.map((rk) => {
              const [a, b] = rk.split("\u0000");
              const all = model.rowAll.get(rk)!;
              return (
                <tr key={rk}>
                  <th>{a}</th>
                  {r2 && <th>{b}</th>}
                  {col && model.cols.map((c) => {
                    const list = model.cells.get(rk + "\u0001" + c);
                    const { v, style } = cell(list);
                    return (
                      <td key={c} className="num" style={style}
                          onMouseMove={(e) => list && tip.show(e, tipFor(`${a}${b ? " · " + b : ""} · ${c}`, list))} onMouseLeave={tip.hide}>
                        {m.fmt(v)}
                      </td>
                    );
                  })}
                  <td className="num total" onMouseMove={(e) => tip.show(e, tipFor(`${a}${b ? " · " + b : ""}`, all))} onMouseLeave={tip.hide}>
                    {m.fmt(m.value(all))}
                  </td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr>
              <th colSpan={r2 ? 2 : 1}>Gesamt</th>
              {col && model.cols.map((c) => <td key={c} className="num">{m.fmt(m.value(model.colAll.get(c)!))}</td>)}
              <td className="num total">{m.fmt(m.value(rows))}</td>
            </tr>
          </tfoot>
        </table>
      </div>
      <p className="note">{model.rks.length} Zeilen · Zellen mit weniger als {minN} Spielern bleiben leer. Hover zeigt Zähler und Abdeckung.</p>
    </section>
  );
}
