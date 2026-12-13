import { useEffect, useMemo, useState } from "react";
import { FLAGS, LINE_LABEL, groupBy, pct, spearman, stat, type Fact, type Flag, type TableRow } from "./data";
import { BarList, Legend, Scatter, TooltipLayer } from "./charts";
import { Pivot } from "./Pivot";
import { MultiSelect } from "./MultiSelect";

// Kategoriale Farben in fester Reihenfolge; die Liga behält ihre Farbe unabhängig vom Filter
const SERIES = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)", "var(--s6)", "var(--s7)", "var(--s8)"];
const TABS = ["Übersicht", "Teams", "Platzierung", "Team-Detail", "Pivot", "Tabelle"] as const;
type Tab = (typeof TABS)[number];

export function App() {
  const [facts, setFacts] = useState<Fact[] | null>(null);
  const [table, setTable] = useState<TableRow[]>([]);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<Tab>("Übersicht");
  const [season, setSeason] = useState("");
  const [leagues, setLeagues] = useState<string[]>([]);
  const [flag, setFlag] = useState<Flag>("foreign_born");
  const [onlyPlayed, setOnlyPlayed] = useState(true);
  const [clubId, setClubId] = useState<number | null>(null);
  const [closed, setClosed] = useState(false);

  useEffect(() => {
    Promise.all([fetch("/api/facts").then((r) => r.json()), fetch("/api/table").then((r) => r.json())])
      .then(([f, t]: [Fact[], TableRow[]]) => {
        setFacts(f); setTable(t);
        const seasons = [...new Set(f.map((x) => x.season))].sort();
        setSeason(seasons[seasons.length - 1] ?? "");
        setLeagues([...new Set(f.map((x) => x.league))].sort());
      })
      .catch((e) => setError(String(e)));
    // Hält den lokalen Server am Leben, solange dieser Tab offen ist
    const es = new EventSource("/api/alive");
    es.onerror = () => { if (es.readyState === EventSource.CLOSED) setClosed(true); };
    return () => es.close();
  }, []);

  const allLeagues = useMemo(() => [...new Set((facts ?? []).map((x) => x.league))].sort(), [facts]);
  const colorOf = (league: string) => SERIES[Math.max(0, allLeagues.indexOf(league)) % SERIES.length];
  const seasons = useMemo(() => [...new Set((facts ?? []).map((x) => x.season))].sort(), [facts]);
  const rows = useMemo(
    () => (facts ?? []).filter((f) => (!season || f.season === season) && leagues.includes(f.league) && (!onlyPlayed || f.league_games > 0)),
    [facts, season, leagues, onlyPlayed],
  );
  const fl = FLAGS.find((x) => x.key === flag)!;

  if (error) return <main className="app"><p className="error">Daten konnten nicht geladen werden: {error}</p></main>;
  if (!facts) return <main className="app"><p className="note">Lade Daten …</p></main>;

  const clubs = [...groupBy(rows, (r) => String(r.club_id)).values()].map((list) => ({
    club_id: list[0].club_id, club: list[0].club, league: list[0].league, rank: list[0].league_rank, points: list[0].points,
    s: stat(list, flag), list,
  }));
  const legendItems = allLeagues.filter((l) => leagues.includes(l)).map((l) => ({ label: l, color: colorOf(l) }));

  return (
    <TooltipLayer>
      <main className="app">
        <header>
          <h1>Football Diversity Dashboard</h1>
          {closed && <span className="warn-badge">Server beendet: Fenster schließen und neu starten</span>}
        </header>
        <div className="controls">
          <label>Saison
            <select value={season} onChange={(e) => setSeason(e.target.value)}>
              {seasons.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
          <MultiSelect label="Liga" options={allLeagues} selected={leagues} onChange={setLeagues}
                       swatch={(l) => <i style={{ background: colorOf(l) }} />} />
          <label>Merkmal
            <select value={flag} onChange={(e) => setFlag(e.target.value as Flag)}>
              {FLAGS.map((f) => <option key={f.key} value={f.key}>{f.label}</option>)}
            </select>
          </label>
          <label className="check"><input type="checkbox" checked={onlyPlayed} onChange={(e) => setOnlyPlayed(e.target.checked)} />nur Spieler mit Ligaeinsatz</label>
        </div>
        <p className="note">{fl.note}</p>
        <nav className="tabs">
          {TABS.map((t) => <button key={t} className={t === tab ? "active" : ""} onClick={() => setTab(t)}>{t}</button>)}
        </nav>

        {tab === "Übersicht" && <Overview rows={rows} flag={flag} colorOf={colorOf} />}

        {tab === "Teams" && (
          <section>
            <h2>Diverseste Teams: {fl.label}</h2>
            <Legend items={legendItems} />
            <BarList
              max={Math.max(0, ...clubs.map((c) => c.s.share ?? 0))}
              format={(v) => pct(v)}
              bars={[...clubs].sort((a, b) => (b.s.share ?? -1) - (a.s.share ?? -1)).map((c) => ({
                key: String(c.club_id), label: c.club, value: c.s.share, color: colorOf(c.league),
                note: `Platz ${c.rank ?? "–"} · Abdeckung ${pct(c.s.coverage)}`,
                tip: <><b>{c.club}</b><div>{c.league}, Platz {c.rank ?? "–"}</div><div>{fl.short}: {c.s.yes} von {fl.basis === "all" ? c.s.n : c.s.known}</div><div>Kader: {c.s.n} · Abdeckung {pct(c.s.coverage)}</div></>,
              }))}
            />
          </section>
        )}

        {tab === "Platzierung" && (
          <Placement facts={facts} seasons={seasons} defaultSeason={season} leagues={leagues} onlyPlayed={onlyPlayed}
                     flag={flag} colorOf={colorOf} legendItems={legendItems} />
        )}

        {tab === "Team-Detail" && (
          <TeamDetail clubs={clubs.map((c) => ({ id: c.club_id, name: c.club, league: c.league, rank: c.rank }))}
                      clubId={clubId} setClubId={setClubId} rows={rows} />
        )}

        {tab === "Pivot" && <Pivot rows={rows} />}

        {tab === "Tabelle" && (
          <section>
            {legendItems.map(({ label }) => (
              <div key={label}>
                <h2>{label} {season}</h2>
                <table className="data">
                  <thead><tr><th className="num">Pl.</th><th>Verein</th><th className="num">Sp.</th><th className="num">S</th><th className="num">U</th><th className="num">N</th><th className="num">Tore</th><th className="num">Diff.</th><th className="num">Pkt.</th><th className="num">{fl.short}</th></tr></thead>
                  <tbody>
                    {table.filter((t) => t.league === label && t.season === season).map((t) => {
                      const c = clubs.find((x) => x.club_id === t.club_id);
                      return (
                        <tr key={t.club_id}>
                          <td className="num">{t.league_rank}</td><td>{t.club}</td><td className="num">{t.played}</td><td className="num">{t.won}</td>
                          <td className="num">{t.drawn}</td><td className="num">{t.lost}</td><td className="num">{t.goals_for}:{t.goals_against}</td>
                          <td className="num">{t.goal_diff}</td><td className="num"><b>{t.points}</b></td><td className="num">{pct(c?.s.share ?? null)}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            ))}
          </section>
        )}
      </main>
    </TooltipLayer>
  );
}

function Overview({ rows, flag, colorOf }: { rows: Fact[]; flag: Flag; colorOf: (l: string) => string }) {
  const byLeague = [...groupBy(rows, (r) => r.league).entries()].sort();
  return (
    <section>
      <div className="tiles">
        {byLeague.map(([league, list]) => (
          <div key={league} className="tile">
            <h3><i style={{ background: colorOf(league) }} />{league}</h3>
            <div className="kpi-row">
              <div><span className="kpi-label">Vereine</span><span className="kpi">{new Set(list.map((r) => r.club_id)).size}</span></div>
              <div><span className="kpi-label">Spieler</span><span className="kpi">{list.length}</span></div>
            </div>
            {FLAGS.map((f) => {
              const s = stat(list, f.key);
              return (
                <div key={f.key} className={`kpi-line ${f.key === flag ? "current" : ""}`}>
                  <span>{f.short}</span>
                  <b>{pct(s.share)}</b>
                  <span className="muted">Abdeckung {pct(s.coverage)}</span>
                </div>
              );
            })}
          </div>
        ))}
      </div>
      <h2>Nach Mannschaftsteil</h2>
      <table className="data">
        <thead>
          <tr><th>Liga</th>{["GK", "DEF", "MID", "ATT"].map((l) => <th key={l} className="num">{LINE_LABEL[l]}</th>)}<th className="num">Gesamt</th></tr>
        </thead>
        <tbody>
          {byLeague.map(([league, list]) => (
            <tr key={league}>
              <td>{league}</td>
              {["GK", "DEF", "MID", "ATT"].map((l) => <td key={l} className="num">{pct(stat(list.filter((r) => r.line === l), flag).share)}</td>)}
              <td className="num"><b>{pct(stat(list, flag).share)}</b></td>
            </tr>
          ))}
        </tbody>
      </table>
      <h2>Häufigste Geburtsländer im Ausland</h2>
      <table className="data">
        <thead><tr><th>Liga</th><th>Top 8 (Spieler)</th></tr></thead>
        <tbody>
          {byLeague.map(([league, list]) => {
            const top = [...groupBy(list.filter((r) => r.foreign_born === 1), (r) => r.birth_country ?? "?").entries()]
              .sort((a, b) => b[1].length - a[1].length).slice(0, 8);
            return <tr key={league}><td>{league}</td><td>{top.map(([c, l]) => `${c} (${l.length})`).join(" · ")}</td></tr>;
          })}
        </tbody>
      </table>
    </section>
  );
}

type SortKey = "player" | "line" | "league_games" | "birth_country" | "sporting_nationality" | "origin_countries";

function TeamDetail({ clubs, clubId, setClubId, rows }: {
  clubs: { id: number; name: string; league: string; rank: number | null }[]; clubId: number | null;
  setClubId: (id: number) => void; rows: Fact[];
}) {
  const [sortKey, setSortKey] = useState<SortKey>("league_games");
  const sorted = [...clubs].sort((a, b) => a.league.localeCompare(b.league) || (a.rank ?? 99) - (b.rank ?? 99));
  const id = clubId ?? sorted[0]?.id;
  const players = rows.filter((r) => r.club_id === id).sort((a, b) => {
    const x = a[sortKey], y = b[sortKey];
    if (typeof x === "number" && typeof y === "number") return y - x;
    return String(x ?? "~").localeCompare(String(y ?? "~"), "de");
  });
  const yn = (v: 0 | 1 | null) => (v === null ? "?" : v ? "ja" : "–");
  const H = ({ k, children }: { k: SortKey; children: string }) => (
    <th className="sortable" onClick={() => setSortKey(k)}>{children}{sortKey === k ? " ▾" : ""}</th>
  );
  return (
    <section>
      <div className="controls">
        <label>Verein
          <select value={id} onChange={(e) => setClubId(Number(e.target.value))}>
            {sorted.map((c) => <option key={c.id} value={c.id}>{c.league} · {c.rank ?? "–"}. {c.name}</option>)}
          </select>
        </label>
        <span className="note">{players.length} Spieler · Spaltenkopf klicken zum Sortieren · „?“ = nicht geprüft</span>
      </div>
      <table className="data">
        <thead>
          <tr>
            <H k="player">Spieler</H><H k="line">Teil</H><H k="league_games">Ligaspiele</H><H k="birth_country">Geburtsland</H>
            <H k="sporting_nationality">Verband</H><H k="origin_countries">Herkunft (Migration)</H>
            {FLAGS.map((f) => <th key={f.key} className="num">{f.short}</th>)}
          </tr>
        </thead>
        <tbody>
          {players.map((p) => (
            <tr key={p.player_id}>
              <td>{p.player}</td><td>{p.line ? LINE_LABEL[p.line] : "–"}</td><td className="num">{p.league_games}</td>
              <td>{p.birth_country ?? "?"}</td><td>{p.sporting_nationality ?? "?"}</td><td>{p.origin_countries ?? ""}</td>
              <td className="num">{yn(p.foreign_born)}</td><td className="num">{yn(p.foreign_national)}</td>
              <td className="num">{yn(p.migration_background)}</td>
              <td className="num">{yn(p.trained_in_country === null ? null : p.trained_in_country ? 0 : 1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

// Diversität gegen Tabellenplatz über mehrere Saisons: ein Punkt je Verein und Saison,
// Auswertung je Liga und über alle gewählten Ligen zusammen.
function Placement({ facts, seasons, defaultSeason, leagues, onlyPlayed, flag, colorOf, legendItems }: {
  facts: Fact[]; seasons: string[]; defaultSeason: string; leagues: string[]; onlyPlayed: boolean; flag: Flag;
  colorOf: (l: string) => string; legendItems: { label: string; color: string }[];
}) {
  const [sel, setSel] = useState<string[]>([defaultSeason]);
  const fl = FLAGS.find((x) => x.key === flag)!;
  const points = useMemo(() => {
    const rows = facts.filter((f) => sel.includes(f.season) && leagues.includes(f.league) && (!onlyPlayed || f.league_games > 0));
    return [...groupBy(rows, (r) => `${r.club_id}|${r.season}`).values()]
      .map((list) => ({ ...list[0], s: stat(list, flag) }))
      .filter((c) => c.league_rank !== null && c.s.share !== null);
  }, [facts, sel, leagues, onlyPlayed, flag]);

  const summary = (label: string, cs: typeof points) => {
    const r = spearman(cs.map((c) => c.league_rank!), cs.map((c) => c.s.share!));
    const mean = (l: typeof points) => (l.length ? l.reduce((a, c) => a + c.s.share!, 0) / l.length : null);
    const top = cs.filter((c) => c.league_rank! <= 4), rest = cs.filter((c) => c.league_rank! > 4);
    return (
      <tr key={label} className={label === "Gesamt" ? "total-row" : ""}>
        <td>{label}</td><td className="num">{cs.length}</td><td className="num">{new Set(cs.map((c) => c.season)).size}</td>
        <td className="num">{pct(mean(cs))}</td><td className="num">{pct(mean(top))}</td><td className="num">{pct(mean(rest))}</td>
        <td className="num">{r === null ? "–" : r.toFixed(2)}</td>
        <td>{r === null ? "zu wenig Daten" : Math.abs(r) < 0.3 ? "kaum Zusammenhang" : r < 0 ? "bessere Plätze diverser" : "schlechtere Plätze diverser"}</td>
      </tr>
    );
  };

  return (
    <section>
      <div className="controls">
        <MultiSelect label="Saisons" options={seasons} selected={sel} onChange={setSel} />
        <button onClick={() => setSel([defaultSeason])}>nur {defaultSeason}</button>
      </div>
      <h2>{fl.label} nach Tabellenplatz · {sel.length} Saison{sel.length === 1 ? "" : "s"} · {points.length} Vereinssaisons</h2>
      <Legend items={legendItems} />
      <Scatter
        yLabel={fl.label}
        xMax={Math.max(2, ...points.map((c) => c.league_rank!))}
        dots={points.map((c) => ({
          key: `${c.club_id}|${c.season}`, x: c.league_rank!, y: c.s.share!, color: colorOf(c.league), label: c.club,
          tip: <><b>{c.club} {c.season}</b><div>{c.league}, Platz {c.league_rank} · {c.points} Pkt.</div><div>{fl.short}: {pct(c.s.share)} ({c.s.yes} Spieler)</div><div>Abdeckung {pct(c.s.coverage)}</div></>,
        }))}
      />
      <table className="data">
        <thead><tr><th>Liga</th><th className="num">Vereinssaisons</th><th className="num">Saisons</th><th className="num">Ø Anteil</th>
          <th className="num">Ø Platz 1–4</th><th className="num">Ø Platz 5+</th><th className="num">Spearman ρ</th><th>Lesart</th></tr></thead>
        <tbody>
          {legendItems.map(({ label }) => summary(label, points.filter((c) => c.league === label)))}
          {legendItems.length > 1 && summary("Gesamt", points)}
        </tbody>
      </table>
      <p className="note">ρ = Rangkorrelation Platz gegen Anteil (negativ: bessere Plätze diverser). Gesamt mischt Ligen mit
        unterschiedlicher Vereinszahl. Korrelation, keine Kausalität; bei geringer Abdeckung nur eingeschränkt aussagekräftig.</p>
    </section>
  );
}
