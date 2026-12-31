import { useSeancesQuery } from "@/modules/seances/seances";
import type { PollState } from "@/modules/seances/sondages";

/** Après la séance (EB-033) : avis et questionnaires. L'API ne dit qui a répondu que pour un questionnaire nominatif. */

export interface RatedSession {
  id: string;
  title: string;
  date: string | null;
  registered_count: number;
  rating_count: number;
  /** Sur 5. Vide sans avis. */
  average_rating: number | null;
}

export interface Opinions extends RatedSession {
  ratings: { rating: number; count: number }[];
  comments: { rating: number; comment: string }[];
}

export type QuestionType = "single_choice" | "multiple_choice" | "text" | "rating" | "number" | "date";

export interface QuestionnaireSummary {
  id: string;
  title: string;
  state: PollState;
  start_date: string | null;
  /** Dernier jour pour répondre. Vide : sans limite. */
  end_date: string | null;
  is_anonymous: boolean;
  response_count: number;
  invited_count: number;
}

export interface QuestionnaireDetail extends QuestionnaireSummary {
  description: string | null;
  questions: {
    id: string;
    question: string;
    description: string | null;
    type: QuestionType;
    required: boolean;
    options: { id: string; label: string }[];
  }[];
  permissions: { close: boolean };
}

export interface QuestionResult {
  question_id: string;
  answer_count: number;
  choices: { label: string; count: number }[];
  average: number | null;
  values: string[];
  /** Vide pour un questionnaire anonyme. */
  named_answers: { name: string; values: string[] }[] | null;
}

export const useRatedSessions = () => useSeancesQuery<RatedSession[]>("/avis");
export const useOpinions = (sessionId: string) => useSeancesQuery<Opinions>(`/seances/${sessionId}/avis`);
export const useQuestionnaires = () => useSeancesQuery<QuestionnaireSummary[]>("/questionnaires");
export const useQuestionnaire = (id: string) => useSeancesQuery<QuestionnaireDetail>(`/questionnaires/${id}`);
export const useQuestionnaireResults = (id: string) =>
  useSeancesQuery<QuestionResult[]>(`/questionnaires/${id}/reponses`);
