import { act, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { click, dialog, fakeApi, open, rightsOn, submit } from "@/app/pages/seances/testing";

/** QR de présence (EB-028), avec une API simulée. Données fictives. */

const SESSION = {
  id: "s1",
  title: "Séance fictive",
  theme: null,
  type: "group",
  date: "2027-01-10",
  start_time: "18:30:00",
  end_time: "20:30:00",
  is_online: false,
  location_id: null,
  location_name: null,
  max_participants: 30,
  status: "ongoing",
  registered_count: 0,
  description: null,
  location_address: null,
  location_instructions: null,
  member_count: 0,
  guest_count: 0,
  cancellation: null,
  permissions: { edit: true },
};
const OPEN = {
  duration_minutes: 60,
  window: {
    opened_at: "2027-01-10T17:30:00Z",
    closes_at: "2027-01-10T18:30:00Z",
    remaining_seconds: 3600,
    url: "https://em.example.test/presence?f=w1&c=code1",
    refresh_in_seconds: 5,
  },
};
const CLOSED = { duration_minutes: 45, window: null };
const api = fakeApi(() => ({
  "/me/droits": rightsOn(["seances", "write"]),
  "/seances/s1": SESSION,
  "/seances/s1/qr": CLOSED,
}));

afterEach(() => vi.useRealTimers());

test("ouvrir le QR depuis la fiche : durée des paramètres, sans raison à donner", async () => {
  open("/seances/s1");
  expect(await screen.findByRole("link", { name: "QR de présence" })).toHaveAttribute("href", "/seances/s1/qr");
});

test("QR fermé puis ouvert", async () => {
  open("/seances/s1/qr");
  expect(await screen.findByText("Le QR est fermé.")).toBeInTheDocument();
  await click("Ouvrir le QR");
  expect(dialog().getByText(/pendant 45 minutes/)).toBeInTheDocument();
  api.answers["/seances/s1/qr"] = OPEN;
  await submit("Ouvrir");
  expect(await screen.findByTitle("QR code de présence")).toBeInTheDocument();
  expect(screen.getByRole("timer")).toHaveTextContent(/1:00:00|59:5\d/);
  expect(api.writes).toEqual([{ call: "post /seances/s1/qr", body: {} }]);

  await click("Fermer le QR");
  api.answers["/seances/s1/qr"] = CLOSED;
  await submit("Fermer le QR");
  expect(await screen.findByText("Le QR est fermé.")).toBeInTheDocument();
  expect(api.writes[1].call).toBe("post /seances/s1/qr/fermeture");
});

test("le code se relit tout seul, et disparaît si la connexion est coupée", async () => {
  api.answers["/seances/s1/qr"] = OPEN;
  vi.useFakeTimers({ shouldAdvanceTime: true });
  open("/seances/s1/qr");
  await screen.findByTitle("QR code de présence");
  const reads = () => api.reads.filter((path) => path === "/seances/s1/qr").length;
  const before = reads();
  await act(() => vi.advanceTimersByTimeAsync(5_500));
  await waitFor(() => expect(reads()).toBeGreaterThan(before));

  delete api.answers["/seances/s1/qr"];
  await act(() => vi.advanceTimersByTimeAsync(12_000));
  expect(await screen.findByText(/La connexion est coupée/)).toBeInTheDocument();
  expect(screen.queryByTitle("QR code de présence")).not.toBeInTheDocument();
});

test("sans la modification : ni lien, ni écran", async () => {
  api.answers["/me/droits"] = rightsOn(["seances", "read"]);
  api.answers["/seances/s1"] = { ...SESSION, permissions: { edit: false } };
  open("/seances/s1");
  expect(await screen.findByText("Séance fictive")).toBeInTheDocument();
  expect(screen.queryByRole("link", { name: "QR de présence" })).not.toBeInTheDocument();
});
