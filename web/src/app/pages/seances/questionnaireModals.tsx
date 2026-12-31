import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatDay, todayInParis } from "@/app/pages/roles/labels";
import { inDays, optionsOf, QUESTION_TYPES } from "@/app/pages/seances/labels";
import { validOptions } from "@/app/pages/seances/options";
import { OptionsField } from "@/app/pages/seances/OptionsField";
import { Banner, Button, Checkbox, Select, TextArea, TextField } from "@/components/common";
import type { QuestionnaireDetail, QuestionType } from "@/modules/seances/apresSeance";

const DEFAULT_DAYS = 14;
const MAX_DAYS = 365;
const MAX_QUESTIONS = 50;
const MAX_OPTIONS = 20;

interface Draft {
  question: string;
  type: QuestionType;
  required: boolean;
  options: string[];
}
const ANONYMITY = {
  anonymous: "Anonyme : le Bureau ne voit jamais les noms",
  named: "Nominatif : le Bureau voit qui a répondu quoi",
};
interface Details {
  title: string;
  description: string;
  endDate: string;
  anonymity: keyof typeof ANONYMITY;
}
const EMPTY: Draft = { question: "", type: "single_choice", required: false, options: ["", ""] };
const hasOptions = ({ type }: Draft) => type === "single_choice" || type === "multiple_choice";
const validEnd = ({ endDate }: Details) => endDate >= todayInParis() && endDate <= inDays(MAX_DAYS);
const isComplete = (details: Details, questions: Draft[]) =>
  Boolean(details.title.trim()) &&
  validEnd(details) &&
  questions.every((item) => item.question.trim() && (!hasOptions(item) || validOptions(item.options)));
const toBody = ({ title, description, endDate, anonymity }: Details, questions: Draft[]) => ({
  title,
  description,
  end_date: endDate,
  is_anonymous: anonymity === "anonymous",
  questions: questions.map((item) => ({ ...item, options: hasOptions(item) ? item.options : [] })),
});

