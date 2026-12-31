import { LinksField } from "@/app/pages/parametres/LinksField";
import { ListField } from "@/app/pages/parametres/ListField";
import { boundsText, type Draft, MAX_ITEMS, MAX_LINKS, showValue, toDraft } from "@/app/pages/parametres/values";
import { formatMoment } from "@/app/pages/roles/labels";
import { Button, Checkbox, Select, TextArea, TextField } from "@/components/common";
import type { LinkItem, ListItem, Setting } from "@/modules/socle/parametres";

interface SettingRowProps {
  setting: Setting;
  draft: Draft;
  error?: string;
  onChange: (draft: Draft) => void;
}

function SettingField({ setting, draft, error, onChange }: SettingRowProps) {
  const { label } = setting;
  const hint = [setting.help, boundsText(setting)].filter(Boolean).join(" ");
  if (Array.isArray(draft)) {
    const list = { label, hint, error, onChange };
    return setting.type === "links" ? (
      <LinksField {...list} items={draft as LinkItem[]} max={MAX_LINKS} />
    ) : (
      <ListField {...list} items={draft as ListItem[]} max={MAX_ITEMS} />
    );
  }
  if (typeof draft === "boolean") {
    return <Checkbox label={label} hint={hint} checked={draft} onChange={(event) => onChange(event.target.checked)} />;
  }
  const shared = { label: setting.type === "amount" ? `${label} (€)` : label, hint, error, value: draft };
  if (setting.type === "choice") {
    return <Select {...shared} options={setting.options ?? []} onChange={(event) => onChange(event.target.value)} />;
  }
  if (setting.type === "integer" || setting.type === "amount") {
    return (
      <TextField
        {...shared}
        inputMode={setting.type === "amount" ? "decimal" : "numeric"}
        autoComplete="off"
        className="max-w-xs"
        onChange={(event) => onChange(event.target.value)}
      />
    );
  }
  return (
    <TextArea
      {...shared}
      rows={(setting.max_length ?? 0) > 1000 ? 12 : 3}
      onChange={(event) => onChange(event.target.value)}
    />
  );
}

/** Un paramètre : champ à modifier, ou simple valeur sans le droit de modification. */
export function SettingRow(props: SettingRowProps) {
  const { setting, draft, onChange } = props;
  return (
    <li className="space-y-2 py-5">
      {setting.can_edit ? (
        <SettingField {...props} />
      ) : (
        <div>
          <p className="text-sm font-semibold text-ui-text-label">{setting.label}</p>
          <p className="mt-1 whitespace-pre-line break-words">{showValue(setting, setting.value)}</p>
          {setting.help && <p className="mt-1 text-xs text-ui-text-muted">{setting.help}</p>}
        </div>
      )}
      {setting.pending && <p className="text-xs font-semibold text-ui-text-muted">{setting.pending}</p>}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ui-text-muted">
        <span>
          {setting.updated_at
            ? `Modifié le ${formatMoment(setting.updated_at)} par ${setting.updated_by_name}`
            : "Jamais modifié"}
        </span>
        {setting.can_edit && !Array.isArray(draft) && draft !== toDraft(setting, setting.default) && (
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Valeur par défaut : ${setting.label}`}
            onClick={() => onChange(toDraft(setting, setting.default))}
          >
            Valeur par défaut
          </Button>
        )}
      </div>
    </li>
  );
}
