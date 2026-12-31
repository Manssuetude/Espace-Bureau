import { percent } from "@/app/pages/seances/labels";

interface ResultBarsProps {
  title: string;
  description?: string | null;
  multiple: boolean;
  options: { id: string; label: string; votes: number }[];
  /** Personnes qui ont répondu à cette question : base des pourcentages. */
  respondents: number;
}

/** Totaux d'une question à choix. */
export function ResultBars({ title, description, multiple, options, respondents }: ResultBarsProps) {
  return (
    <section className="mt-6">
      <h2 className="text-lg font-semibold">{title}</h2>
      {description && <p className="whitespace-pre-line text-sm">{description}</p>}
      <p className="mb-3 text-sm text-ui-text-muted">
        {respondents} {respondents > 1 ? "réponses" : "réponse"}
        {multiple && ". Plusieurs choix possibles par personne"}
      </p>
      <ul aria-label={`Résultats : ${title}`} className="space-y-3">
        {options.map((option) => (
          <li key={option.id} className="text-sm">
            <div className="flex justify-between gap-3">
              <span className="min-w-0 break-words font-semibold">{option.label}</span>
              <span className="shrink-0">
                {option.votes} ({percent(option.votes, respondents)} %)
              </span>
            </div>
            <div aria-hidden="true" className="mt-1 h-2 overflow-hidden rounded-full bg-ui-surface-muted">
              <div className="h-full bg-ui-primary" style={{ width: `${percent(option.votes, respondents)}%` }} />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
