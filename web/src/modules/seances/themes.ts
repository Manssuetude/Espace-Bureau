import type { PollState } from "@/modules/seances/sondages";
import { useSeancesQuery } from "@/modules/seances/seances";

/** Thèmes (EB-031) : propositions des membres, tri par le Bureau, vote. */

export type ThemeStatus = "pending" | "approved" | "rejected" | "current";

export interface Theme {
  id: string;
  title: string;
  description: string;
  category: string | null;
  status: ThemeStatus;
  submitted_by_name: string | null;
  submitted_at: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  review_notes: string | null;
  /** Séances non annulées qui portent ce thème. */
  session_count: number;
}

export interface ThemeVote {
  poll_id: string;
  state: PollState;
  end_date: string;
  respondent_count: number;
  invited_count: number;
  options: { theme_id: string; title: string; votes: number }[];
  /** Vide pendant le vote et si personne n'a voté. Plusieurs : égalité, le Bureau choisit. */
  winner_ids: string[];
}

export interface ThemePeriod {
  window: { id: string; is_open: boolean; starts_at: string; ends_at: string; proposal_count: number } | null;
  vote: ThemeVote | null;
}

export const useThemes = () => useSeancesQuery<Theme[]>("/themes");
export const useThemePeriod = () => useSeancesQuery<ThemePeriod>("/themes/periode");
