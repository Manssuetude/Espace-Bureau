import { useQuery } from "@tanstack/react-query";

import { apiClient } from "@/lib/apiClient";

/** Paramètres par module (EB-015). La liste, les libellés, les bornes et les droits viennent de l'API. */

/** Élément d'une liste modifiable. `value` : code fixe, vide pour un nouvel élément. */
export interface ListItem {
  value: string | null;
  label: string;
  active: boolean;
}

/** Document joint à un mail (EB-041) : lien Google Drive. */
export interface LinkItem {
  title: string;
  url: string;
}

export type SettingValue = number | string | boolean | ListItem[] | LinkItem[];

export interface Setting {
  key: string;
  label: string;
  help: string;
  /** La valeur n'a pas encore d'effet : phrase à montrer. */
  pending: string | null;
  /** `amount` : valeur et bornes en centimes entiers. */
  type: "integer" | "amount" | "text" | "flag" | "choice" | "list" | "links";
  min: number | null;
  max: number | null;
  max_length: number | null;
  options: { value: string; label: string }[] | null;
  value: SettingValue;
  default: SettingValue;
  can_edit: boolean;
  updated_at: string | null;
  updated_by_name: string | null;
}

export interface SettingsTab {
  module: string;
  label: string;
  settings: Setting[];
}

export function useSettings() {
  return useQuery({
    queryKey: ["parametres"],
    queryFn: async () => (await apiClient.get<SettingsTab[]>("/api/v1/parametres")).data,
  });
}
