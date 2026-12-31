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
const EMPTY: Draft = { question: "", type: "single_choice", required: false, options: ["", ""] };
const hasOptions = ({ type }: Draft) => type === "single_choice" || type === "multiple_choice";

function Preview({
  title,
  description,
  endDate,
  anonymity,
  questions,
}: {
  title: string;
  description: string;
  endDate: string;
  anonymity: keyof typeof ANONYMITY;
  questions: Draft[];
}) {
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

/** Deux étapes : saisie, puis aperçu. Rien n'est enregistré avant « Publier ». */
export function PublishQuestionnaireModal({
  onClose,
  onDone,
}: {
  onClose: () => void;
  onDone: (id: string | null) => void;
}) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [endDate, setEndDate] = useState(inDays(DEFAULT_DAYS));
  const [anonymity, setAnonymity] = useState<keyof typeof ANONYMITY>("anonymous");
  const [questions, setQuestions] = useState([EMPTY]);
  const [checked, setChecked] = useState(false);
  const [preview, setPreview] = useState(false);
  const set = (index: number, change: Partial<Draft>) =>
    setQuestions(questions.map((question, at) => (at === index ? { ...question, ...change } : question)));
  const validEnd = endDate >= todayInParis() && endDate <= inDays(MAX_DAYS);
  const valid =
    Boolean(title.trim()) &&
    validEnd &&
    questions.every((item) => item.question.trim() && (!hasOptions(item) || validOptions(item.options)));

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
        body: {
          title,
          description,
          end_date: endDate,
          is_anonymous: anonymity === "anonymous",
          questions: questions.map((item) => ({ ...item, options: hasOptions(item) ? item.options : [] })),
        },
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
          <Preview
            title={title}
            description={description}
            endDate={endDate}
            anonymity={anonymity}
            questions={questions}
          />
          <Button variant="secondary" onClick={() => setPreview(false)}>
            Corriger
          </Button>
        </>
      ) : (
        <>
          <TextField
            label="Titre"
            required
            maxLength={255}
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            error={checked && !title.trim() ? "Le titre est obligatoire." : undefined}
          />
          <TextArea
            label="Description"
            rows={2}
            maxLength={2000}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
          <TextField
            type="date"
            label="Dernier jour pour répondre"
            required
            min={todayInParis()}
            max={inDays(MAX_DAYS)}
            value={endDate}
            onChange={(event) => setEndDate(event.target.value)}
            error={checked && !validEnd ? "Choisis un jour entre aujourd'hui et dans un an." : undefined}
          />
          <Select
            label="Réponses"
            required
            options={optionsOf(ANONYMITY)}
            value={anonymity}
            onChange={(event) => setAnonymity(event.target.value as keyof typeof ANONYMITY)}
          />
          {questions.map((item, index) => (
            <fieldset key={index} className="space-y-3 rounded-ui border border-ui-border p-4">
              <legend className="px-1 text-sm font-semibold">Question {index + 1}</legend>
              <TextField
                label="Question"
                aria-label={`Texte de la question ${index + 1}`}
                required
                maxLength={500}
                value={item.question}
                onChange={(event) => set(index, { question: event.target.value })}
                error={checked && !item.question.trim() ? "La question est obligatoire." : undefined}
              />
              <Select
                label="Type de réponse"
                aria-label={`Type de la question ${index + 1}`}
                required
                options={optionsOf(QUESTION_TYPES)}
                value={item.type}
                onChange={(event) => set(index, { type: event.target.value as QuestionType })}
              />
              <Checkbox
                label="Réponse obligatoire"
                checked={item.required}
                onChange={(event) => set(index, { required: event.target.checked })}
              />
              {hasOptions(item) && (
                <OptionsField
                  of={`de la question ${index + 1}`}
                  options={item.options}
                  onChange={(options) => set(index, { options })}
                  max={MAX_OPTIONS}
                  showErrors={checked}
                />
              )}
              {questions.length > 1 && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setQuestions(questions.filter((_, at) => at !== index))}
                >
                  Retirer la question {index + 1}
                </Button>
              )}
            </fieldset>
          ))}
          {questions.length < MAX_QUESTIONS && (
            <Button variant="secondary" onClick={() => setQuestions([...questions, EMPTY])}>
              Ajouter une question
            </Button>
          )}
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
