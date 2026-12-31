import { useSeancesQuery } from "@/modules/seances/seances";

/** Awards (EB-036). L'API ne dit jamais qui a voté ni qui a proposé. */

export type AwardPhase =
  "not_started" | "teasing" | "nomination" | "selection" | "vote" | "ceremony_pending" | "published";

export type AwardStatus =
  | "nomination"
  | "curation"
  | "vote_scheduled"
  | "vote_open"
  | "awaiting_ceremony"
  | "results_published"
  | "not_awarded";

export interface AwardCategory {
  id: string;
  edition_year: number;
  name: string;
  description: string;
  icon: string;
  target_type: "member" | "commission";
  status: AwardStatus;
  reveal_at: string | null;
  nomination_count: number;
  nominator_count: number;
  finalist_count: number;
  voter_count: number;
}

export interface AwardDates {
  teasing_start_at: string | null;
  nomination_start_at: string | null;
  nomination_end_at: string | null;
  vote_start_at: string | null;
  vote_end_at: string | null;
}

export interface Awards extends AwardDates {
  edition_year: number;
  /** Édition passée : lecture seule, sans calendrier. */
  is_current: boolean;
  /** La plus récente d'abord. */
  editions: number[];
  phase: AwardPhase;
  ceremony_session_id: string | null;
  /** Séances possibles pour la cérémonie. */
  sessions: { id: string; title: string; date: string }[];
  nominator_count: number;
  voter_count: number;
  active_member_count: number;
  categories: AwardCategory[];
  can_manage: boolean;
}

export interface AwardDetail extends AwardCategory {
  nominees: { user_id: string; name: string; count: number; is_finalist: boolean }[];
  /** `votes` : vide tant que le vote n'est pas clos. */
  finalists: { id: string; name: string; votes: number | null; is_winner: boolean }[];
  can_manage: boolean;
}

export interface CeremonyCategory {
  id: string;
  name: string;
  description: string;
  icon: string;
  finalists: { id: string; name: string; votes: number }[];
  /** Premiers à égalité, vide sinon. */
  tied_ids: string[];
  /** Vide : égalité à trancher. */
  winner_ids: string[];
}

/** `edition` : une année passée. Vide : l'édition en cours. */
export const useAwards = (edition: string | null) =>
  useSeancesQuery<Awards>(edition ? `/awards?edition=${encodeURIComponent(edition)}` : "/awards");
export const useAward = (id: string) => useSeancesQuery<AwardDetail>(`/awards/prix/${id}`);
export const useCeremony = () => useSeancesQuery<CeremonyCategory[]>("/awards/ceremonie");
