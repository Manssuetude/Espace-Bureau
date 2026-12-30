import type { JournalLine } from "@/modules/socle/journal";

export const NO_AUTHOR = "Auteur non renseigné";

export const APPS: Record<string, string> = {
  em: "Espace Membre",
  eb: "Espace Bureau",
  system: "Système",
};

export const authorName = (line: JournalLine) => line.author?.name ?? NO_AUTHOR;
export const lineTitle = (line: JournalLine) => (line.subject ? `${line.title} : ${line.subject}` : line.title);
