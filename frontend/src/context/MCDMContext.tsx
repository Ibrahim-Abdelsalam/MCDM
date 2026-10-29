import React, { createContext, useContext, useEffect, useState } from "react";
import { AlternativeDef, CriterionDef } from "../types/api";
import { api } from "../lib/api";

interface MCDMContextType {
  criteria: CriterionDef[];
  setCriteria: React.Dispatch<React.SetStateAction<CriterionDef[]>>;
  addCriterion: (crit: CriterionDef) => void;
  removeCriterion: (name: string) => void;
  updateCriterionType: (name: string, type: "benefit" | "cost") => void;

  alternatives: AlternativeDef[];
  setAlternatives: React.Dispatch<React.SetStateAction<AlternativeDef[]>>;
  addAlternative: (alt: AlternativeDef) => void;
  removeAlternative: (id: string) => void;
  updateScore: (altId: string, critName: string, value: number) => void;

  weights: Record<string, number>;
  setWeights: React.Dispatch<React.SetStateAction<Record<string, number>>>;

  pairwiseMatrix: number[][];
  setPairwiseMatrix: React.Dispatch<React.SetStateAction<number[][]>>;

  fuzzyPairwiseMatrix: number[][][];
  setFuzzyPairwiseMatrix: React.Dispatch<React.SetStateAction<number[][][]>>;

  dematelMatrix: number[][];
  setDematelMatrix: React.Dispatch<React.SetStateAction<number[][]>>;

  loadDemoData: (scenario?: "supplier" | "textbook") => Promise<void>;
  resetAll: () => void;
}

const MCDMContext = createContext<MCDMContextType | undefined>(undefined);

export const MCDMProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [criteria, setCriteria] = useState<CriterionDef[]>([]);
  const [alternatives, setAlternatives] = useState<AlternativeDef[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [pairwiseMatrix, setPairwiseMatrix] = useState<number[][]>([]);
  const [fuzzyPairwiseMatrix, setFuzzyPairwiseMatrix] = useState<number[][][]>([]);
  const [dematelMatrix, setDematelMatrix] = useState<number[][]>([]);

  // Load default demo data on first start
  useEffect(() => {
    loadDemoData("supplier");
  }, []);

  const loadDemoData = async (scenario: "supplier" | "textbook" = "supplier") => {
    try {
      const data = await api.getDemoData();
      if (scenario === "supplier") {
        const sc = data.supplier_scenario;
        setCriteria(sc.criteria);
        setWeights(sc.weights);
        setAlternatives(sc.alternatives);

        const n = sc.criteria.length;
        // Generate identity/neutral matrices
        const pw = Array.from({ length: n }, (_, i) =>
          Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
        );
        setPairwiseMatrix(pw);

        const dm = Array.from({ length: n }, (_, i) =>
          Array.from({ length: n }, (_, j) => (i === j ? 0.0 : Math.round(Math.random() * 3)))
        );
        setDematelMatrix(dm);
      } else {
        const tb = data.textbook_scenario;
        setCriteria(tb.criteria);
        setWeights(tb.weights);
        setAlternatives(tb.alternatives);
        setPairwiseMatrix(tb.pairwise_matrix);
        setFuzzyPairwiseMatrix(tb.fuzzy_pairwise_matrix);
        setDematelMatrix(tb.dematel_direct_matrix);
      }
    } catch (e) {
      console.error("Failed to load demo data", e);
    }
  };

  const addCriterion = (crit: CriterionDef) => {
    if (criteria.some((c) => c.name.toLowerCase() === crit.name.toLowerCase())) return;
    const newCrits = [...criteria, crit];
    setCriteria(newCrits);

    // Expand weights
    const equalW = 1.0 / newCrits.length;
    const newW: Record<string, number> = {};
    newCrits.forEach((c) => (newW[c.name] = equalW));
    setWeights(newW);

    // Update alternatives with default score 0
    setAlternatives((prev) =>
      prev.map((alt) => ({
        ...alt,
        scores: { ...alt.scores, [crit.name]: 0 },
      }))
    );

    // Expand square matrices
    const n = newCrits.length;
    setPairwiseMatrix(
      Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
      )
    );
    setDematelMatrix(
      Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => (i === j ? 0.0 : 1.0))
      )
    );
  };

  const removeCriterion = (name: string) => {
    const newCrits = criteria.filter((c) => c.name !== name);
    setCriteria(newCrits);

    const newW = { ...weights };
    delete newW[name];
    setWeights(newW);

    setAlternatives((prev) =>
      prev.map((alt) => {
        const sc = { ...alt.scores };
        delete sc[name];
        return { ...alt, scores: sc };
      })
    );

    const n = newCrits.length;
    setPairwiseMatrix(
      Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
      )
    );
    setDematelMatrix(
      Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => (i === j ? 0.0 : 1.0))
      )
    );
  };

  const updateCriterionType = (name: string, type: "benefit" | "cost") => {
    setCriteria((prev) =>
      prev.map((c) => (c.name === name ? { ...c, type } : c))
    );
  };

  const addAlternative = (alt: AlternativeDef) => {
    if (alternatives.some((a) => a.id.toLowerCase() === alt.id.toLowerCase())) return;
    setAlternatives((prev) => [...prev, alt]);
  };

  const removeAlternative = (id: string) => {
    setAlternatives((prev) => prev.filter((a) => a.id !== id));
  };

  const updateScore = (altId: string, critName: string, value: number) => {
    setAlternatives((prev) =>
      prev.map((alt) => {
        if (alt.id === altId) {
          return {
            ...alt,
            scores: { ...alt.scores, [critName]: value },
          };
        }
        return alt;
      })
    );
  };

  const resetAll = () => {
    setCriteria([]);
    setAlternatives([]);
    setWeights({});
    setPairwiseMatrix([]);
    setFuzzyPairwiseMatrix([]);
    setDematelMatrix([]);
  };

  return (
    <MCDMContext.Provider
      value={{
        criteria,
        setCriteria,
        addCriterion,
        removeCriterion,
        updateCriterionType,
        alternatives,
        setAlternatives,
        addAlternative,
        removeAlternative,
        updateScore,
        weights,
        setWeights,
        pairwiseMatrix,
        setPairwiseMatrix,
        fuzzyPairwiseMatrix,
        setFuzzyPairwiseMatrix,
        dematelMatrix,
        setDematelMatrix,
        loadDemoData,
        resetAll,
      }}
    >
      {children}
    </MCDMContext.Provider>
  );
};

export const useMCDM = () => {
  const ctx = useContext(MCDMContext);
  if (!ctx) throw new Error("useMCDM must be used within a MCDMProvider");
  return ctx;
};
