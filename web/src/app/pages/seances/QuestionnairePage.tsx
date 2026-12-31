import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { NotFoundPage } from "@/app/pages/MessagePages";
import { BACK_LINK, formatDay } from "@/app/pages/roles/labels";
import { formatAverage, QUESTION_TYPES } from "@/app/pages/seances/labels";
import { PollStateBadge } from "@/app/pages/seances/PollStateBadge";
import { CloseQuestionnaireModal } from "@/app/pages/seances/questionnaireModals";
import { ResultBars } from "@/app/pages/seances/ResultBars";
import { Button, ErrorState, LoadingState } from "@/components/common";
import {
  type QuestionnaireDetail,
  type QuestionResult,
  useQuestionnaire,
  useQuestionnaireResults,
} from "@/modules/seances/apresSeance";
import { apiErrorCode, apiErrorMessage } from "@/modules/socle/api";

type NamedAnswer = NonNullable<QuestionResult["named_answers"]>[number];

function NamedAnswers({
  question,
  answers,
}: {
  question: QuestionnaireDetail["questions"][number];
  answers: NamedAnswer[];
}) {
  const shown = (value: string) => {
    if (question.type === "date") return formatDay(value);
    return question.type === "rating" ? `${value} sur 5` : value;
  };
  return (
    <ul aria-label={`Réponses par nom : ${question.question}`} className="mt-3 space-y-2">
      {answers.map(({ name, values }, index) => (
        <li key={index} className="whitespace-pre-line break-words rounded-ui border border-ui-border p-3 text-sm">
          <span className="font-semibold">{name}</span> : {values.map(shown).join(", ")}
        </li>
      ))}
    </ul>
  );
}

function Result({ question, result }: { question: QuestionnaireDetail["questions"][number]; result?: QuestionResult }) {
  const { choices = [], values = [], average = null, answer_count = 0, named_answers = null } = result ?? {};
  const shown = question.type === "date" ? values.map(formatDay) : values;
  return (
    <div>
      {choices.length > 0 ? (
        <ResultBars
          title={question.question}
          description={question.description}
          multiple={question.type === "multiple_choice"}
          options={choices.map(({ label, count }) => ({
            id: label,
            label: question.type === "rating" ? `${label} sur 5` : label,
            votes: count,
          }))}
          respondents={answer_count}
        />
      ) : (
        <section className="mt-6">
          <h2 className="text-lg font-semibold">{question.question}</h2>
          {question.description && <p className="whitespace-pre-line text-sm">{question.description}</p>}
          <p className="mb-3 text-sm text-ui-text-muted">
            {QUESTION_TYPES[question.type]}. {answer_count} {answer_count > 1 ? "réponses" : "réponse"}
          </p>
          {!named_answers && (
            <ul aria-label={`Réponses : ${question.question}`} className="space-y-2">
              {shown.map((value, index) => (
                <li
                  key={index}
                  className="whitespace-pre-line break-words rounded-ui border border-ui-border p-3 text-sm"
                >
                  {value}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      {average !== null && <p className="mt-2 text-sm font-semibold">Moyenne : {formatAverage(average)}</p>}
      {named_answers && <NamedAnswers question={question} answers={named_answers} />}
    </div>
  );
}

/** Questionnaire et ses réponses (EB-033), réunies par question. Les noms : seulement s'il est nominatif. */
export function QuestionnairePage() {
  const { questionnaireId = "" } = useParams();
  const detail = useQuestionnaire(questionnaireId);
  const results = useQuestionnaireResults(questionnaireId);
  const [closing, setClosing] = useState(false);
  const failed = [detail, results].find((query) => query.isError);
  if (failed) {
    if (["introuvable", "donnees_invalides"].includes(apiErrorCode(failed.error) ?? "")) return <NotFoundPage />;
    return (
      <ErrorState
        title={apiErrorMessage(failed.error, "Le questionnaire n'a pas pu être chargé.")}
        onRetry={() => void Promise.all([detail.refetch(), results.refetch()])}
      />
    );
  }
  if (!detail.data || !results.data) return <LoadingState />;
  const data = detail.data;
  return (
    <section>
      <Link to="/seances/questionnaires" className={BACK_LINK}>
        Tous les questionnaires
      </Link>
      <h1 className="mb-3 flex flex-wrap items-center gap-3 text-2xl font-semibold">
        {data.title}
        <PollStateBadge state={data.state} />
      </h1>
      {data.description && <p className="mb-3 whitespace-pre-line text-sm">{data.description}</p>}
      <p className="text-sm">
        <span className="font-semibold">
          {data.response_count} {data.response_count > 1 ? "personnes ont" : "personne a"} répondu sur{" "}
          {data.invited_count}.
        </span>{" "}
        {data.end_date ? `Dernier jour pour répondre : ${formatDay(data.end_date)}.` : "Sans date de fin."}{" "}
        {data.is_anonymous ? "Réponses anonymes." : "Réponses nominatives : les noms sont affichés."}
      </p>
      {data.permissions.close && (
        <Button variant="danger" className="mt-4" onClick={() => setClosing(true)}>
          Clore le questionnaire
        </Button>
      )}
      {data.questions.map((question) => (
        <Result
          key={question.id}
          question={question}
          result={results.data.find((result) => result.question_id === question.id)}
        />
      ))}
      {closing && <CloseQuestionnaireModal questionnaire={data} onClose={() => setClosing(false)} />}
    </section>
  );
}
