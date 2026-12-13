# `dashboard/` – Lokales Auswertungs-Dashboard

Zurück zur [Übersicht](README.md)

## Start
- macOS: Doppelklick auf `dashboard/Dashboard.command` (ruft `start.sh` auf). Beim ersten Mal wird `npm install` ausgeführt.
- Terminal: `./dashboard/start.sh` (aus jedem Verzeichnis; Optionen `--no-open`, `--port N`)

`npm start` baut die App, wenn `dist/` fehlt oder älter als die Quellen ist, startet einen Server auf
`127.0.0.1` mit freiem Port und öffnet den Browser. Die App läuft offline.

**Ende:** Jeder offene Tab hält eine Verbindung zum Server (`/api/alive`, Server-Sent Events). Ob jemand
klickt oder der Tab im Hintergrund liegt, spielt keine Rolle. Wenn die letzte Verbindung 10 s weg ist (Tab
oder Browser geschlossen), beendet sich der Server; beim Neuladen der Seite also nicht. Wird binnen 2 min nach
dem Start kein Tab geöffnet, endet er ebenfalls. Strg+C geht jederzeit.

Entwicklung: `node server.mjs --no-open --port 5174` und parallel `npm run dev` (Vite mit Hot Reload,
`/api` wird weitergeleitet). Typprüfung: `npm run typecheck`.

## Inhalt
| Datei | Inhalt |
|---|---|
| `server.mjs` | Node-Server: liefert `dist/` und die Views als JSON (`/api/facts`, `/api/table`) |
| `start.sh` | Startskript fürs Terminal: installiert, baut bei Bedarf, startet |
| `Dashboard.command` | Doppelklick unter macOS, ruft `start.sh` |
| `src/data.ts` | Typen, Diversitätsmerkmale, Zählung, Pivot-Dimensionen |
| `src/App.tsx` | Filter und Reiter: Übersicht, Teams, Platzierung (mehrere Saisons, Auswertung je Liga und gesamt), Team-Detail, Pivot, Tabelle |
| `src/Pivot.tsx` | Freie Pivot-Tabelle mit Heatmap und CSV-Export |
| `src/charts.tsx` | SVG-Diagramme und Tooltip |
| `src/MultiSelect.tsx` | Dropdown mit Mehrfachauswahl (Ligen, Saisons) |

## Contracts
- **Nur lesen.** Der Server öffnet `data/football.db` read-only (`node:sqlite`) und liest ausschließlich
  Views. `FDM_DB` setzt wie bei der ETL einen anderen Pfad.
- **Logik im Schema, nicht im Dashboard.** Was ein Merkmal bedeutet (z.B. „im Ausland geboren“), steht in
  `v_squad_diversity` in `db/schema.sql`. Das Dashboard zählt nur. Neue Merkmale zuerst in der View ergänzen
  (mit Migration), dann in `FLAGS` in `src/data.ts`.
- **Unbekannt ist nicht „nein“.** `NULL` in der View heißt „nicht geprüft“. Jede Kennzahl zeigt ihre Abdeckung.
  Beim Migrationshintergrund sind fast nur positive Fälle geprüft. Er wird deshalb als nachgewiesener
  Mindestanteil am ganzen Kader angegeben, nicht als Anteil unter den Geprüften.
- **Farben** nach der dataviz-Referenzpalette: Eine Liga behält ihre Farbe unabhängig vom Filter;
  Heatmaps verwenden einen einzigen Farbton.
- **Keine Daten im Repo:** `node_modules/` und `dist/` sind nicht versioniert.
