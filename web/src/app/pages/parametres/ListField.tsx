import { Banner, Button, Checkbox, TextField } from "@/components/common";
import type { ListItem } from "@/modules/socle/parametres";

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
  const set = (index: number, change: Partial<ListItem>) =>
    onChange(items.map((item, at) => (at === index ? { ...item, ...change } : item)));
  return (
    <fieldset className="space-y-3">
      <legend className="text-sm font-semibold text-ui-text-label">{label}</legend>
      <p className="text-xs text-ui-text-muted">{hint}</p>
      {items.map((item, index) => (
        <div key={index} className="space-y-2 rounded-ui border border-ui-border p-3">
          <TextField
            label={`Nom ${index + 1}`}
            autoComplete="off"
            value={item.label}
            onChange={(event) => set(index, { label: event.target.value })}
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Checkbox
              label="Proposé"
              aria-label={`Proposé : ${item.label || `nom ${index + 1}`}`}
              checked={item.active}
              onChange={(event) => set(index, { active: event.target.checked })}
            />
            {items.length > 1 && (
              <Button
                variant="ghost"
                size="sm"
                aria-label={`Supprimer ${item.label || `le nom ${index + 1}`}`}
                onClick={() => onChange(items.filter((_, at) => at !== index))}
              >
                Supprimer
              </Button>
            )}
          </div>
        </div>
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
