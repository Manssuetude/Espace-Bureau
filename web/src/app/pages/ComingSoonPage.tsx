import type { NavigationEntry } from "@/app/navigation";
import { Icon } from "@/app/shell/Icon";
import { EmptyState } from "@/components/common";

/** Module pas encore construit. */
export function ComingSoonPage({ entry }: { entry: NavigationEntry }) {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{entry.label}</h1>
      <EmptyState icon={<Icon name={entry.icon} />} title="Bientôt" description="Cette page arrive bientôt." />
    </section>
  );
}