function Preview({ details, questions }: { details: Details; questions: Draft[] }) {
  const { title, description, endDate, anonymity } = details;
  return (
    <section aria-label="Aperçu" className="space-y-3 rounded-ui border border-ui-border p-4 text-sm">
      <h3 className="text-lg font-semibold">{title}</h3>
      {description.trim() && <p className="whitespace-pre-line">{description}</p>}
      <p className="text-ui-text-muted">Dernier jour pour répondre : {formatDay(endDate)}</p>
      <p className="font-semibold">{ANONYMITY[anonymity]}</p>
      <ol className="list-decimal space-y-3 pl-5">
        {questions.map((item, index) => (
          <li key={index}>
            <p className="font-semibold">{item.question}</p>
            <p className="text-ui-text-muted">
              {QUESTION_TYPES[item.type]}, {item.required ? "obligatoire" : "facultative"}
            </p>
            {hasOptions(item) && (
              <ul className="list-disc pl-5">
                {item.options.map((option) => (
                  <li key={option}>{option}</li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}

function DetailsFields({
  details,
  set,
  showErrors,
}: {
  details: Details;
  set: (change: Partial<Details>) => void;
  showErrors: boolean;
}) {
  return (
    <>
      <TextField
        label="Titre"
        required
        maxLength={255}
        value={details.title}
        onChange={(event) => set({ title: event.target.value })}
        error={showErrors && !details.title.trim() ? "Le titre est obligatoire." : undefined}
      />
      <TextArea
        label="Description"
        rows={2}
        maxLength={2000}
        value={details.description}
        onChange={(event) => set({ description: event.target.value })}
      />
      <TextField
        type="date"
        label="Dernier jour pour répondre"
        required
        min={todayInParis()}
        max={inDays(MAX_DAYS)}
        value={details.endDate}
        onChange={(event) => set({ endDate: event.target.value })}
        error={showErrors && !validEnd(details) ? "Choisis un jour entre aujourd'hui et dans un an." : undefined}
      />
      <Select
        label="Réponses"
        required
        options={optionsOf(ANONYMITY)}
        value={details.anonymity}
        onChange={(event) => set({ anonymity: event.target.value as Details["anonymity"] })}
      />
    </>
  );
}

function QuestionsField({
  questions,
  onChange,
  showErrors,
}: {
  questions: Draft[];
  onChange: (questions: Draft[]) => void;
  showErrors: boolean;
}) {
  return (
    <>
      {questions.map((item, index) => (
        <QuestionFields
          key={index}
          item={item}
          index={index}
          set={(change) =>
            onChange(questions.map((question, at) => (at === index ? { ...question, ...change } : question)))
          }
          onRemove={questions.length > 1 ? () => onChange(questions.filter((_, at) => at !== index)) : undefined}
          showErrors={showErrors}
        />
      ))}
      {questions.length < MAX_QUESTIONS && (
        <Button variant="secondary" onClick={() => onChange([...questions, EMPTY])}>
          Ajouter une question
        </Button>
      )}
    </>
  );
}

function QuestionFields({
  item,
  index,
  set,
  onRemove,
  showErrors,
}: {
  item: Draft;
  index: number;
  set: (change: Partial<Draft>) => void;
  /** Absente : c'est la seule question. */
  onRemove?: () => void;
  showErrors: boolean;
}) {
  return (
    <fieldset className="space-y-3 rounded-ui border border-ui-border p-4">
      <legend className="px-1 text-sm font-semibold">Question {index + 1}</legend>
      <TextField
        label="Question"
        aria-label={`Texte de la question ${index + 1}`}
        required
        maxLength={500}
        value={item.question}
        onChange={(event) => set({ question: event.target.value })}
        error={showErrors && !item.question.trim() ? "La question est obligatoire." : undefined}
      />
      <Select
        label="Type de réponse"
        aria-label={`Type de la question ${index + 1}`}
        required
        options={optionsOf(QUESTION_TYPES)}
        value={item.type}
        onChange={(event) => set({ type: event.target.value as QuestionType })}
      />
      <Checkbox
        label="Réponse obligatoire"
        checked={item.required}
        onChange={(event) => set({ required: event.target.checked })}
      />
      {hasOptions(item) && (
        <OptionsField
          of={`de la question ${index + 1}`}
          options={item.options}
          onChange={(options) => set({ options })}
          max={MAX_OPTIONS}
          showErrors={showErrors}
        />
      )}
      {onRemove && (
        <Button variant="ghost" size="sm" onClick={onRemove}>
          Retirer la question {index + 1}
        </Button>
      )}
    </fieldset>
  );
}

/** Deux étapes : saisie, puis aperçu. Rien n'est enregistré avant « Publier ». */
export function PublishQuestionnaireModal({
  onClose,
  onDone,
}: {
  onClose: () => void;
  onDone: (id: string | null) => void;
}) {
  const [details, setDetails] = useState<Details>({
    title: "",
    description: "",
    endDate: inDays(DEFAULT_DAYS),
    anonymity: "anonymous",
  });
  const [questions, setQuestions] = useState([EMPTY]);
  const [checked, setChecked] = useState(false);
  const [preview, setPreview] = useState(false);
  const change = (next: Partial<Details>) => setDetails({ ...details, ...next });
  const valid = isComplete(details, questions);

  return (
    <ChangeModal
      title={preview ? "Aperçu du questionnaire" : "Nouveau questionnaire"}
      submitLabel={preview ? "Publier" : "Voir l'aperçu"}
      reasonField={false}
      validate={() => {
        setChecked(true);
        if (valid) setPreview(true);
        return valid && preview;
      }}
      change={() => ({
        method: "post",
        path: "/questionnaires",
        body: toBody(details, questions),
      })}
      onClose={onClose}
      onDone={onDone}
    >
      {preview ? (
        <>
          <Banner tone="warning">
            Une fois publié, il est visible par tous les membres et ne se modifie plus. Aucun mail n'est envoyé :
            préviens-les si besoin.
          </Banner>
          <Preview details={details} questions={questions} />
          <Button variant="secondary" onClick={() => setPreview(false)}>
            Corriger
          </Button>
        </>
      ) : (
        <>
          <DetailsFields details={details} set={change} showErrors={checked} />
          <QuestionsField questions={questions} onChange={setQuestions} showErrors={checked} />
        </>
      )}
    </ChangeModal>
  );
}

export function CloseQuestionnaireModal({
  questionnaire,
  onClose,
}: {
  questionnaire: QuestionnaireDetail;
  onClose: () => void;
}) {
  return (
    <ChangeModal
      title="Clore le questionnaire"
      description={`« ${questionnaire.title} » n'acceptera plus de réponse. Cette action est définitive.`}
      submitLabel="Clore le questionnaire"
      danger
      change={() => ({ method: "post", path: `/questionnaires/${questionnaire.id}/cloture` })}
      onClose={onClose}
    />
  );
}
