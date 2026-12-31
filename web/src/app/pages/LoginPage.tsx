import { type FormEvent, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { apiErrorCode } from "@/modules/socle/api";
import { useLoginWithCode, useRequestLoginCode } from "@/modules/socle/hooks";
import { loginErrorMessage } from "@/modules/socle/messages";

function EmailForm({
  email,
  setEmail,
  pending,
  onSubmit,
}: {
  email: string;
  setEmail: (email: string) => void;
  pending: boolean;
  onSubmit: (event: FormEvent) => void;
}) {
  return (
    <form onSubmit={onSubmit}>
      <label htmlFor="login-email">Adresse Manssuétude</label>
      <input
        id="login-email"
        type="email"
        autoComplete="email"
        required
        value={email}
        onChange={(event) => setEmail(event.target.value)}
      />
      <button type="submit" disabled={pending}>
        Recevoir un code
      </button>
    </form>
  );
}

function CodeForm({
  info,
  pending,
  onSubmit,
  onBack,
}: {
  info: string | null;
  pending: boolean;
  onSubmit: (code: string) => void;
  onBack: () => void;
}) {
  const [code, setCode] = useState("");
  const submit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit(code);
  };
  return (
    <form onSubmit={submit}>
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
      <button type="submit" disabled={pending}>
        Se connecter
      </button>
      <button type="button" className="link-button" onClick={onBack}>
        Changer d'adresse ou demander un nouveau code
      </button>
    </form>
  );
}

function ErrorMessage({ text }: { text: string }) {
  return (
    <p className="error" role="alert">
      {text}
    </p>
  );
}

/** Connexion en deux étapes : l'adresse Manssuétude, puis le code reçu par mail (EB-006). */
export function LoginPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("");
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

  function onSubmitCode(code: string) {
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
        <EmailForm email={email} setEmail={setEmail} pending={requestCode.isPending} onSubmit={onSubmitEmail} />
      ) : (
        <CodeForm
          info={info}
          pending={login.isPending}
          onSubmit={onSubmitCode}
          onBack={() => {
            setStep("email");
            setError(null);
          }}
        />
      )}
      {error && <ErrorMessage text={error} />}
    </section>
  );
}
