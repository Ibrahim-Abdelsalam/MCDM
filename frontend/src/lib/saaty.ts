// Saaty's 1-9 scale: the judgments a pairwise cell can hold, from 1/9 up to 9
export const SAATY_VALUES: number[] = [
  ...[9, 8, 7, 6, 5, 4, 3, 2].map((k) => 1 / k),
  1, 2, 3, 4, 5, 6, 7, 8, 9,
];

// Nearest crisp judgment: a whole number 1-9, or 1/k below 1 (rounding 1/value, so a value and its
// reciprocal always round to each other's reciprocal). Halves round up.
export const snapToSaaty = (value: number): number => {
  if (!Number.isFinite(value) || value <= 0) return 1;
  const k = Math.min(9, Math.max(1, Math.floor(Math.max(value, 1 / value) + 0.5)));
  return value >= 1 ? k : 1 / k;
};

// A number as a crisp whole number or fraction, e.g. 0.3333 -> "1/3", 2.5 -> "5/2", 4 -> "4".
// Values with no small fraction (an average, say) keep two decimals.
export const formatCrisp = (value: number): string => {
  if (!Number.isFinite(value)) return "-";
  for (let denominator = 1; denominator <= 20; denominator += 1) {
    const numerator = Math.round(value * denominator);
    if (numerator > 0 && Math.abs(value - numerator / denominator) < 1e-3 * Math.max(1, value)) {
      return denominator === 1 ? String(numerator) : `${numerator}/${denominator}`;
    }
  }
  return value.toFixed(2);
};
