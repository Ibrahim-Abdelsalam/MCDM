import React, { createContext, useContext, useEffect, useState } from "react";
import {
  AlternativeDef,
  CompanyRecord,
  CriterionDef,
  EntityRole,
  GeneratedScenario,
  JudgmentEdit,
  LoadIntoPipelineRequest,
  LoadIntoPipelineResponse,
  PanelExpert,
  WorkbookSettings,
} from "../types/api";
import { api } from "../lib/api";
import { MatchingSettings, readMatchingSettings, workbookKey, writeMatchingSettings } from "../lib/matchingSettings";

export type DataSource = "demo" | "generated" | "custom";

// The experts of the scenario loaded from a generated workbook: each keeps their own judgments
export interface ExpertPanel {
  scenarioId: string;
  industry: string;
  year: number;
  // The company all these experts work for; null when they are the experts of every company
  companyId: string | null;
  criteria: string[];
  experts: PanelExpert[];
  // Average of the experts' AHP weights, the AHP_Weights_Avg row of the workbook
  crispAverage: Record<string, number>;
}

// The last generated workbook
export interface GeneratorSizes {
  seed: number;
  tfnDelta: number;
  suppliers: number;
  buyers: number;
  // Industry of every company, or "All industries"
  industry: string;
}

interface MCDMContextType {
  role: EntityRole;
  dataSource: DataSource;
  switchRole: (newRole: EntityRole) => Promise<void>;

  criteria: CriterionDef[];
  setCriteria: React.Dispatch<React.SetStateAction<CriterionDef[]>>;
  addCriterion: (crit: CriterionDef) => void;
  removeCriterion: (name: string) => void;
  updateCriterion: (oldName: string, newName: string, type: "benefit" | "cost") => void;
  updateCriterionType: (name: string, type: "benefit" | "cost") => void;

  alternatives: AlternativeDef[];
  setAlternatives: React.Dispatch<React.SetStateAction<AlternativeDef[]>>;
  addAlternative: (alt: AlternativeDef) => void;
  removeAlternative: (id: string) => void;
  updateScore: (altId: string, critName: string, value: number) => void;
  clearAlternatives: () => void;
  importAlternatives: (rows: AlternativeDef[], mode: "replace" | "append") => void;
  replaceMatrixFromFile: (fileCriteria: CriterionDef[], rows: AlternativeDef[]) => void;

  weights: Record<string, number>;
  setWeights: React.Dispatch<React.SetStateAction<Record<string, number>>>;

  crispWeights: Record<string, number>;
  setCrispWeights: React.Dispatch<React.SetStateAction<Record<string, number>>>;

  fuzzyAhpWeights: Record<string, number>;
  setFuzzyAhpWeights: React.Dispatch<React.SetStateAction<Record<string, number>>>;

  pairwiseMatrix: number[][];
  setPairwiseMatrix: React.Dispatch<React.SetStateAction<number[][]>>;

  tfnDelta: number;
  setTfnDelta: React.Dispatch<React.SetStateAction<number>>;

  // Cleared whenever the pairwise matrix is replaced or edited, since it no longer holds the experts' judgments
  expertPanel: ExpertPanel | null;
  setExpertPanel: React.Dispatch<React.SetStateAction<ExpertPanel | null>>;

  dematelMatrix: number[][];
  setDematelMatrix: React.Dispatch<React.SetStateAction<number[][]>>;

  activeSeed: number | null;
  setActiveSeed: React.Dispatch<React.SetStateAction<number | null>>;
  loadedYear: number | null;
  setLoadedYear: React.Dispatch<React.SetStateAction<number | null>>;
  // The generated scenario the decision matrix was loaded from, while the matrix is unchanged
  scenario: GeneratedScenario | null;
  // The companies whose experts judge the scenario, and the switch to one of them (null: all of them)
  judges: string[];
  selectJudge: (companyId: string | null) => Promise<void>;
  // The last generated workbook, kept so the Data Generation page reopens on the same one. The Matching page uses it too
  generatorSizes: GeneratorSizes;
  setGeneratorSizes: React.Dispatch<React.SetStateAction<GeneratorSizes>>;
  // The user's matching settings and edited judgments, kept in this browser for each workbook
  matchingSettingsOf: (workbook: WorkbookSettings) => MatchingSettings;
  updateMatchingSettings: (workbook: WorkbookSettings, change: Partial<Omit<MatchingSettings, "judgments">>) => void;
  // Edited judgments also reach the loaded scenario, so every page shows the same weights
  saveJudgments: (workbook: WorkbookSettings, judgments: JudgmentEdit[]) => Promise<void>;
  savedCompanies: CompanyRecord[];
  refreshCompanies: (entityRole?: EntityRole) => Promise<void>;
  saveCurrentCompany: (companyName: string, scores: Record<string, number>) => Promise<void>;
  deleteCompanyRecord: (companyName: string) => Promise<void>;
  loadCompaniesIntoMatrix: (companiesToLoad?: CompanyRecord[]) => { loaded: number; skipped: string[] };
  saveAlternativesToRepo: () => Promise<{ saved: number; failed: Array<{ id: string; reason: string }> }>;
  generateSyntheticAndLoad: (count: number, seed?: number, persist?: boolean) => Promise<void>;
  loadGeneratedWorkbookScenario: (params: LoadIntoPipelineRequest) => Promise<LoadIntoPipelineResponse>;

