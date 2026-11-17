import React, { useState } from "react";
import { Plus, Trash2, Check, Edit2, X } from "lucide-react";
import { useMCDM } from "../context/MCDMContext";
import { PageHeader } from "../components/PageHeader";
import { DataSourceBadge } from "../components/DataSourceBadge";
import { MatrixManagerButton } from "../components/MatrixManager";

export const CriteriaPage: React.FC = () => {
  const { role, criteria, addCriterion, removeCriterion, updateCriterion, updateCriterionType } = useMCDM();

  const [newCritName, setNewCritName] = useState("");
  const [newCritType, setNewCritType] = useState<"benefit" | "cost">("benefit");
  const [editingCrit, setEditingCrit] = useState<string | null>(null);
  const [editCritName, setEditCritName] = useState("");

  const isSupplier = role === "supplier";

  const handleAddCriterion = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCritName.trim()) return;
    addCriterion({ name: newCritName.trim(), type: newCritType });
    setNewCritName("");
  };

  return (
    <div className="space-y-8 max-w-7xl mx-auto">
      <PageHeader
        title={`Criteria Definitions (${isSupplier ? "Suppliers Evaluation" : "Buyers Evaluation"})`}
        description={
          isSupplier
            ? "The criteria suppliers are evaluated on, such as Quality, Cost, Delivery and Technical Capability. Mark each as benefit (higher is better) or cost (lower is better)."
            : "The criteria buyers are evaluated on, such as Demand Stability, Creditworthiness and Payment Behavior. Mark each as benefit (higher is better) or cost (lower is better)."
        }
        actions={
          <div className="flex flex-col items-end gap-2">
            <MatrixManagerButton variant="header" />
            <DataSourceBadge />
          </div>
        }
      />

      <div className="p-5 bg-white border border-slate-200 rounded-2xl shadow-sm dark:bg-slate-900 dark:border-slate-800 space-y-5">
        <div className="flex items-center justify-between border-b border-slate-100 dark:border-slate-800 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Criteria Definitions</h3>
            <p className="text-xs text-slate-500">{criteria.length} criteria defined</p>
          </div>
        </div>

        {/* Add criterion form */}
        <form onSubmit={handleAddCriterion} className="flex flex-col md:flex-row md:items-end gap-3">
          <div className="flex-1">
            <label className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
              Criterion Name
            </label>
            <input
              type="text"
              placeholder="e.g. Delivery Reliability"
              value={newCritName}
              onChange={(e) => setNewCritName(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white"
            />
          </div>
          <div className="flex items-center gap-2">
            <select
              value={newCritType}
              onChange={(e) => setNewCritType(e.target.value as "benefit" | "cost")}
              className="w-full md:w-auto px-3 py-2 text-sm bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-500 dark:bg-slate-800 dark:border-slate-700 dark:text-white font-medium"
            >
              <option value="benefit">Benefit (Higher is better)</option>
              <option value="cost">Cost (Lower is better)</option>
            </select>
            <button
              type="submit"
              aria-label="Add criterion"
              className="flex items-center justify-center p-2 rounded-lg bg-brand-600 text-white hover:bg-brand-700 transition-colors shadow-sm"
            >
              <Plus className="w-5 h-5" />
            </button>
          </div>
        </form>

        {/* Criteria list */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {criteria.map((c) => {
            const isEditing = editingCrit === c.name;
            return (
              <div
                key={c.name}
                className="flex items-center justify-between p-2.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-slate-100/70 transition-all dark:bg-slate-800/40 dark:border-slate-800"
              >
                <div className="flex-1 min-w-0 pr-2">
                  {isEditing ? (
                    <div className="flex items-center gap-1.5">
                      <input
                        type="text"
                        value={editCritName}
                        onChange={(e) => setEditCritName(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") {
                            e.preventDefault();
                            if (editCritName.trim() && editCritName.trim() !== c.name) {
                              updateCriterion(c.name, editCritName.trim(), c.type);
                            }
                            setEditingCrit(null);
                          } else if (e.key === "Escape") {
                            setEditingCrit(null);
                          }
                        }}
                        className="w-full px-2 py-1 text-xs font-medium bg-white border border-brand-500 rounded focus:outline-none dark:bg-slate-800 dark:border-brand-400 dark:text-white"
                        autoFocus
                      />
                      <button
                        type="button"
                        onClick={() => {
                          if (editCritName.trim() && editCritName.trim() !== c.name) {
                            updateCriterion(c.name, editCritName.trim(), c.type);
                          }
                          setEditingCrit(null);
                        }}
                        className="p-1 text-emerald-600 hover:bg-emerald-50 rounded dark:hover:bg-emerald-950/40"
                        title="Save change"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingCrit(null)}
                        className="p-1 text-slate-400 hover:bg-slate-100 rounded dark:hover:bg-slate-700"
                        title="Cancel"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <div className="flex items-center gap-1.5 group">
                        <p className="text-sm font-semibold text-slate-800 dark:text-slate-200">{c.name}</p>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingCrit(c.name);
                            setEditCritName(c.name);
                          }}
                          className="p-1 text-slate-400 hover:text-brand-600 opacity-60 hover:opacity-100 transition-opacity"
                          title="Edit criterion name"
                        >
                          <Edit2 className="w-3 h-3" />
                        </button>
                      </div>
                      <div className="flex items-center gap-1.5 mt-1">
                        <button
                          type="button"
                          onClick={() => updateCriterionType(c.name, c.type === "benefit" ? "cost" : "benefit")}
                          className={`text-[10px] font-bold px-2 py-0.5 rounded uppercase tracking-wider transition-colors ${
                            c.type === "benefit"
                              ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                              : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
                          }`}
                        >
                          {c.type}
                        </button>
                      </div>
                    </>
                  )}
                </div>
                <button
                  onClick={() => removeCriterion(c.name)}
                  className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors dark:hover:bg-rose-950/40"
                  aria-label="Remove criterion"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
