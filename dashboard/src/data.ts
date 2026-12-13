// Datentypen, Diversitätsmerkmale und Aggregation. Die Logik der Merkmale steht in der View
// v_squad_diversity (db/schema.sql); hier wird nur gezählt.

export type Fact = {
  player_id: number; player: string; club_id: number; club: string; season: string; league: string;
  club_country: string | null; league_rank: number | null; points: number | null; line: string | null;
  league_games: number; birth_country: string | null; sporting_nationality: string | null;
  origin_countries: string | null; migration_basis: string | null;
  foreign_born: 0 | 1 | null; foreign_national: 0 | 1 | null;
  migration_background: 0 | 1 | null; trained_in_country: 0 | 1 | null;
};

export type TableRow = {
  season: string; league: string; club_id: number; club: string; played: number; won: number;
  drawn: number; lost: number; goals_for: number; goals_against: number; goal_diff: number;
  points: number; league_rank: number;
};

export type Flag = "foreign_born" | "foreign_national" | "migration_background" | "trained_abroad";

// basis "known": Anteil unter Spielern mit bekannter Angabe. basis "all": Mindestwert über den ganzen
// Kader, weil fast nur positive Fälle geprüft sind (fehlend heißt "nicht geprüft", nicht "nein").
export const FLAGS: { key: Flag; label: string; short: string; basis: "known" | "all"; note: string }[] = [
  { key: "foreign_born", label: "Im Ausland geboren", short: "Ausland geboren", basis: "known",
    note: "Heutiges Geburtsland ≠ Land des Vereins; Anteil unter Spielern mit bekanntem Geburtsland." },
  { key: "foreign_national", label: "Ausländische Verbandsnationalität", short: "Ausl. Nationalität", basis: "known",
    note: "Verbandsnationalität ≠ Land des Vereins." },
  { key: "migration_background", label: "Migrationshintergrund (nachgewiesen)", short: "Migrationshintergr.", basis: "all",
    note: "Destatis, relativ zum Land des Vereins, nur geprüfte Einträge. Mindestwert: ungeprüfte Spieler zählen als nicht nachgewiesen." },
  { key: "trained_abroad", label: "Ausbildung nur im Ausland", short: "Ausbildung Ausland", basis: "known",
    note: "Kein Jugendverein im Land des Vereins; nur Spieler mit bekannten Jugendvereinen (geringe Abdeckung)." },
];

export function flagValue(f: Fact, k: Flag): 0 | 1 | null {
  if (k === "trained_abroad") return f.trained_in_country === null ? null : f.trained_in_country === 1 ? 0 : 1;
  return f[k];
}

export type Stat = { n: number; yes: number; known: number; share: number | null; coverage: number };

export function stat(rows: Fact[], k: Flag): Stat {
  const basis = FLAGS.find((x) => x.key === k)!.basis;
  let yes = 0, known = 0;
  for (const r of rows) {
    const v = flagValue(r, k);
    if (v !== null) known++;
    if (v === 1) yes++;
  }
  const denom = basis === "all" ? rows.length : known;
  return { n: rows.length, yes, known, share: denom ? yes / denom : null, coverage: rows.length ? known / rows.length : 0 };
}

export function groupBy<T>(rows: T[], key: (r: T) => string): Map<string, T[]> {
  const m = new Map<string, T[]>();
  for (const r of rows) {
    const k = key(r);
    const list = m.get(k);
    if (list) list.push(r); else m.set(k, [r]);
  }
  return m;
}

export const pct = (v: number | null, digits = 0) => (v === null ? "–" : `${(v * 100).toFixed(digits)} %`);

// Rangkorrelation nach Spearman (Platz gegen Anteil); negativ = bessere Plätze sind diverser
export function spearman(xs: number[], ys: number[]): number | null {
  if (xs.length < 3) return null;
  const rank = (v: number[]) => {
    const idx = v.map((x, i) => [x, i] as const).sort((a, b) => a[0] - b[0]);
    const r = new Array<number>(v.length);
    for (let i = 0; i < idx.length; ) {
      let j = i;
      while (j + 1 < idx.length && idx[j + 1][0] === idx[i][0]) j++;
      for (let k = i; k <= j; k++) r[idx[k][1]] = (i + j) / 2 + 1;
      i = j + 1;
    }
    return r;
  };
  const a = rank(xs), b = rank(ys);
  const mean = (v: number[]) => v.reduce((s, x) => s + x, 0) / v.length;
  const ma = mean(a), mb = mean(b);
  let num = 0, da = 0, db = 0;
  for (let i = 0; i < a.length; i++) {
    num += (a[i] - ma) * (b[i] - mb); da += (a[i] - ma) ** 2; db += (b[i] - mb) ** 2;
  }
  return da && db ? num / Math.sqrt(da * db) : null;
}

export const LINE_LABEL: Record<string, string> = { GK: "Tor", DEF: "Abwehr", MID: "Mittelfeld", ATT: "Angriff" };

export function rankBucket(rank: number | null): string {
  if (rank === null) return "–";
  if (rank <= 4) return "Platz 1–4";
  if (rank <= 8) return "Platz 5–8";
  if (rank <= 12) return "Platz 9–12";
  if (rank <= 16) return "Platz 13–16";
  return "Platz 17+";
}

// Pivot-Dimensionen: Anzeigename und Wert je Zeile
export const DIMENSIONS: { key: string; label: string; get: (f: Fact) => string }[] = [
  { key: "season", label: "Saison", get: (f) => f.season },
  { key: "league", label: "Liga", get: (f) => f.league ?? "–" },
  { key: "club", label: "Verein", get: (f) => f.club },
  { key: "rank", label: "Platz", get: (f) => (f.league_rank === null ? "–" : String(f.league_rank).padStart(2, "0")) },
  { key: "rank_bucket", label: "Tabellenbereich", get: (f) => rankBucket(f.league_rank) },
  { key: "line", label: "Mannschaftsteil", get: (f) => (f.line ? LINE_LABEL[f.line] ?? f.line : "ohne Einsatz") },
  { key: "plays", label: "Ligaeinsätze", get: (f) => (f.league_games === 0 ? "0" : f.league_games < 10 ? "1–9" : f.league_games < 20 ? "10–19" : "20+") },
  { key: "birth_country", label: "Geburtsland", get: (f) => f.birth_country ?? "unbekannt" },
  { key: "sporting_nationality", label: "Verbandsnationalität", get: (f) => f.sporting_nationality ?? "unbekannt" },
  { key: "origin", label: "Herkunft (Migration)", get: (f) => f.origin_countries ?? (f.migration_background === 0 ? "keine" : "nicht geprüft") },
  { key: "migration_basis", label: "Art Migrationshintergrund", get: (f) => ({ self: "selbst zugewandert", parent: "über Eltern", none: "keiner" } as Record<string, string>)[f.migration_basis ?? ""] ?? "nicht geprüft" },
  ...FLAGS.map((fl) => ({ key: fl.key, label: fl.short, get: (f: Fact) => { const v = flagValue(f, fl.key); return v === null ? "unbekannt" : v ? "ja" : "nein"; } })),
];
