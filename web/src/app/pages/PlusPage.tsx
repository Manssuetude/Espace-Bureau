import { Link } from "react-router-dom";

import { splitForPhone } from "@/app/navigation";
import { Icon } from "@/app/shell/Icon";
import { LogoutButton } from "@/app/shell/LogoutButton";
import type { MyRights } from "@/modules/socle/api";

/** « Plus » de la barre du bas : les entrées qui n'y tiennent pas, et la déconnexion. */
export function PlusPage({ rights }: { rights: MyRights }) {
  const { more } = splitForPhone(rights);
  return (
    <section>
      <h1 className="text-2xl font-semibold">Plus</h1>
      {more.length > 0 && (
        <ul className="my-4 divide-y divide-ui-border rounded-ui border border-ui-border">
          {more.map((entry) => (
            <li key={entry.id}>
              <Link
                to={entry.path}
                className="flex min-h-target items-center gap-3 px-4 py-2 font-semibold text-ui-text no-underline"
              >
                <Icon name={entry.icon} className="w-5 text-center" />
                {entry.label}
              </Link>
            </li>
          ))}
        </ul>
      )}
      <LogoutButton className="w-full" />
    </section>
  );
}