  loadDemoData: (scenario?: "supplier" | "buyer" | "textbook") => Promise<void>;
  resetAll: () => void;
  globalReset: () => Promise<void>;
}

const MCDMContext = createContext<MCDMContextType | undefined>(undefined);

export const MCDMProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [role, setRole] = useState<EntityRole>("supplier");
  const [criteria, setCriteria] = useState<CriterionDef[]>([]);
  const [alternatives, setAlternatives] = useState<AlternativeDef[]>([]);
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [crispWeights, setCrispWeights] = useState<Record<string, number>>({});
  const [fuzzyAhpWeights, setFuzzyAhpWeights] = useState<Record<string, number>>({});
  const [pairwiseMatrix, setPairwiseMatrix] = useState<number[][]>([]);
  const [tfnDelta, setTfnDelta] = useState<number>(1);
  const [expertPanel, setExpertPanel] = useState<ExpertPanel | null>(null);
  const [dematelMatrix, setDematelMatrix] = useState<number[][]>([]);

  const [savedCompanies, setSavedCompanies] = useState<CompanyRecord[]>([]);
  const [activeSeed, setActiveSeed] = useState<number | null>(42);
  const [loadedYear, setLoadedYear] = useState<number | null>(null);
  // Set while the decision matrix is exactly a generated scenario; any change to it clears this
  const [scenario, setScenario] = useState<GeneratedScenario | null>(null);
  const [generatorSizes, setGeneratorSizes] = useState<GeneratorSizes>({ seed: 42, tfnDelta: 1, suppliers: 15, buyers: 5, industry: "Automotive" });
  // How the scenario was loaded, to load it again for another company or with edited judgments
  const [scenarioRequest, setScenarioRequest] = useState<LoadIntoPipelineRequest | null>(null);
  const [judges, setJudges] = useState<string[]>([]);
  const [matchingSettings, setMatchingSettings] = useState<Record<string, MatchingSettings>>({});
  const [dataSource, setDataSource] = useState<DataSource>("demo");

  // Keep Traditional AHP (crispWeights) and Fuzzy AHP (fuzzyAhpWeights) derived from current pairwise matrix
  useEffect(() => {
    if (criteria.length < 2) return;
    const critNames = criteria.map((c) => c.name);
    const validCrisp =
      pairwiseMatrix.length === criteria.length &&
      pairwiseMatrix.every((r) => r.length === criteria.length);
    if (!validCrisp) return;

    // A response for an earlier matrix must not overwrite the weights of the current one
    let cancelled = false;

    // A loaded scenario's matrix is one of its experts': the scenario's weights are the average of
    // every expert's own weights, not the weights of the expert shown
    const panelActive =
      expertPanel !== null &&
      expertPanel.criteria.length === critNames.length &&
      expertPanel.criteria.every((name, i) => name === critNames[i]);
    if (panelActive) {
      setCrispWeights(expertPanel.crispAverage);
      Promise.all(
        expertPanel.experts.map((expert) =>
          api.computeWeights({ method: "FUZZY_AHP", criteria: critNames, matrix: expert.pairwise_matrix, tfn_delta: tfnDelta })
        )
      )
        .then((results) => {
          if (cancelled) return;
          const average: Record<string, number> = {};
          critNames.forEach((name) => {
            average[name] = results.reduce((sum, r) => sum + (r.weights[name] ?? 0), 0) / results.length;
          });
          setFuzzyAhpWeights(average);
        })
        .catch(() => {});
      return () => {
        cancelled = true;
      };
    }

    api
      .computeWeights({
        method: "FUZZY_AHP",
        criteria: critNames,
        matrix: pairwiseMatrix,
        tfn_delta: tfnDelta,
      })
      .then((res) => {
        if (cancelled) return;
        if (res.weights) setFuzzyAhpWeights(res.weights);
        if (res.crisp_weights && Object.keys(res.crisp_weights).length > 0) {
          setCrispWeights(res.crisp_weights);
        } else {
          api
            .computeWeights({
              method: "AHP",
              criteria: critNames,
              matrix: pairwiseMatrix,
            })
            .then((ahpRes) => {
              if (!cancelled && ahpRes.weights) setCrispWeights(ahpRes.weights);
            })
            .catch(() => {});
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [criteria, pairwiseMatrix, tfnDelta, expertPanel]);

  // Any hand-made change means the table is no longer the demo or generated data it started as
  const markCustomMatrix = () => {
    setDataSource("custom");
    setScenario(null);
    setActiveSeed(null);
    setLoadedYear(null);
  };

  // Same ID (ignoring case) replaces the existing row, a new ID is added at the end
  const upsertAlternatives = (rows: AlternativeDef[]) => {
    setAlternatives((prev) => {
      const next = [...prev];
      rows.forEach((row) => {
        const index = next.findIndex((a) => a.id.toLowerCase() === row.id.toLowerCase());
        if (index >= 0) next[index] = row;
        else next.push(row);
      });
      return next;
    });
  };

  // Load default supplier data on first start, from the standard generated market
  useEffect(() => {
    loadGeneratedWorkbookScenario({
      seed: 42,
      tfn_delta: 1,
      entity_type: "supplier",
      year: 2023,
      count: 5,
      qualified_only: true,
      persist_companies: false,
    }).catch((err) => {
      console.warn("Falling back to demo data on start:", err);
      loadDemoData("supplier");
    });
    refreshCompanies();
  }, []);

  const refreshCompanies = async (entityRole: EntityRole = role) => {
    try {
      const res = await api.listCompanies(entityRole);
      setSavedCompanies(res.companies);
    } catch (err) {
      console.warn("Could not load saved companies:", err);
    }
  };

  const switchRole = async (newRole: EntityRole) => {
    setRole(newRole);
    try {
      await loadDemoData(newRole);
      await refreshCompanies(newRole);
    } catch (e) {
      console.error("Failed to switch role data", e);
    }
  };

  const loadDemoData = async (scenario: "supplier" | "buyer" | "textbook" = role) => {
    try {
      const data = await api.getDemoData();
      setExpertPanel(null);
      setLoadedYear(null);
      setScenario(null);
      setDataSource("demo");
      if (scenario === "supplier") {
        setRole("supplier");
        const sc = data.supplier_scenario;
        setCriteria(sc.criteria);
        setWeights(sc.weights);
        setAlternatives(sc.alternatives);

        if (sc.pairwise_matrix) {
          setPairwiseMatrix(sc.pairwise_matrix);
        } else {
          const n = sc.criteria.length;
          setPairwiseMatrix(
            Array.from({ length: n }, (_, i) =>
              Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
            )
          );
        }

        if (sc.dematel_direct_matrix) {
          setDematelMatrix(sc.dematel_direct_matrix);
        } else {
          const n = sc.criteria.length;
          setDematelMatrix(
            Array.from({ length: n }, (_, i) =>
              Array.from({ length: n }, (_, j) => (i === j ? 0.0 : (i + j) % 3))
            )
          );
        }
      } else if (scenario === "buyer") {
        setRole("buyer");
        const bc = data.buyer_scenario;
        setCriteria(bc.criteria);
        setWeights(bc.weights);
        setAlternatives(bc.alternatives);

        if (bc.pairwise_matrix) {
          setPairwiseMatrix(bc.pairwise_matrix);
        } else {
          const n = bc.criteria.length;
          setPairwiseMatrix(
            Array.from({ length: n }, (_, i) =>
              Array.from({ length: n }, (_, j) => (i === j ? 1.0 : 1.0))
            )
          );
        }

        if (bc.dematel_direct_matrix) {
          setDematelMatrix(bc.dematel_direct_matrix);
        } else {
          const n = bc.criteria.length;
          setDematelMatrix(
            Array.from({ length: n }, (_, i) =>
              Array.from({ length: n }, (_, j) => (i === j ? 0.0 : (i * 2 + j) % 4))
            )
          );
        }
      } else {
        const tb = data.textbook_scenario;
        setCriteria(tb.criteria);
        setWeights(tb.weights);
        setAlternatives(tb.alternatives);
        setPairwiseMatrix(tb.pairwise_matrix);
        setDematelMatrix(tb.dematel_direct_matrix);
      }
    } catch (e) {
      console.error("Failed to load demo data", e);
    }
  };

  const saveCurrentCompany = async (companyName: string, scores: Record<string, number>) => {
    await api.saveCompany({
      company_name: companyName,
      entity_type: role,
      scores,
    });
    await refreshCompanies(role);
  };

  const deleteCompanyRecord = async (companyName: string) => {
    await api.deleteCompany(companyName, role);
    await refreshCompanies(role);
  };

  // Adds saved companies to the table. A company without a score for every criterion is skipped, not filled in
  const loadCompaniesIntoMatrix = (companiesToLoad?: CompanyRecord[]) => {
    const target = companiesToLoad ?? savedCompanies;
    const skipped: string[] = [];
    const rows: AlternativeDef[] = [];
    target.forEach((company) => {
      if (criteria.some((c) => typeof company.scores[c.name] !== "number")) {
        skipped.push(company.company_name);
        return;
      }
      const scores: Record<string, number> = {};
      criteria.forEach((c) => (scores[c.name] = company.scores[c.name]));
      rows.push({ id: company.company_name, scores });
    });
    if (rows.length > 0) {
      upsertAlternatives(rows);
      markCustomMatrix();
    }
    return { loaded: rows.length, skipped };
  };

  const saveAlternativesToRepo = async () => {
    const failed: Array<{ id: string; reason: string }> = [];
    let saved = 0;
    for (const alt of alternatives) {
      const scores: Record<string, number> = {};
      criteria.forEach((c) => (scores[c.name] = Number(alt.scores[c.name])));
      try {
        await api.saveCompany({ company_name: alt.id, entity_type: role, scores });
        saved += 1;
      } catch (err: any) {
        failed.push({ id: alt.id, reason: err.message || "Could not be saved." });
      }
    }
    await refreshCompanies(role);
    return { saved, failed };
  };

  const generateSyntheticAndLoad = async (count: number, seed: number = 42, persist: boolean = false) => {
    const res = await api.generateCompanies({
      entity_type: role,
      count,
      seed,
      persist,
    });
    const newAlts: AlternativeDef[] = res.companies.map((c) => ({
      id: c.company_name,
      scores: c.scores,
    }));
    setAlternatives(newAlts);
    setScenario(null);
    setActiveSeed(res.seed_used !== undefined && res.seed_used !== null ? res.seed_used : seed);
    setDataSource("generated");
    if (persist) {
      await refreshCompanies(role);
    }
  };

  const loadGeneratedWorkbookScenario = async (
    params: LoadIntoPipelineRequest
  ): Promise<LoadIntoPipelineResponse> => {
    const workbook: WorkbookSettings = {
      seed: params.seed,
      tfn_delta: params.tfn_delta,
      n_suppliers: params.n_suppliers ?? 15,
      n_buyers: params.n_buyers ?? 5,
      market_industry: params.market_industry ?? "Automotive",
    };
    const judgment_edits = params.judgment_edits ?? matchingSettingsOf(workbook).judgments;
    const res = await api.loadGeneratedIntoPipeline({ ...params, judgment_edits });
    // The edits are read again on every load, so they are not part of the kept request
    setScenarioRequest({ ...params, judgment_edits: undefined });
    setJudges(res.judges);
    setRole(res.entity_type);
    setCriteria(res.criteria);
    setAlternatives(res.alternatives);
    setWeights(res.weights);
    setFuzzyAhpWeights(res.weights);
    if (res.crisp_weights) setCrispWeights(res.crisp_weights);
    setPairwiseMatrix(res.pairwise_matrix);
    setExpertPanel({
      scenarioId: res.scenario_id,
      industry: res.industry,
      year: res.year,
      companyId: res.scenario.judge_company_id,
      criteria: res.criteria.map((c) => c.name),
      experts: res.expert_panel,
      crispAverage: res.crisp_weights,
    });
    setDematelMatrix(res.dematel_direct_matrix);
    setTfnDelta(res.tfn_delta);
    setActiveSeed(res.seed);
    setLoadedYear(res.year);
    setScenario(res.scenario);
    setDataSource("generated");
    if (params.persist_companies) {
      await refreshCompanies(res.entity_type);
    }
    return res;
  };

  const selectJudge = async (companyId: string | null) => {
    if (!scenarioRequest) return;
    await loadGeneratedWorkbookScenario({
      ...scenarioRequest,
      persist_companies: false,
      judge_company_id: companyId ?? undefined,
    });
  };

  const matchingSettingsOf = (workbook: WorkbookSettings): MatchingSettings => {
    const key = workbookKey(workbook);
    return matchingSettings[key] ?? readMatchingSettings(key);
  };

  const storeMatchingSettings = (workbook: WorkbookSettings, change: Partial<MatchingSettings>) => {
    const key = workbookKey(workbook);
    // The stored settings are always the newest, also between two changes in one render
    const next = { ...readMatchingSettings(key), ...change };
    writeMatchingSettings(key, next);
    setMatchingSettings((prev) => ({ ...prev, [key]: next }));
  };

  const updateMatchingSettings = (workbook: WorkbookSettings, change: Partial<Omit<MatchingSettings, "judgments">>) =>
    storeMatchingSettings(workbook, change);

  const saveJudgments = async (workbook: WorkbookSettings, judgments: JudgmentEdit[]) => {
    storeMatchingSettings(workbook, { judgments });
    // Weights the user typed on the Weights page (no expert panel) are left alone
    if (scenario && expertPanel && scenarioRequest && workbookKey(scenario) === workbookKey(workbook)) {
      await loadGeneratedWorkbookScenario({ ...scenarioRequest, persist_companies: false, judgment_edits: judgments });
    }
  };

  const addCriterion = (crit: CriterionDef) => {
    if (criteria.some((c) => c.name.toLowerCase() === crit.name.toLowerCase())) return;
    const newCrits = [...criteria, crit];
    setCriteria(newCrits);
    markCustomMatrix();

    // Persist to backend dynamically
    api.addCriterion(role, crit).catch((err) => console.warn("Failed to persist criterion to backend:", err));

    const equalW = 1.0 / newCrits.length;
    const newW: Record<string, number> = {};
    newCrits.forEach((c) => (newW[c.name] = equalW));
    setWeights(newW);

    setAlternatives((prev) =>
      prev.map((alt) => ({
        ...alt,
        scores: { ...alt.scores, [crit.name]: 5.0 },
      }))
    );

    const n = newCrits.length;
    setExpertPanel(null);
    setPairwiseMatrix((prev) =>
      Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => {
          if (i < prev.length && j < (prev[i]?.length ?? 0)) {
            return prev[i][j];
          }
          return i === j ? 1.0 : 1.0;
        })
      )
    );
    setDematelMatrix((prev) =>
      Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => {
          if (i < prev.length && j < (prev[i]?.length ?? 0)) {
            return prev[i][j];
          }
          return i === j ? 0.0 : 1.0;
        })
      )
    );
  };

  const removeCriterion = (name: string) => {
    const idx = criteria.findIndex((c) => c.name === name);
    const newCrits = criteria.filter((c) => c.name !== name);
    setCriteria(newCrits);
    markCustomMatrix();

    // Delete from backend dynamically
    api.deleteCriterion(role, name).catch((err) => console.warn("Failed to delete criterion from backend:", err));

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

    if (idx !== -1) {
      setExpertPanel(null);
      setPairwiseMatrix((prev) =>
        prev
          .filter((_, r) => r !== idx)
          .map((row) => row.filter((_, c) => c !== idx))
      );
      setDematelMatrix((prev) =>
        prev
          .filter((_, r) => r !== idx)
          .map((row) => row.filter((_, c) => c !== idx))
      );
    }
  };

  const updateCriterion = (oldName: string, newName: string, type: "benefit" | "cost") => {
    const trimmed = newName.trim();
    if (!trimmed) return;

    if (trimmed !== oldName) setScenario(null);
    setCriteria((prev) =>
      prev.map((c) => (c.name === oldName ? { name: trimmed, type } : c))
    );

    // Update in backend dynamically
    api.updateCriterion(role, oldName, { name: trimmed, type }).catch((err) =>
      console.warn("Failed to update criterion in backend:", err)
    );

    setWeights((prev) => {
      const next: Record<string, number> = {};
      Object.entries(prev).forEach(([k, v]) => {
        if (k === oldName) next[trimmed] = v;
        else next[k] = v;
      });
      return next;
    });

    setAlternatives((prev) =>
      prev.map((alt) => {
        const nextScores: Record<string, number | number[] | string> = {};
        Object.entries(alt.scores).forEach(([k, v]) => {
          if (k === oldName) nextScores[trimmed] = v;
          else nextScores[k] = v;
        });
        return { ...alt, scores: nextScores };
      })
    );
  };

  const updateCriterionType = (name: string, type: "benefit" | "cost") => {
    setCriteria((prev) =>
      prev.map((c) => (c.name === name ? { ...c, type } : c))
    );

    // Update in backend dynamically
    api.updateCriterion(role, name, { name, type }).catch((err) =>
      console.warn("Failed to update criterion type in backend:", err)
    );
  };

  const addAlternative = (alt: AlternativeDef) => {
    if (alternatives.some((a) => a.id.toLowerCase() === alt.id.toLowerCase())) return;
    setAlternatives((prev) => [...prev, alt]);
    markCustomMatrix();
  };

  const removeAlternative = (id: string) => {
    setAlternatives((prev) => prev.filter((a) => a.id !== id));
    markCustomMatrix();
  };

  const clearAlternatives = () => {
    setAlternatives([]);
    markCustomMatrix();
  };

  const importAlternatives = (rows: AlternativeDef[], mode: "replace" | "append") => {
    if (mode === "replace") setAlternatives(rows);
    else upsertAlternatives(rows);
    markCustomMatrix();
  };

  // The file brings its own criteria for this session only, so weights and judgments start again from equal
  const replaceMatrixFromFile = (fileCriteria: CriterionDef[], rows: AlternativeDef[]) => {
    const n = fileCriteria.length;
    const equalWeights: Record<string, number> = {};
    fileCriteria.forEach((c) => (equalWeights[c.name] = 1.0 / n));
    setCriteria(fileCriteria);
    setWeights(equalWeights);
    setPairwiseMatrix(Array.from({ length: n }, () => Array.from({ length: n }, () => 1.0)));
    setExpertPanel(null);
    // No influence values are invented for criteria nobody has judged yet
    setDematelMatrix(Array.from({ length: n }, () => Array.from({ length: n }, () => 0.0)));
    setAlternatives(rows);
    markCustomMatrix();
  };

  const updateScore = (altId: string, critName: string, value: number) => {
    markCustomMatrix();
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
    setScenario(null);
    setCriteria([]);
    setAlternatives([]);
    setWeights({});
    setCrispWeights({});
    setFuzzyAhpWeights({});
    setPairwiseMatrix([]);
    setTfnDelta(1);
    setExpertPanel(null);
    setDematelMatrix([]);
  };

  const globalReset = async () => {
    try {
      await loadDemoData(role);
      await refreshCompanies(role);
    } catch (err) {
      console.error("Global reset failed:", err);
    }
  };

  return (
    <MCDMContext.Provider
      value={{
        role,
        dataSource,
        switchRole,
        criteria,
        setCriteria,
        addCriterion,
        removeCriterion,
        updateCriterion,
        updateCriterionType,
        alternatives,
        setAlternatives,
        addAlternative,
        removeAlternative,
        updateScore,
        clearAlternatives,
        importAlternatives,
        replaceMatrixFromFile,
        weights,
        setWeights,
        crispWeights,
        setCrispWeights,
        fuzzyAhpWeights,
        setFuzzyAhpWeights,
        pairwiseMatrix,
        setPairwiseMatrix,
        tfnDelta,
        setTfnDelta,
        expertPanel,
        setExpertPanel,
        dematelMatrix,
        setDematelMatrix,
        activeSeed,
        setActiveSeed,
        loadedYear,
        setLoadedYear,
        scenario,
        judges,
        selectJudge,
        matchingSettingsOf,
        updateMatchingSettings,
        saveJudgments,
        generatorSizes,
        setGeneratorSizes,
        savedCompanies,
        refreshCompanies,
        saveCurrentCompany,
        deleteCompanyRecord,
        loadCompaniesIntoMatrix,
        saveAlternativesToRepo,
        generateSyntheticAndLoad,
        loadGeneratedWorkbookScenario,
        loadDemoData,
        resetAll,
        globalReset,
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
