import { useCallback, useRef, useState } from "react";

import { Icon } from "@/app/shell/Icon";
import { PushSetting } from "@/app/shell/PushSetting";
import { useDismiss } from "@/app/shell/useDismiss";
import { cx, EmptyState, ErrorState, LoadingState } from "@/components/common";
import { useMyNotifications } from "@/modules/socle/hooks";

const DATE_FORMAT = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Europe/Paris",
});

/**
 * Cloche en lecture seule (EB-014). Marquer comme lu, ouvrir un lien et distinguer l'EM de l'EB
 * arrivent avec COM-013.
 */
export function NotificationBell({ userId }: { userId: string }) {
  const [open, setOpen] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const close = useCallback(() => setOpen(false), []);
  useDismiss(container, open, close);
  const { data, isPending, isError, refetch } = useMyNotifications();
  const unread = data?.unread_count ?? 0;

  return (
    <div ref={container} className="relative">
      <button
        type="button"
        aria-expanded={open}
        aria-label={unread > 0 ? `Notifications, ${unread} non lue${unread > 1 ? "s" : ""}` : "Notifications"}
        className="relative inline-flex min-h-target min-w-target items-center justify-center rounded-ui text-lg hover:bg-ui-surface-muted"
        onClick={() => setOpen((value) => !value)}
      >
        <Icon name="bell" />
        {unread > 0 && (
          <span className="absolute right-0 top-0 min-w-5 rounded-full bg-ui-primary px-1 text-center text-xs font-semibold text-ui-on-primary">
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </button>
      {open && (
        <section
          aria-label="Notifications"
          className="absolute right-0 top-full z-20 mt-2 max-h-96 w-80 max-w-[calc(100vw-2rem)] overflow-y-auto rounded-ui border border-ui-border bg-ui-surface shadow-lg"
        >
          {isPending ? (
            <LoadingState />
          ) : isError ? (
            <ErrorState onRetry={() => void refetch()} />
          ) : data.items.length === 0 ? (
            <EmptyState title="Aucune notification" />
          ) : (
            <ul className="divide-y divide-ui-border">
              {data.items.map((item) => (
                <li key={item.id} className="px-4 py-3 text-sm">
                  <p className={cx(item.read_at === null && "font-semibold")}>
                    {item.title}
                    {item.read_at === null && <span className="sr-only"> (non lue)</span>}
                  </p>
                  {item.body && <p className="text-ui-text-label">{item.body}</p>}
                  <p className="text-xs text-ui-text-muted">{DATE_FORMAT.format(new Date(item.created_at))}</p>
                </li>
              ))}
            </ul>
          )}
          <PushSetting userId={userId} />
        </section>
      )}
    </div>
  );
}
