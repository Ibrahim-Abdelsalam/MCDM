import React, { useState } from "react";
import { Plus, X } from "lucide-react";
import { NumberField, inputClass, quietButtonClass } from "./shared";

interface CompanyPlacesProps {
  buyers: string[];
  suppliers: string[];
  buyerPlaces: number;
  supplierPlaces: number;
  places: Record<string, number>;
  onChange: (places: Record<string, number>) => void;
}

/** Companies that take another number of partners than the rest of their side. */
export const CompanyPlaces: React.FC<CompanyPlacesProps> = ({ buyers, suppliers, buyerPlaces, supplierPlaces, places, onChange }) => {
  const [choice, setChoice] = useState("");
  const others = [...buyers, ...suppliers].filter((id) => !(id in places));
  const next = others.includes(choice) ? choice : others[0];
  // Companies that are not in this year's market keep their number for the years they are in it
  const shown = Object.keys(places).filter((id) => buyers.includes(id) || suppliers.includes(id));

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
      <span className="font-semibold">Different for one company:</span>
      {shown.map((id) => (
        <span key={id} className="inline-flex items-center gap-1.5 pl-2.5 pr-1 py-1 border border-slate-200 rounded-lg dark:border-slate-700">
          <span className="font-mono font-semibold">{id}</span>
          <NumberField label={`Places of ${id}`} value={places[id]} min={0} max={500} onCommit={(value) => onChange({ ...places, [id]: value })} className="w-14" />
          <button
            type="button"
            aria-label={`Give ${id} the same places as the others again`}
            onClick={() => onChange(Object.fromEntries(Object.entries(places).filter(([key]) => key !== id)))}
            className="p-1 text-slate-400 hover:text-rose-600"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </span>
      ))}
      {next && (
        <>
          <select aria-label="Company to give another number of places" value={next} onChange={(e) => setChoice(e.target.value)} className={inputClass}>
            {others.map((id) => (
              <option key={id}>{id}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={() => onChange({ ...places, [next]: buyers.includes(next) ? buyerPlaces : supplierPlaces })}
            className={quietButtonClass}
          >
            <Plus className="w-3.5 h-3.5" /> Add
          </button>
        </>
      )}
    </div>
  );
};
