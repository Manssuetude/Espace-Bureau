import type { LinkItem, ListItem, Setting, SettingValue } from "@/modules/socle/parametres";
import { formatCents, toCents } from "@/utils/money";

/** Au plus, sous un mail. Même limite que l'API. */
export const MAX_LINKS = 10;
const DRIVE_LINK = /^https:\/\/(drive|docs)\.google\.com(\/\S*)?$/;

/** Au plus, dans une liste modifiable. Même limite que l'API. */
export const MAX_ITEMS = 20;

/** Saisie en cours : le texte du champ, même vide ou invalide, l'état de la case, la liste ou les documents. */
export type Draft = string | boolean | ListItem[] | LinkItem[];

export const sameValue = (a: SettingValue, b: SettingValue) => JSON.stringify(a) === JSON.stringify(b);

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

function parseList(setting: Setting, items: ListItem[]): { value: SettingValue } | { error: string } {
  const value = items.map((item) => ({ ...item, label: item.label.trim().replace(/\s+/g, " ") }));
  const max = setting.max_length ?? 50;
  if (value.some(({ label }) => !label || Array.from(label).length > max)) {
    return { error: `Chaque nom a de 1 à ${max} caractères.` };
  }
  if (new Set(value.map(({ label }) => label.toLowerCase())).size < value.length) {
    return { error: "Deux noms sont identiques." };
  }
  return value.some(({ active }) => active) ? { value } : { error: "Garde au moins un élément proposé." };
}

function parseLinks(setting: Setting, items: LinkItem[]): { value: SettingValue } | { error: string } {
  const value = items.map((item) => ({ title: item.title.trim().replace(/\s+/g, " "), url: item.url.trim() }));
  const max = setting.max_length ?? 100;
  if (value.some(({ title }) => !title || Array.from(title).length > max)) {
    return { error: `Chaque titre a de 1 à ${max} caractères.` };
  }
  return value.every(({ url }) => DRIVE_LINK.test(url))
    ? { value }
    : { error: "Chaque lien est un lien Google Drive, en https://." };
}

/** Valeur à envoyer, ou l'erreur à montrer. L'API refait toujours ce contrôle. */
export function parseDraft(setting: Setting, draft: Draft): { value: SettingValue } | { error: string } {
  if (setting.type === "links") return parseLinks(setting, draft as LinkItem[]);
  if (Array.isArray(draft)) return parseList(setting, draft as ListItem[]);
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
  if (Array.isArray(value)) {
    if (setting.type === "links") {
      return (value as LinkItem[]).map(({ title, url }) => `${title} (${url})`).join(", ") || "Aucun";
    }
    return (value as ListItem[]).map(({ label, active }) => (active ? label : `${label} (désactivé)`)).join(", ");
  }
  if (typeof value === "boolean") return value ? "Oui" : "Non";
  if (setting.type === "amount" && typeof value === "number") return formatCents(value);
  return setting.options?.find((option) => option.value === value)?.label ?? String(value);
}

export function boundsText(setting: Setting): string {
  if (setting.type === "integer") return `De ${setting.min} à ${setting.max}.`;
  if (setting.type === "amount") return `De ${formatCents(setting.min ?? 0)} à ${formatCents(setting.max ?? 0)}.`;
  return setting.type === "text" ? `${setting.max_length} caractères au plus.` : "";
}
