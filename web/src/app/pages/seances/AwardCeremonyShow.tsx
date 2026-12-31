import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/common";
import type { CeremonyCategory } from "@/modules/seances/awards";

interface Slide {
  category: CeremonyCategory;
  step: "intro" | "finalists" | "winner";
}

const slidesOf = (categories: CeremonyCategory[]): Slide[] =>
  categories.flatMap((category) => (["intro", "finalists", "winner"] as const).map((step) => ({ category, step })));

const NEXT = ["ArrowRight", "PageDown", " "];
const PREVIOUS = ["ArrowLeft", "PageUp"];

function SlideContent({ slide: { category, step } }: { slide: Slide }) {
  const title = `${category.icon} ${category.name}`.trim();
  if (step === "intro") {
    return (
      <>
        <h1 className="text-5xl font-bold">{title}</h1>
        <p className="text-2xl">{category.description}</p>
      </>
    );
  }
  if (step === "finalists") {
    return (
      <>
        <h1 className="text-3xl font-bold">{title}</h1>
        <ul aria-label="Finalistes" className="space-y-3 text-4xl">
          {category.finalists.map(({ id, name }) => (
            <li key={id}>{name}</li>
          ))}
        </ul>
      </>
    );
  }
  const winners = category.finalists.filter(({ id }) => category.winner_ids.includes(id));
  return (
    <>
      <p className="text-3xl">{title}</p>
      <h1 className="text-6xl font-bold">{winners.map(({ name }) => name).join(" et ")}</h1>
    </>
  );
}

/** Projection de la cérémonie, plein écran : le prix, ses finalistes, puis le lauréat. Sans les scores. */
export function AwardCeremonyShow({ categories, onExit }: { categories: CeremonyCategory[]; onExit: () => void }) {
  const slides = slidesOf(categories);
  const [index, setIndex] = useState(0);
  const last = slides.length - 1;
  const stage = useRef<HTMLDivElement>(null);

  useEffect(() => {
    stage.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      // Un bouton garde sa barre d'espace.
      if (event.key === " " && event.target instanceof HTMLButtonElement) return;
      if (event.key === "Escape") onExit();
      else if (NEXT.includes(event.key)) setIndex((current) => Math.min(current + 1, last));
      else if (PREVIOUS.includes(event.key)) setIndex((current) => Math.max(current - 1, 0));
      else return;
      event.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [last, onExit]);

  return (
    <div
      ref={stage}
      tabIndex={-1}
      role="region"
      aria-label="Projection de la cérémonie"
      className="fixed inset-0 z-50 flex flex-col overflow-auto bg-ui-surface p-6 text-ui-text focus:outline-none"
    >
      <div
        aria-live="polite"
        className="flex flex-1 flex-col items-center justify-center gap-8 break-words text-center"
      >
        <SlideContent slide={slides[index]} />
      </div>
      <div className="flex flex-wrap items-center justify-center gap-3">
        <Button variant="secondary" disabled={index === 0} onClick={() => setIndex(index - 1)}>
          Précédent
        </Button>
        <Button disabled={index === last} onClick={() => setIndex(index + 1)}>
          Suivant
        </Button>
        <Button
          variant="ghost"
          onClick={() => void document.documentElement.requestFullscreen?.().catch(() => undefined)}
        >
          Plein écran
        </Button>
        <Button variant="ghost" onClick={onExit}>
          Quitter
        </Button>
      </div>
    </div>
  );
}
