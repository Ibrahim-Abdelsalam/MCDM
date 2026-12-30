import React, { useState } from "react";
import { Plus, RotateCcw, Trash2 } from "lucide-react";
import { TerminatedPair } from "../../types/api";
import { inputClass, pairKey, quietButtonClass, tableHeadClass } from "./shared";

const YEARS = [2018, 2019, 2020, 2021, 2022, 2023];

interface TerminatedPairsEditorProps {
  // Pairs of every industry in the workbook; only those of this market are shown
  pairs: TerminatedPair[];
  buyers: string[];
  suppliers: string[];
  year: number;
  isEdited: boolean;
  onChange: (pairs: TerminatedPair[] | null) => void;
}

export const TerminatedPairsEditor: React.FC<TerminatedPairsEditorProps> = ({ pairs, buyers, suppliers, year, isEdited, onChange }) => {
  const [buyer, setBuyer] = useState("");
  const [supplier, setSupplier] = useState("");
  const [endYear, setEndYear] = useState(year);

  const newBuyer = buyers.includes(buyer) ? buyer : buyers[0];
  const newSupplier = suppliers.includes(supplier) ? supplier : suppliers[0];
  const exists = pairs.some((p) => p.buyer_id === newBuyer && p.supplier_id === newSupplier);
  const inMarket = pairs.filter((p) => buyers.includes(p.buyer_id));

  return (
    <>
      <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
        <table className="w-full text-xs">
          <thead className={tableHeadClass}>
            <tr>
              <th className="p-2 text-left font-bold">Buyer</th>
              <th className="p-2 text-left font-bold">Supplier</th>
              <th className="p-2 text-left font-bold">Year it ended</th>
              <th className="p-2 text-left font-bold">Matching {year}</th>
              <th className="p-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-slate-700 dark:text-slate-200">
            {inMarket.map((pair) => {
              const same = (p: TerminatedPair) => p.buyer_id === pair.buyer_id && p.supplier_id === pair.supplier_id;
              return (
                <tr key={pairKey(pair.buyer_id, pair.supplier_id)}>
                  <td className="p-2 font-mono">{pair.buyer_id}</td>
                  <td className="p-2 font-mono">{pair.supplier_id}</td>
                  <td className="p-2">
                    <select
                      aria-label={`Year ${pair.buyer_id} and ${pair.supplier_id} ended`}
                      value={pair.end_year}
                      onChange={(e) => onChange(pairs.map((p) => (same(p) ? { ...p, end_year: Number(e.target.value) } : p)))}
                      className={inputClass}
                    >
                      {YEARS.map((y) => (
                        <option key={y}>{y}</option>
                      ))}
                    </select>
                  </td>
                  <td className="p-2">{pair.end_year <= year ? "Refused" : "Still possible (ended later)"}</td>
                  <td className="p-2 text-right">
                    <button
                      type="button"
                      onClick={() => onChange(pairs.filter((p) => !same(p)))}
                      aria-label={`Remove ${pair.buyer_id} and ${pair.supplier_id}`}
                      className="p-1.5 text-slate-400 rounded-lg hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              );
            })}
            {inMarket.length === 0 && (
              <tr>
                <td colSpan={5} className="p-3 text-slate-500">
                  No Terminated pairs: every buyer and supplier can be matched.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <select aria-label="Buyer of the new pair" value={newBuyer} onChange={(e) => setBuyer(e.target.value)} className={inputClass}>
          {buyers.map((id) => (
            <option key={id}>{id}</option>
          ))}
        </select>
        <select aria-label="Supplier of the new pair" value={newSupplier} onChange={(e) => setSupplier(e.target.value)} className={inputClass}>
          {suppliers.map((id) => (
            <option key={id}>{id}</option>
          ))}
        </select>
        <select aria-label="Year the new pair ended" value={endYear} onChange={(e) => setEndYear(Number(e.target.value))} className={inputClass}>
          {YEARS.map((y) => (
            <option key={y}>{y}</option>
          ))}
        </select>
        <button
          type="button"
          disabled={exists}
          onClick={() => onChange([...pairs, { buyer_id: newBuyer, supplier_id: newSupplier, end_year: endYear }])}
          className={quietButtonClass}
        >
          <Plus className="w-3.5 h-3.5" /> Add pair
        </button>
        {exists && <span className="text-slate-500 dark:text-slate-400">This pair is already in the list.</span>}
        {isEdited && (
          <button type="button" onClick={() => onChange(null)} className={`${quietButtonClass} ml-auto`}>
            <RotateCcw className="w-3.5 h-3.5" /> Back to the generated pairs
          </button>
        )}
      </div>
    </>
  );
};
