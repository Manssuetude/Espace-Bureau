/** Contrôles des choix d'une question, que l'API refait. */

const same = (text: string) => text.trim().toLocaleLowerCase("fr");

export function optionError(options: string[], index: number): string | undefined {
  const option = options[index] ?? "";
  if (!option.trim()) return "Écris ce choix ou retire-le.";
  if (options.findIndex((other) => same(other) === same(option)) !== index) return "Ce choix est déjà dans la liste.";
}

export const validOptions = (options: string[]) =>
  options.length >= 2 && options.every((_, index) => optionError(options, index) === undefined);
