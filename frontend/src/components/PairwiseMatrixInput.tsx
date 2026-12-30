import React from "react";
import { SAATY_VALUES, formatCrisp, snapToSaaty } from "../lib/saaty";

interface PairwiseMatrixInputProps {
  criteria: string[];
  matrix: number[][];
  // Called with a judgment from Saaty's scale; the caller also sets its reciprocal
  onChange: (i: number, j: number, value: number) => void;
  disabled?: boolean;
}

/** Editable pairwise comparison matrix: every cell is a choice from Saaty's 1-9 scale. */
export const PairwiseMatrixInput: React.FC<PairwiseMatrixInputProps> = ({ criteria, matrix, onChange, disabled }) => (
  <div className="border border-slate-200 rounded-xl overflow-x-auto dark:border-slate-800">
    <table className="w-full text-center border-collapse text-xs">
      <thead>
        <tr className="bg-slate-100/80 border-b border-slate-200 dark:bg-slate-800/60 dark:border-slate-700">
          <th className="p-2.5 text-left font-bold text-slate-700 dark:text-slate-300 min-w-[120px]">Criteria</th>
          {criteria.map((name) => (
            <th key={name} className="p-2 font-semibold text-slate-700 dark:text-slate-300 min-w-[64px]">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
        {criteria.map((row, i) => (
          <tr key={row} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
            <td className="p-2.5 text-left font-semibold text-slate-800 dark:text-slate-200">{row}</td>
            {criteria.map((column, j) => (
              <td key={column} className="p-1.5">
                {i === j ? (
                  <span className="font-mono text-slate-400 font-bold">1</span>
                ) : (
                  <select
                    value={SAATY_VALUES.findIndex((v) => Math.abs(v - snapToSaaty(matrix[i]?.[j] ?? 1)) < 1e-9)}
                    onChange={(e) => onChange(i, j, SAATY_VALUES[Number(e.target.value)])}
                    disabled={disabled}
                    aria-label={`${row} compared with ${column}`}
                    className="w-16 px-1 py-1 text-center font-mono text-xs bg-slate-50 border border-slate-200 rounded focus:ring-1 focus:ring-blue-500 disabled:opacity-60 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
                  >
                    {SAATY_VALUES.map((v, index) => (
                      <option key={index} value={index}>
                        {formatCrisp(v)}
                      </option>
                    ))}
                  </select>
                )}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  </div>
);
