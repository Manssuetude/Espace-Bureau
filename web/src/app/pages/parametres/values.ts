import type { Setting, SettingValue } from "@/modules/socle/parametres";
import { formatCents, toCents } from "@/utils/money";

/** Saisie en cours : le texte du champ, même vide ou invalide, ou l'état de la case. */
export type Draft = string | boolean;

/** Un montant se saisit en euros : 12050 devient 120,50. */
export function toDraft(setting: Setting, value: SettingValue): Draft {
  if (typeof value !== "number") return value;
  if (setting.type !== "amount") return String(value);
  return `${Math.floor(value / 100)},${String(value % 100).padStart(2, "0")}`;
}

function parseEuros(text: string): number | null {
  try {
    return toCents(text.replace(/[\s€]/g, "").replace(",", "."));
  } catch {
    return null;
  }
}

/** Valeur à envoyer, ou l'erreur à montrer. L'API refait toujours ce contrôle. */
export function parseDraft(setting: Setting, draft: Draft): { value: SettingValue } | { error: string } {
  if (typeof draft === "boolean" || setting.type === "choice") return { value: draft };
  const text = draft.replace(/\r\n/g, "\n").trim();
  if (setting.type === "integer") {
    const value = Number(text);
    const { min, max } = setting;
    if (!/^-?\d+$/.test(text) || (min !== null && value < min) || (max !== null && value > max)) {
      return { error: `Indique un nombre entier de ${min} à ${max}.` };
    }
    return { value };
  }
  if (setting.type === "amount") {
    const cents = parseEuros(text);
    if (
      cents === null ||
      (setting.min !== null && cents < setting.min) ||
      (setting.max !== null && cents > setting.max)
    ) {
      return { error: `Indique un montant. ${boundsText(setting)}` };
    }
    return { value: cents };
  }
  if (!text) return { error: "Indique un texte." };
  // Compté comme l'API : un emoji simple vaut un caractère.
  const length = Array.from(text).length;
  if (setting.max_length !== null && length > setting.max_length) {
    return { error: `${setting.max_length} caractères au plus (${length} saisis).` };
  }
  return { value: text };
}

export function showValue(setting: Setting, value: SettingValue): string {
  if (typeof value === "boolean") return value ? "Oui" : "Non";
  if (setting.type === "amount" && typeof value === "number") return formatCents(value);
  return setting.options?.find((option) => option.value === value)?.label ?? String(value);
}

export function boundsText(setting: Setting): string {
  if (setting.type === "integer") return `De ${setting.min} à ${setting.max}.`;
  if (setting.type === "amount") return `De ${formatCents(setting.min ?? 0)} à ${formatCents(setting.max ?? 0)}.`;
  return setting.type === "text" ? `${setting.max_length} caractères au plus.` : "";
}
