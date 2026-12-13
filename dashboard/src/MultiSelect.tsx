// Dropdown mit Mehrfachauswahl: Knopf mit Zusammenfassung, Liste mit Checkboxen, "alle"/"keine".
import { useEffect, useRef, useState, type ReactNode } from "react";

export function MultiSelect({ label, options, selected, onChange, swatch }: {
  label: string; options: string[]; selected: string[]; onChange: (v: string[]) => void;
  swatch?: (o: string) => ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === "Escape" : !ref.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    document.addEventListener("keydown", close);
    return () => { document.removeEventListener("mousedown", close); document.removeEventListener("keydown", close); };
  }, [open]);

  // Reihenfolge der Optionen beibehalten, egal in welcher Reihenfolge angeklickt wurde
  const sel = options.filter((o) => selected.includes(o));
  const summary = sel.length === 0 ? "keine" : sel.length === options.length ? "alle" : sel.length <= 2 ? sel.join(", ") : `${sel.length} von ${options.length}`;
  const toggle = (o: string) => onChange(sel.includes(o) ? sel.filter((x) => x !== o) : options.filter((x) => x === o || sel.includes(x)));

  return (
    <div className="ms" ref={ref}>
      <span className="ms-label">{label}</span>
      <button type="button" className="ms-button" aria-expanded={open} onClick={() => setOpen(!open)}>
        {summary} <span className="ms-caret">▾</span>
      </button>
      {open && (
        <div className="ms-menu" role="listbox" aria-multiselectable>
          <div className="ms-actions">
            <button type="button" onClick={() => onChange(options)}>alle</button>
            <button type="button" onClick={() => onChange([])}>keine</button>
          </div>
          {options.map((o) => (
            <label key={o} className="ms-option">
              <input type="checkbox" checked={sel.includes(o)} onChange={() => toggle(o)} />
              {swatch?.(o)}{o}
            </label>
          ))}
        </div>
      )}
    </div>
  );
}
