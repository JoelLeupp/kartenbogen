/** Length conversions. All lengths inside the app are millimetres. */

export const MM_PER_INCH = 25.4;
export const PT_PER_INCH = 72;

export const mmToPx = (mm: number, dpi: number) => (mm / MM_PER_INCH) * dpi;
export const mmToPt = (mm: number) => (mm / MM_PER_INCH) * PT_PER_INCH;

/** Read a length in cm, with comma or point, and return millimetres. */
export function parseCm(text: string): number | null {
  const cleaned = text.trim().toLowerCase().replace(/cm$/, "").trim();
  if (!/^(\d+([.,]\d*)?|[.,]\d+)$/.test(cleaned)) return null;
  const value = Math.round(Number(cleaned.replace(",", ".")) * 10_000) / 1000;
  return value > 0 ? value : null;
}

/** Format a number the German way, without trailing zeros. */
export function formatNumber(value: number, digits = 2): string {
  let text = value.toFixed(digits);
  if (text.includes(".")) text = text.replace(/0+$/, "").replace(/\.$/, "");
  return (text === "-0" ? "0" : text).replace(".", ",");
}

export const formatCm = (mm: number) => formatNumber(mm / 10);
export const formatSizeCm = (width: number, height: number) =>
  `${formatCm(width)} × ${formatCm(height)} cm`;
