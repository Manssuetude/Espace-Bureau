import { formatDay, formatLastDay, LEVEL_LABELS, MODULE_LABELS } from "@/app/pages/roles/labels";
import type { OneOffRight, PersonDetail } from "@/modules/socle/roles";

interface HistoryLine {
  key: string;
  at: string;
  title: string;
  author: string;
  reason: string | null;
}

export const withCommission = (name: string, commission: string | null) =>
  commission ? `${name} (${commission})` : name;
export const rightName = (right: OneOffRight) =>
  withCommission(`${MODULE_LABELS[right.module] ?? right.module} · ${right.label}`, right.commission_name);

/** Une ligne par changement, le plus récent d'abord. */
export function historyOf(person: PersonDetail): HistoryLine[] {
  const lines: HistoryLine[] = [];
  for (const item of person.assignments) {
    const role = withCommission(item.role_name, item.commission_name);
    const period = item.ends_on
      ? `, du ${formatDay(item.starts_on)} au ${formatDay(item.ends_on)}`
      : `, à partir du ${formatDay(item.starts_on)}`;
    lines.push({
      key: `${item.id}-debut`,
      at: item.created_at,
      title: `Rôle attribué : ${role}${period}`,
      author: item.assigned_by_name,
      reason: item.reason,
    });
    if (item.ended_at) {
      lines.push({
        key: `${item.id}-fin`,
        at: item.ended_at,
        title: `Rôle terminé : ${role}`,
        author: item.ended_by_name ?? "",
        reason: item.end_reason,
      });
    }
  }
  for (const item of person.one_off_rights) {
    const until = item.expires_at ? `, jusqu'au ${formatLastDay(item.expires_at)}` : ", sans date de fin";
    lines.push({
      key: `${item.id}-debut`,
      at: item.starts_at,
      title: `Droit ponctuel donné : ${rightName(item)}, ${LEVEL_LABELS[item.level].toLowerCase()}${until}`,
      author: item.granted_by_name,
      reason: item.reason,
    });
    if (item.revoked_at) {
      lines.push({
        key: `${item.id}-fin`,
        at: item.revoked_at,
        title: `Droit ponctuel révoqué : ${rightName(item)}`,
        author: item.revoked_by_name ?? "",
        reason: item.revoke_reason,
      });
    }
  }
  return lines.sort((a, b) => Date.parse(b.at) - Date.parse(a.at));
}
