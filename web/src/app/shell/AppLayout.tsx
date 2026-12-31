import type { ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";

import { canRead, type NavigationEntry, splitForPhone, visibleEntries } from "@/app/navigation";
import { OfflineNotice } from "@/app/shell/AppNotices";
import { Icon } from "@/app/shell/Icon";
import { LogoutButton } from "@/app/shell/LogoutButton";
import { QuickSearch } from "@/app/shell/QuickSearch";
import { NotificationBell } from "@/app/shell/NotificationBell";
import { cx } from "@/components/common";
import type { MyRights } from "@/modules/socle/api";

function SideLink({ entry }: { entry: NavigationEntry }) {
  return (
    <NavLink
      to={entry.path}
      end={entry.path === "/"}
      className={({ isActive }) =>
        cx(
          "flex min-h-target items-center gap-3 rounded-ui px-3 text-sm font-semibold no-underline",
          isActive ? "bg-ui-primary/10 text-ui-primary-hover" : "text-ui-text-label hover:bg-ui-surface-muted",
        )
      }
    >
      <Icon name={entry.icon} className="w-5 text-center" />
      {entry.label}
    </NavLink>
  );
}

function BottomLink({ entry, active }: { entry: Omit<NavigationEntry, "id">; active?: boolean }) {
  return (
    <NavLink
      to={entry.path}
      end={entry.path === "/"}
      className={({ isActive }) =>
        cx(
          "flex min-h-target min-w-0 flex-1 flex-col items-center justify-center gap-0.5 py-1.5 text-xs font-semibold no-underline",
          isActive || active ? "text-ui-primary-hover" : "text-ui-text-label",
        )
      }
    >
      <Icon name={entry.icon} className="text-lg" />
      <span className="max-w-full truncate">{entry.label}</span>
    </NavLink>
  );
}

/** Cadre des écrans connectés : menu à gauche sur ordinateur, barre du bas sur téléphone. */
export function AppLayout({ rights, children }: { rights: MyRights; children: ReactNode }) {
  const { pathname } = useLocation();
  const { bar, more } = splitForPhone(rights);
  const inMore = more.some((entry) => pathname === entry.path || pathname.startsWith(`${entry.path}/`));

  return (
    <div className="min-h-screen bg-ui-surface font-ui text-ui-text">
      <header className="sticky top-0 z-10 flex items-center gap-3 border-b border-ui-border bg-ui-surface px-4 py-2">
        <span className="hidden w-52 shrink-0 font-semibold md:block">Espace Bureau</span>
        <QuickSearch
          members={canRead(rights, "secretariat", ["membres"])}
          guests={canRead(rights, "integration", ["invitations"])}
        />
        <div className="ml-auto flex items-center gap-2">
          <NotificationBell userId={rights.user_id} />
          <LogoutButton className="hidden md:inline-flex" />
        </div>
      </header>
      <div className="flex">
        <nav aria-label="Menu principal" className="hidden w-60 shrink-0 space-y-1 p-3 md:block">
          {visibleEntries(rights).map((entry) => (
            <SideLink key={entry.id} entry={entry} />
          ))}
        </nav>
        <main className="min-w-0 flex-1 p-4 pb-28 md:p-6">
          <OfflineNotice />
          {children}
        </main>
      </div>
      <nav
        aria-label="Barre du bas"
        className="fixed inset-x-0 bottom-0 z-10 flex border-t border-ui-border bg-ui-surface pb-safe-bottom md:hidden"
      >
        {bar.map((entry) => (
          <BottomLink key={entry.id} entry={entry} />
        ))}
        <BottomLink entry={{ path: "/plus", label: "Plus", icon: "ellipsis" }} active={inMore} />
      </nav>
    </div>
  );
}
