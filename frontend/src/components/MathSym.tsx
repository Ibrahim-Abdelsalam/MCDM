import React from "react";

interface MathSymProps {
  children: React.ReactNode;
  className?: string;
}

/**
 * Renders mathematical variables and expressions in serif italic notation
 * with clean typography, eliminating raw dollar sign syntax ($Z$).
 */
export const MathSym: React.FC<MathSymProps> = ({ children, className = "" }) => {
  return (
    <span
      className={`font-serif italic font-semibold tracking-wide text-brand-900 dark:text-brand-100 ${className}`}
      style={{ fontFamily: "'Times New Roman', Cambria, 'TeX Gyre Termes', serif" }}
    >
      {children}
    </span>
  );
};

export default MathSym;
