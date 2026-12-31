import { useState } from "react";
import { Link } from "react-router-dom";

import { formatDay, todayInParis } from "@/app/pages/roles/labels";
import { hoursOf, shortTime } from "@/app/pages/seances/labels";
import { SessionStatusBadge } from "@/app/pages/seances/SessionStatusBadge";
import { addMonths, monthLabel, weeksOf } from "@/app/pages/seances/month";
import { Button, cx } from "@/components/common";
import type { SessionSummary } from "@/modules/seances/seances";

const WEEKDAYS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"];

const byTime = (a: SessionSummary, b: SessionSummary) =>
  `${a.date} ${a.start_time ?? ""}`.localeCompare(`${b.date} ${b.start_time ?? ""}`);

function MonthList({ sessions }: { sessions: SessionSummary[] }) {
  return (
    <ul
      data-testid="calendrier-liste"
      className="divide-y divide-ui-border rounded-ui border border-ui-border empty:hidden md:hidden"
    >
      {sessions.map((session) => (
        <li key={session.id} className="px-4 py-2 text-sm">
          <Link to={`/seances/${session.id}`} className="inline-flex min-h-target items-center font-semibold">
            {session.title}
          </Link>
          <span className="flex flex-wrap items-center gap-2 text-ui-text-muted">
            {session.date && formatDay(session.date)} {hoursOf(session)} <SessionStatusBadge status={session.status} />
          </span>
        </li>
      ))}
    </ul>
  );
}

function MonthGrid({ month, today, sessions }: { month: string; today: string; sessions: SessionSummary[] }) {
  return (
    <table data-testid="calendrier" className="hidden w-full table-fixed border-collapse text-sm md:table">
      <caption className="sr-only">Séances de {monthLabel(month)}</caption>
      <thead>
        <tr>
          {WEEKDAYS.map((day) => (
            <th key={day} scope="col" className="p-2 text-left font-semibold">
              {day}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {weeksOf(month).map((week) => (
          <tr key={week.find(Boolean)}>
            {week.map((day, index) => (
              <td
                key={day ?? index}
                aria-current={day === today ? "date" : undefined}
                className={cx(
                  "h-24 border border-ui-border p-2 align-top",
                  day === null && "bg-ui-surface-muted",
                  day === today && "bg-ui-primary/10",
                )}
              >
                {day && <span className="text-ui-text-muted">{Number(day.slice(8))}</span>}
                {day !== null &&
                  sessions
                    .filter((session) => session.date === day)
                    .map((session) => (
                      <Link
                        key={session.id}
                        to={`/seances/${session.id}`}
                        className={cx(
                          "mt-1 block break-words font-semibold",
                          session.status === "cancelled" && "line-through",
                        )}
                      >
                        {shortTime(session.start_time)} {session.title}
                        {session.status === "cancelled" && <span className="sr-only"> (annulée)</span>}
                      </Link>
                    ))}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Un mois à la fois : grille sur ordinateur, liste sur téléphone. */
export function SessionCalendar({ sessions }: { sessions: SessionSummary[] }) {
  const today = todayInParis();
  const [month, setMonth] = useState(today.slice(0, 7));
  const inMonth = sessions.filter((session) => session.date?.startsWith(month)).sort(byTime);
  return (
    <div className="mt-4">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Button variant="secondary" onClick={() => setMonth(addMonths(month, -1))}>
          Mois précédent
        </Button>
        <h2 aria-live="polite" className="min-w-40 text-center text-lg font-semibold">
          {monthLabel(month)}
        </h2>
        <Button variant="secondary" onClick={() => setMonth(addMonths(month, 1))}>
          Mois suivant
        </Button>
        <Button variant="ghost" onClick={() => setMonth(today.slice(0, 7))}>
          Aujourd'hui
        </Button>
      </div>

      {inMonth.length === 0 && <p className="mb-4 text-sm text-ui-text-muted">Aucune séance ce mois-ci.</p>}

      <MonthList sessions={inMonth} />

      <MonthGrid month={month} today={today} sessions={inMonth} />
    </div>
  );
}
