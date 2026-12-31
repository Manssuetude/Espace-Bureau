import { optionError } from "@/app/pages/seances/options";
import { Button, TextField } from "@/components/common";

interface OptionsFieldProps {
  /** Dit de quelle question il s'agit, par exemple « de la question 2 ». */
  of: string;
  options: string[];
  onChange: (options: string[]) => void;
  max: number;
  showErrors: boolean;
}

/** Choix d'une question, deux au moins. */
export function OptionsField({ of, options, onChange, max, showErrors }: OptionsFieldProps) {
  return (
    <div className="space-y-3">
      {options.map((option, index) => (
        // Pas d'identifiant avant l'enregistrement : la position suffit, rien ne se réordonne.
        <div key={index} className="flex items-start gap-2">
          <TextField
            className="flex-1"
            label={`Choix ${index + 1}`}
            aria-label={`Choix ${index + 1} ${of}`}
            required
            maxLength={255}
            value={option}
            onChange={(event) => onChange(options.map((other, at) => (at === index ? event.target.value : other)))}
            error={showErrors ? optionError(options, index) : undefined}
          />
          {options.length > 2 && (
            <Button
              variant="ghost"
              className="mt-7"
              aria-label={`Retirer le choix ${index + 1} ${of}`}
              onClick={() => onChange(options.filter((_, at) => at !== index))}
            >
              Retirer
            </Button>
          )}
        </div>
      ))}
      {options.length < max && (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Ajouter un choix ${of}`}
          onClick={() => onChange([...options, ""])}
        >
          Ajouter un choix
        </Button>
      )}
    </div>
  );
}
