import { type FormEvent, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { apiErrorCode } from "@/modules/socle/api";
import { useLoginWithCode, useRequestLoginCode } from "@/modules/socle/hooks";
import { loginErrorMessage } from "@/modules/socle/messages";

/** Connexion en deux étapes : l'adresse Manssuétude, puis le code reçu par mail (EB-006). */
export function LoginPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [step, setStep] = useState<"email" | "code">("email");
  const [info, setInfo] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(
    params.get("refus") === "acces" ? loginErrorMessage("acces_refuse") : null,
  );
  const requestCode = useRequestLoginCode();
  const login = useLoginWithCode();

  function onSubmitEmail(event: FormEvent) {
    event.preventDefault();
    setError(null);
    requestCode.mutate(email.trim(), {
      onSuccess: (data) => {
        setInfo(data.message);
        setStep("code");
      },
      onError: (err) => setError(loginErrorMessage(apiErrorCode(err))),
    });
  }

  function onSubmitCode(event: FormEvent) {
    event.preventDefault();
    setError(null);
    login.mutate(
      { email: email.trim(), code: code.trim() },
      {
        onSuccess: () => navigate("/", { replace: true }),
        onError: (err) => setError(loginErrorMessage(apiErrorCode(err))),
      },
    );
  }

  return (
    <section className="login">
      <h1>Espace Bureau</h1>
      {step === "email" ? (
        <form onSubmit={onSubmitEmail}>
          <label htmlFor="login-email">Adresse Manssuétude</label>
          <input
            id="login-email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
          <button type="submit" disabled={requestCode.isPending}>
            Recevoir un code
          </button>
        </form>
      ) : (
        <form onSubmit={onSubmitCode}>
          {info && <p className="muted">{info}</p>}
          <label htmlFor="login-code">Code reçu par mail</label>
          <input
            id="login-code"
            inputMode="numeric"
            autoComplete="one-time-code"
            pattern="[0-9]{6}"
            maxLength={6}
            required
            value={code}
            onChange={(event) => setCode(event.target.value)}
          />
          <button type="submit" disabled={login.isPending}>
            Se connecter
          </button>
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setStep("email");
              setCode("");
              setError(null);
            }}
          >
            Changer d'adresse ou demander un nouveau code
          </button>
        </form>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
