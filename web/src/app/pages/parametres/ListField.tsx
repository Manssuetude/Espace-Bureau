import { Banner, Button, Checkbox, TextField } from "@/components/common";
import type { ListItem } from "@/modules/socle/parametres";

function ItemFields({
  item,
  index,
  set,
  onRemove,
}: {
  item: ListItem;
  index: number;
  set: (change: Partial<ListItem>) => void;
  /** Absente : c'est le seul élément. */
  onRemove?: () => void;
}) {
  return (
    <div className="space-y-2 rounded-ui border border-ui-border p-3">
      <TextField
        label={`Nom ${index + 1}`}
        autoComplete="off"
        value={item.label}
        onChange={(event) => set({ label: event.target.value })}
      />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Checkbox
          label="Proposé"
          aria-label={`Proposé : ${item.label || `nom ${index + 1}`}`}
          checked={item.active}
          onChange={(event) => set({ active: event.target.checked })}
        />
        {onRemove && (
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Supprimer ${item.label || `le nom ${index + 1}`}`}
            onClick={onRemove}
          >
            Supprimer
          </Button>
        )}
      </div>
    </div>
  );
}

/** Liste modifiable (types de séance) : ajouter, renommer, désactiver, supprimer. L'API refuse de supprimer un élément utilisé. */
export function ListField({
  label,
  hint,
  error,
  items,
  max,
  onChange,
}: {
  label: string;
  hint: string;
  error?: string;
  items: ListItem[];
  max: number;
  onChange: (items: ListItem[]) => void;
}) {
  return (
    <fieldset className="space-y-3">
      <legend className="text-sm font-semibold text-ui-text-label">{label}</legend>
      <p className="text-xs text-ui-text-muted">{hint}</p>
      {items.map((item, index) => (
        <ItemFields
          key={index}
          item={item}
          index={index}
          set={(change) => onChange(items.map((other, at) => (at === index ? { ...other, ...change } : other)))}
          onRemove={items.length > 1 ? () => onChange(items.filter((_, at) => at !== index)) : undefined}
        />
      ))}
      {items.length < max && (
        <Button
          variant="secondary"
          size="sm"
          onClick={() => onChange([...items, { value: null, label: "", active: true }])}
        >
          Ajouter
        </Button>
      )}
      {error && <Banner tone="danger">{error}</Banner>}
    </fieldset>
  );
}
