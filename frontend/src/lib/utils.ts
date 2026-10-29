import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(val: number | undefined | null, decimals = 4): string {
  if (val === undefined || val === null || isNaN(val)) return "-";
  return Number(val).toFixed(decimals);
}
