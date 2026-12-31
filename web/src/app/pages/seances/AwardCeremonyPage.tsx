import { useState } from "react";
import { Link } from "react-router-dom";

import { AwardCeremonyShow } from "@/app/pages/seances/AwardCeremonyShow";
import { SimpleActionModal } from "@/app/pages/seances/awardModals";
import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { BACK_LINK } from "@/app/pages/roles/labels";
import { Badge, Button, EmptyState, ErrorState, LoadingState, Select } from "@/components/common";
import { type CeremonyCategory, useCeremony } from "@/modules/seances/awards";
import { apiErrorMessage } from "@/modules/socle/api";

const ALL = "tous";

/** Choix affiché pour une égalité : vide, un finaliste, ou tous ensemble. */
const savedChoice = ({ winner_ids }: CeremonyCategory) => (winner_ids.length > 1 ? ALL : (winner_ids[0] ?? ""));

function CategoryRow({
  item,
  choice,
  onChoose,
  onMoveUp,
  onMoveDown,
}: {
  item: CeremonyCategory;
  choice: string;
  onChoose: (choice: string) => void;
  onMoveUp?: () => void;
  onMoveDown?: () => void;
}) {
  return (
    <li className="flex flex-wrap items-center gap-3 px-4 py-3">
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{`${item.icon} ${item.name}`.trim()}</p>
        {item.tied_ids.length > 0 ? (
          <Select
            label={`Égalité pour ${item.name}`}
            hint="Une fois des co-lauréats enregistrés, tu ne peux plus revenir à un seul."
            placeholder="À trancher"
            value={choice}
            onChange={(event) => onChoose(event.target.value)}
            options={[
              ...item.finalists
                .filter(({ id }) => item.tied_ids.includes(id))
                .map(({ id, name, votes }) => ({ value: id, label: `${name} (${votes} voix)` })),
              { value: ALL, label: "Tous co-lauréats" },
            ]}
          />
        ) : (
          <p className="text-sm text-ui-text-muted">
            {item.finalists
              .filter(({ id }) => item.winner_ids.includes(id))
              .map(({ name, votes }) => `${name} (${votes} voix)`)}
          </p>
        )}
      </div>
      {item.winner_ids.length === 0 && <Badge tone="warning">Égalité</Badge>}
      <Button variant="ghost" aria-label={`Monter ${item.name}`} disabled={!onMoveUp} onClick={onMoveUp}>
        ↑
      </Button>
      <Button variant="ghost" aria-label={`Descendre ${item.name}`} disabled={!onMoveDown} onClick={onMoveDown}>
        ↓
      </Button>
    </li>
  );
}

function SaveModal({
  categories,
  order,
  choices,
  onClose,
}: {
  categories: CeremonyCategory[];
  order: string[];
  choices: Record<string, string>;
  onClose: () => void;
}) {
  const chosenIds = (item: CeremonyCategory) => (choices[item.id] === ALL ? item.tied_ids : [choices[item.id]]);
  return (
    <ChangeModal
      title="Enregistrer la préparation"
      submitLabel="Enregistrer"
      change={() => ({
        method: "put",
        path: "/awards/ceremonie",
        body: {
          order,
          choices: Object.fromEntries(
            categories.filter((item) => choices[item.id]).map((item) => [item.id, chosenIds(item)]),
          ),
        },
      })}
      onClose={onClose}
    />
  );
}

function Preparation({ categories }: { categories: CeremonyCategory[] }) {
  const [order, setOrder] = useState(categories.map(({ id }) => id));
  const [choices, setChoices] = useState(
    Object.fromEntries(
      categories.filter((item) => item.tied_ids.length > 0).map((item) => [item.id, savedChoice(item)]),
    ),
  );
  const [opened, setOpened] = useState<"save" | "show" | "publish" | null>(null);
  const sorted = order.flatMap((id) => categories.find((item) => item.id === id) ?? []);
  const isDirty =
    order.some((id, index) => id !== categories[index]?.id) ||
    categories.some((item) => item.tied_ids.length > 0 && choices[item.id] !== savedChoice(item));
  const isReady = !isDirty && categories.every((item) => item.winner_ids.length > 0);

  const move = (index: number, step: -1 | 1) => {
    const next = [...order];
    [next[index], next[index + step]] = [next[index + step], next[index]];
    setOrder(next);
  };

  if (opened === "show") return <AwardCeremonyShow categories={sorted} onExit={() => setOpened(null)} />;
  return (
    <>
      <p className="mb-4 text-sm">
        Règle l'ordre de passage et tranche les égalités, puis lance la projection. Cette page montre les lauréats : ne
        la projette pas.
      </p>
      <ol aria-label="Ordre de passage" className="divide-y divide-ui-border rounded-ui border border-ui-border">
        {sorted.map((item, index) => (
          <CategoryRow
            key={item.id}
            item={item}
            choice={choices[item.id]}
            onChoose={(choice) => setChoices({ ...choices, [item.id]: choice })}
            onMoveUp={index > 0 ? () => move(index, -1) : undefined}
            onMoveDown={index < sorted.length - 1 ? () => move(index, 1) : undefined}
          />
        ))}
      </ol>
      <div className="mt-4 flex flex-wrap gap-3">
        <Button disabled={!isDirty} onClick={() => setOpened("save")}>
          Enregistrer la préparation
        </Button>
        <Button variant="secondary" disabled={!isReady} onClick={() => setOpened("show")}>
          Lancer la projection
        </Button>
        <Button variant="secondary" disabled={!isReady} onClick={() => setOpened("publish")}>
          Publier les résultats
        </Button>
      </div>
      {opened === "save" && (
        <SaveModal categories={categories} order={order} choices={choices} onClose={() => setOpened(null)} />
      )}
      {opened === "publish" && <SimpleActionModal action="publish" onClose={() => setOpened(null)} />}
    </>
  );
}

/** Cérémonie des Awards (EB-036) : préparation, projection, publication. */
export function AwardCeremonyPage() {
  const { data, isPending, isError, error, refetch } = useCeremony();
  return (
    <section>
      <Link to="/seances/awards" className={BACK_LINK}>
        Tous les prix
      </Link>
      <h1 className="mb-3 text-2xl font-semibold">Cérémonie des Awards</h1>
      {isPending && <LoadingState />}
      {isError && (
        <ErrorState
          title={apiErrorMessage(error, "La cérémonie n'a pas pu être chargée.")}
          onRetry={() => void refetch()}
        />
      )}
      {data?.length === 0 && (
        <EmptyState title="Aucun prix en attente" description="La cérémonie se prépare une fois le vote clos." />
      )}
      {/* La clé remet le formulaire à jour après un enregistrement. */}
      {data && data.length > 0 && <Preparation key={JSON.stringify(data)} categories={data} />}
    </section>
  );
}
