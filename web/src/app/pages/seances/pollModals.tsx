import { useState } from "react";

import { ChangeModal } from "@/app/pages/roles/ChangeModal";
import { formatDay } from "@/app/pages/roles/labels";
import { validOptions } from "@/app/pages/seances/options";
import { OptionsField } from "@/app/pages/seances/OptionsField";
import { Banner, Button, Checkbox, Select, TextArea, TextField } from "@/components/common";
import { useSessions } from "@/modules/seances/seances";
import type { PollDetail } from "@/modules/seances/sondages";

const MAX_QUESTIONS = 20;
const MAX_OPTIONS = 20;

interface QuestionDraft {
  question: string;
  single_response: boolean;
  options: string[];
}
const EMPTY: QuestionDraft = { question: "", single_response: true, options: ["", ""] };

function AudienceField({ value, onChange }: { value: string; onChange: (sessionId: string) => void }) {
  // Sans droit de lire les séances, la liste reste vide : le sondage est alors pour tous les membres.
  const sessions = (useSessions().data ?? []).filter((session) => session.status !== "cancelled");
  return (
    <Select
      label="Pour"
      placeholder="Tous les membres"
      options={sessions.map(({ id, title: name, date }) => ({
        value: id,
        label: date ? `${name}, ${formatDay(date)}` : name,
      }))}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      hint="Choisis une séance pour ne demander qu'aux personnes inscrites."
    />
  );
}

function QuestionsField({
  questions,
  onChange,
  showErrors,
}: {
  questions: QuestionDraft[];
  onChange: (questions: QuestionDraft[]) => void;
  showErrors: boolean;
}) {
  const set = (index: number, change: Partial<QuestionDraft>) =>
    onChange(questions.map((question, at) => (at === index ? { ...question, ...change } : question)));
  return (
    <>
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
            error={showErrors && !item.question.trim() ? "La question est obligatoire." : undefined}
          />
          <Checkbox
            label="Plusieurs réponses possibles"
            checked={!item.single_response}
            onChange={(event) => set(index, { single_response: !event.target.checked })}
          />
          <OptionsField
            of={`de la question ${index + 1}`}
            options={item.options}
            onChange={(options) => set(index, { options })}
            max={MAX_OPTIONS}
            showErrors={showErrors}
          />
          {questions.length > 1 && (
            <Button variant="ghost" size="sm" onClick={() => onChange(questions.filter((_, at) => at !== index))}>
              Retirer la question {index + 1}
            </Button>
          )}
        </fieldset>
      ))}
      {questions.length < MAX_QUESTIONS && (
        <Button variant="secondary" onClick={() => onChange([...questions, EMPTY])}>
          Ajouter une question
        </Button>
      )}
    </>
  );
}

export function CreatePollModal({ onClose, onDone }: { onClose: () => void; onDone: (id: string | null) => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [sessionId, setSessionId] = useState("");
  const [liveResults, setLiveResults] = useState(true);
  const [questions, setQuestions] = useState([EMPTY]);
  const [checked, setChecked] = useState(false);

  return (
    <ChangeModal
      title="Nouveau sondage"
      description="Il s'ouvre tout de suite, pour une semaine. Les réponses sont toujours anonymes."
      submitLabel="Ouvrir le sondage"
      reasonField={false}
      validate={() => {
        setChecked(true);
        return Boolean(title.trim()) && questions.every((item) => item.question.trim() && validOptions(item.options));
      }}
      change={() => ({
        method: "post",
        path: "/sondages",
        body: { title, description, session_id: sessionId || null, live_results: liveResults, questions },
      })}
      onClose={onClose}
      onDone={onDone}
    >
      <Banner tone="info">
        Aucun mail n'est envoyé. Les membres voient le sondage dans leur espace : préviens-les si besoin. Une fois
        ouvert, il ne se modifie plus.
      </Banner>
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
      <AudienceField value={sessionId} onChange={setSessionId} />
      <Checkbox
        label="Montrer les résultats aux membres pendant le vote"
        checked={liveResults}
        onChange={(event) => setLiveResults(event.target.checked)}
      />
      <QuestionsField questions={questions} onChange={setQuestions} showErrors={checked} />
    </ChangeModal>
  );
}

export function ClosePollModal({ poll, onClose }: { poll: PollDetail; onClose: () => void }) {
  return (
    <ChangeModal
      title="Clore le sondage"
      description={`« ${poll.title} » n'acceptera plus de réponse. Cette action est définitive.`}
      submitLabel="Clore le sondage"
      danger
      change={() => ({ method: "post", path: `/sondages/${poll.id}/cloture` })}
      onClose={onClose}
    />
  );
}
