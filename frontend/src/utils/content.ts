/**
 * Interpolation of text content (`content.ts` of the templates).
 * Syntax: "Bonjour {name}" + { name: "John" } → "Bonjour John".
 */
export const interpolate = (template: string, vars: Record<string, string | number>) =>
  template.replace(/\{(\w+)\}/g, (_, key) => String(vars[key] ?? ""));
