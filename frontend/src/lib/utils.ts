import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(val: number | undefined | null, decimals = 4): string {
  if (val === undefined || val === null || isNaN(val)) return "-";
  return Number(val).toFixed(decimals);
}

// Chart tooltips render HTML, and names can now come from an imported file
export function escapeHtml(text: unknown): string {
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Labels on the card surface. Setting the color and border width stops ECharts drawing its default outline around them
export function chartLabelStyle(theme: "light" | "dark") {
  return { color: theme === "dark" ? "#e2e8f0" : "#1e293b", textBorderWidth: 0 };
}

export function chartAxisColor(theme: "light" | "dark") {
  return theme === "dark" ? "#94a3b8" : "#64748b";
}

export function chartGridColor(theme: "light" | "dark") {
  return theme === "dark" ? "#1e293b" : "#e2e8f0";
}

// Break a long name onto several lines between words, so charts show all of it
export function wrapChartLabel(text: string, maxChars = 22): string {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(" ")) {
    if (line && `${line} ${word}`.length > maxChars) {
      lines.push(line);
      line = word;
    } else {
      line = line ? `${line} ${word}` : word;
    }
  }
  lines.push(line);
  return lines.join("\n");
}
