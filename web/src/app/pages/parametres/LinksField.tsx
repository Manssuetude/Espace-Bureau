import { Banner, Button, TextField } from "@/components/common";
import type { LinkItem } from "@/modules/socle/parametres";

/** Documents sous un mail (EB-041) : un titre et un lien Google Drive chacun. */
export function LinksField({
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
  items: LinkItem[];
  max: number;
  onChange: (items: LinkItem[]) => void;
}) {
  const set = (index: number, change: Partial<LinkItem>) =>
    onChange(items.map((item, at) => (at === index ? { ...item, ...change } : item)));
  return (
    <fieldset className="space-y-3">
      <legend className="text-sm font-semibold text-ui-text-label">{label}</legend>
      <p className="text-xs text-ui-text-muted">{hint}</p>
      {items.map((item, index) => (
        <div key={index} className="space-y-2 rounded-ui border border-ui-border p-3">
          <TextField
            label={`Titre du document ${index + 1}`}
            autoComplete="off"
            value={item.title}
            onChange={(event) => set(index, { title: event.target.value })}
          />
          <TextField
            label={`Lien du document ${index + 1}`}
            type="url"
            autoComplete="off"
            value={item.url}
            onChange={(event) => set(index, { url: event.target.value })}
          />
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Retirer ${item.title || `le document ${index + 1}`}`}
            onClick={() => onChange(items.filter((_, at) => at !== index))}
          >
            Retirer
          </Button>
        </div>
      ))}
      {items.length < max && (
        <Button
          variant="secondary"
          size="sm"
          aria-label={`Ajouter un document : ${label}`}
          onClick={() => onChange([...items, { title: "", url: "" }])}
        >
          Ajouter un document
        </Button>
      )}
      {error && <Banner tone="danger">{error}</Banner>}
    </fieldset>
  );
}
