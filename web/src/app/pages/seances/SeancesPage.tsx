import type { ReactNode } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";

import { canRead, canWrite } from "@/app/navigation";
import { ForbiddenPage, NotFoundPage } from "@/app/pages/MessagePages";
import { AwardCeremonyPage } from "@/app/pages/seances/AwardCeremonyPage";
import { AwardPage } from "@/app/pages/seances/AwardPage";
import { AwardsPage } from "@/app/pages/seances/AwardsPage";
import { OpinionList } from "@/app/pages/seances/OpinionList";
import { OpinionsPage } from "@/app/pages/seances/OpinionsPage";
import { PollList } from "@/app/pages/seances/PollList";
import { PollPage } from "@/app/pages/seances/PollPage";
import { QrPage } from "@/app/pages/seances/QrPage";
import { QuestionnaireList } from "@/app/pages/seances/QuestionnaireList";
import { QuestionnairePage } from "@/app/pages/seances/QuestionnairePage";
import { SECTIONS, type Section } from "@/app/pages/seances/sections";
import { SessionList } from "@/app/pages/seances/SessionList";
import { SessionPage } from "@/app/pages/seances/SessionPage";
import { ThemesPage } from "@/app/pages/seances/ThemesPage";
import { cx } from "@/components/common";
import type { MyRights } from "@/modules/socle/api";

/** Titre et liens vers les sous-pages que la personne peut lire. */
function Overview({ sections, children }: { sections: Section[]; children: ReactNode }) {
  return (
    <>
      <h1 className="mb-3 text-2xl font-semibold">Séances</h1>
      {sections.length > 1 && (
        <nav aria-label="Rubriques des séances" className="mb-4 flex flex-wrap gap-2">
          {sections.map((section) => (
            <NavLink
              key={section.path}
              to={section.path}
              end
              className={({ isActive }) =>
                cx(
                  "inline-flex min-h-target items-center rounded-ui border px-4 text-sm font-semibold",
                  isActive ? "border-ui-primary bg-ui-primary/10 text-ui-primary" : "border-ui-border text-ui-text",
                )
              }
            >
              {section.label}
            </NavLink>
          ))}
        </nav>
      )}
      {children}
    </>
  );
}

/** Écran Séances (EB-025 à EB-033, EB-036). Le front masque ; l'API revérifie chaque droit. */
export function SeancesPage({ rights }: { rights: MyRights }) {
  const sections = SECTIONS.filter((section) => canRead(rights, "seances", [section.part]));
  const guarded = (part: Section["part"], page: ReactNode) =>
    sections.some((section) => section.part === part) ? page : <ForbiddenPage />;
  const overview = (part: Section["part"], page: ReactNode) =>
    guarded(part, <Overview sections={sections}>{page}</Overview>);
  const first = sections[0]?.path ?? "/";
  return (
    <Routes>
      <Route
        index
        element={
          first === "/seances" ? (
            overview("seances", <SessionList canCreate={canWrite(rights, "seances", "seances")} />)
          ) : (
            <Navigate to={first} replace />
          )
        }
      />
      <Route path="awards" element={overview("awards", <AwardsPage />)} />
      <Route path="awards/ceremonie" element={guarded("awards", <AwardCeremonyPage />)} />
      <Route path="awards/:categoryId" element={guarded("awards", <AwardPage />)} />
      <Route
        path="themes"
        element={overview(
          "programme",
          <ThemesPage
            canManage={canWrite(rights, "seances", "programme")}
            canPlan={canWrite(rights, "seances", "seances")}
          />,
        )}
      />
      <Route
        path="sondages"
        element={overview("programme", <PollList canCreate={canWrite(rights, "seances", "programme")} />)}
      />
      <Route path="sondages/:pollId" element={guarded("programme", <PollPage />)} />
      <Route path="avis" element={overview("apres_seance", <OpinionList />)} />
      <Route path="avis/:sessionId" element={guarded("apres_seance", <OpinionsPage />)} />
      <Route
        path="questionnaires"
        element={overview(
          "apres_seance",
          <QuestionnaireList canCreate={canWrite(rights, "seances", "apres_seance")} />,
        )}
      />
      <Route path="questionnaires/:questionnaireId" element={guarded("apres_seance", <QuestionnairePage />)} />
      <Route path=":sessionId/qr" element={canWrite(rights, "seances", "seances") ? <QrPage /> : <ForbiddenPage />} />
      <Route path=":sessionId" element={guarded("seances", <SessionPage />)} />
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
