import type { ReactNode } from "react";

export function RootLayout({ children }: { children: ReactNode }) {
  return (
    <div className="page">
      <main>{children}</main>
    </div>
  );
}
