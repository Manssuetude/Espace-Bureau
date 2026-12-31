import { useSeancesQuery } from "@/modules/seances/seances";

/** Sondages (EB-032). L'API ne renvoie que des totaux : jamais qui a répondu. */

export type PollState = "draft" | "scheduled" | "open" | "closed";

export interface PollSummary {
  id: string;
  title: string;
  state: PollState;
  start_date: string;
  /** Dernier jour pour répondre. */
  end_date: string;
  session_id: string | null;
  session_title: string | null;
  is_theme_vote: boolean;
  respondent_count: number;
  invited_count: number;
}

export interface PollQuestion {
  id: string;
  question: string;
  description: string | null;
  single_response: boolean;
  respondent_count: number;
  options: { id: string; label: string; votes: number }[];
}

export interface PollDetail extends PollSummary {
  description: string | null;
  live_results: boolean;
  questions: PollQuestion[];
  permissions: { close: boolean };
}

export const usePolls = () => useSeancesQuery<PollSummary[]>("/sondages");
export const usePoll = (id: string) => useSeancesQuery<PollDetail>(`/sondages/${id}`);
