import { AlternativeDef, CriterionDef } from "../types/api";

const NUMBER_PATTERN = /^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/;
const DIRECTION_SUFFIX = /\s*\((benefit|cost)\)\s*$/i;

export const SCORE_SCALE_MIN = 1;
export const SCORE_SCALE_MAX = 10;

// A finite number, or null. Stricter than parseFloat, which would read "12abc" as 12
export function parseScore(text: string): number | null {
  const trimmed = text.trim();
  if (!NUMBER_PATTERN.test(trimmed)) return null;
  const value = Number(trimmed);
  return Number.isFinite(value) ? value : null;
}

function splitCsv(text: string): string[][] {
  const clean = text.replace(/^﻿/, "");
  const firstLine = clean.split(/\r?\n/, 1)[0] ?? "";
  const delimiter = firstLine.includes(",") ? "," : firstLine.includes(";") ? ";" : firstLine.includes("\t") ? "\t" : ",";

  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let inQuotes = false;
  for (let i = 0; i < clean.length; i++) {
    const ch = clean[i];
    if (inQuotes) {
      if (ch === '"' && clean[i + 1] === '"') {
        field += '"';
        i++;
      } else if (ch === '"') {
        inQuotes = false;
      } else {
        field += ch;
      }
    } else if (ch === '"' && field === "") {
      inQuotes = true;
    } else if (ch === delimiter) {
      row.push(field);
      field = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && clean[i + 1] === "\n") i++;
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
    } else {
      field += ch;
    }
  }
  row.push(field);
  rows.push(row);
  return rows.filter((r) => r.some((cell) => cell.trim() !== ""));
}

export interface MatrixCsvResult {
  error: string | null;
  // Columns of the file with their stated direction (benefit unless the header says cost)
  fileCriteria: CriterionDef[];
  // Rows keyed by the file's own column names, ready for replaceMatrixFromFile
  fileRows: AlternativeDef[];
  // The same rows keyed by the current criteria, when every current criterion is in the file
  matchedRows: AlternativeDef[];
  missingCriteria: string[];
  extraColumns: string[];
  directionConflicts: string[];
  skippedRows: Array<{ line: number; reason: string }>;
}

export function parseMatrixCsv(text: string, currentCriteria: CriterionDef[]): MatrixCsvResult {
  const result: MatrixCsvResult = {
    error: null,
    fileCriteria: [],
    fileRows: [],
    matchedRows: [],
    missingCriteria: [],
    extraColumns: [],
    directionConflicts: [],
    skippedRows: [],
  };

  const table = splitCsv(text);
  if (table.length < 2) {
    result.error = "The file needs a header row and at least one data row.";
    return result;
  }
  const header = table[0].map((cell) => cell.trim());
  if (header.length < 2 || header.slice(1).some((cell) => cell === "")) {
    result.error = "The header must be an ID column followed by named criterion columns.";
    return result;
  }

  result.fileCriteria = header.slice(1).map((cell) => ({
    name: cell.replace(DIRECTION_SUFFIX, "").trim(),
    type: /\(cost\)\s*$/i.test(cell) ? "cost" : "benefit",
  }));
  const fileNames = result.fileCriteria.map((c) => c.name.toLowerCase());
  const repeated = fileNames.find((name, i) => fileNames.indexOf(name) !== i);
  if (repeated) {
    result.error = `The column "${repeated}" appears more than once.`;
    return result;
  }

  const currentByName = new Map(currentCriteria.map((c) => [c.name.toLowerCase(), c]));
  result.missingCriteria = currentCriteria.filter((c) => !fileNames.includes(c.name.toLowerCase())).map((c) => c.name);
  result.extraColumns = result.fileCriteria.filter((c) => !currentByName.has(c.name.toLowerCase())).map((c) => c.name);
  result.directionConflicts = result.fileCriteria
    .filter((c, i) => {
      const current = currentByName.get(fileNames[i]);
      return current && DIRECTION_SUFFIX.test(header[i + 1]) && current.type !== c.type;
    })
    .map((c) => c.name);

  const seenIds = new Set<string>();
  table.slice(1).forEach((cells, index) => {
    const line = index + 2;
    const id = (cells[0] ?? "").trim();
    if (!id) {
      result.skippedRows.push({ line, reason: "no ID" });
      return;
    }
    if (seenIds.has(id.toLowerCase())) {
      result.skippedRows.push({ line, reason: `duplicate ID "${id}"` });
      return;
    }
    if (cells.length !== header.length) {
      result.skippedRows.push({ line, reason: `${cells.length} columns instead of ${header.length}` });
      return;
    }
    const scores: Record<string, number> = {};
    for (let i = 0; i < result.fileCriteria.length; i++) {
      const value = parseScore(cells[i + 1]);
      if (value === null) {
        result.skippedRows.push({ line, reason: `"${cells[i + 1].trim()}" under ${result.fileCriteria[i].name} is not a number` });
        return;
      }
      scores[result.fileCriteria[i].name] = value;
    }
    seenIds.add(id.toLowerCase());
    result.fileRows.push({ id, scores });
  });

  if (result.fileRows.length === 0) {
    result.error = "The file has no usable rows, so nothing was imported.";
    return result;
  }

  if (result.missingCriteria.length === 0) {
    result.matchedRows = result.fileRows.map((row) => {
      const scores: Record<string, number> = {};
      result.fileCriteria.forEach((c) => {
        const current = currentByName.get(c.name.toLowerCase());
        if (current) scores[current.name] = row.scores[c.name] as number;
      });
      return { id: row.id, scores };
    });
  }
  return result;
}

function csvField(value: string): string {
  return /[",\r\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;
}

export function buildMatrixCsv(criteria: CriterionDef[], alternatives: AlternativeDef[]): string {
  const header = ["Alternative_ID", ...criteria.map((c) => `${c.name} (${c.type})`)];
  const rows = alternatives.map((alt) => [alt.id, ...criteria.map((c) => String(alt.scores[c.name] ?? ""))]);
  return [header, ...rows].map((row) => row.map(csvField).join(",")).join("\r\n") + "\r\n";
}
