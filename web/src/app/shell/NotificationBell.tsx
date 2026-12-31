import { useCallback, useRef, useState } from "react";

import { Link } from "react-router-dom";

import { Icon } from "@/app/shell/Icon";
import { PushSetting } from "@/app/shell/PushSetting";
import { useDismiss } from "@/app/shell/useDismiss";
import { Button, cx, EmptyState, ErrorState, LoadingState } from "@/components/common";
import type { MyNotification, MyNotifications } from "@/modules/socle/api";
import { useMarkAllNotificationsRead, useMarkNotificationRead, useMyNotifications } from "@/modules/socle/hooks";

const DATE_FORMAT = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Europe/Paris",
});

/** Une ligne : ouvre sa page et devient lue. Sans page, le clic la marque seulement comme lue. */
function NotificationItem({
  item,
  onRead,
  onLeave,
}: {
  item: MyNotification;
  onRead: () => void;
  onLeave: () => void;
}) {
  const unread = item.read_at === null;
  const className = "block w-full px-4 py-3 text-left text-sm text-ui-text no-underline";
  const content = (
    <>
      <span className={cx("block", unread && "font-semibold")}>
        {item.title}
        {unread && <span className="sr-only"> (non lue)</span>}
      </span>
      {item.body && <span className="block text-ui-text-label">{item.body}</span>}
      <span className="block text-xs text-ui-text-muted">{DATE_FORMAT.format(new Date(item.created_at))}</span>
    </>
  );
  if (item.link !== null) {
    const open = () => {
      if (unread) onRead();
      onLeave();
    };
    return (
      <Link to={item.link} className={cx(className, "hover:bg-ui-surface-muted")} onClick={open}>
        {content}
      </Link>
    );
  }
  if (unread) {
    return (
      <button
        type="button"
        title="Marquer comme lue"
        className={cx(className, "hover:bg-ui-surface-muted")}
        onClick={onRead}
      >
        {content}
      </button>
    );
  }
  return <div className={className}>{content}</div>;
}

function NotificationList({ data, onLeave }: { data: MyNotifications; onLeave: () => void }) {
  const markRead = useMarkNotificationRead();
  const markAll = useMarkAllNotificationsRead();
  const [latest] = data.items;
  if (!latest) {
    return <EmptyState title="Aucune notification" />;
  }
  return (
    <>
      {data.unread_count > 0 && (
        <div className="border-b border-ui-border px-4 py-2 text-right">
          <Button
            size="sm"
            variant="secondary"
            loading={markAll.isPending}
            onClick={() => markAll.mutate(latest.created_at)}
          >
            Tout marquer comme lu
          </Button>
        </div>
      )}
      {(markRead.isError || markAll.isError) && (
        <p role="alert" className="px-4 py-2 text-sm text-ui-danger">
          Le changement n'a pas abouti. Réessaie.
        </p>
      )}
      <ul className="divide-y divide-ui-border">
        {data.items.map((item) => (
          <li key={item.id}>
            <NotificationItem item={item} onRead={() => markRead.mutate(item.id)} onLeave={onLeave} />
          </li>
        ))}
      </ul>
    </>
  );
}

/** Cloche (EB-014, COM-013) : les 20 dernières notifications qui visent l'EB. */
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
          ) : (
            <NotificationList data={data} onLeave={close} />
          )}
          <PushSetting userId={userId} />
        </section>
      )}
    </div>
  );
}
