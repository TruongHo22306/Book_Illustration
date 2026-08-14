import { FormEvent, useState } from "react";

interface IdentityFormProps {
  onContinue: (name: string, email: string) => Promise<void>;
}

export function IdentityForm({ onContinue }: IdentityFormProps) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) {
      return;
    }

    const trimmedName = name.trim();
    const trimmedEmail = email.trim();
    if (!trimmedName) {
      setError("Name is required.");
      return;
    }
    if (!isValidEmail(trimmedEmail)) {
      setError("Enter a valid email address.");
      return;
    }

    setError(null);
    setSubmitting(true);
    try {
      await onContinue(trimmedName, trimmedEmail);
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : "Could not continue with that identity."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="identity-panel" aria-labelledby="identity-title">
      <div className="identity-copy">
        <p className="eyebrow">Local workspace</p>
        <h1 id="identity-title">Book Illustration Studio</h1>
        <p>Continue with your name and email to resume your books.</p>
      </div>

      <form className="form-stack" onSubmit={handleSubmit}>
        <label className="field">
          <span>Name</span>
          <input
            name="name"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
              setError(null);
            }}
            required
            autoComplete="name"
            disabled={submitting}
          />
        </label>

        <label className="field">
          <span>Email</span>
          <input
            name="email"
            type="email"
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
              setError(null);
            }}
            required
            autoComplete="email"
            disabled={submitting}
          />
        </label>

        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}

        <button className="primary-button" type="submit" disabled={submitting}>
          {submitting ? "Continuing..." : "Continue"}
        </button>
      </form>
    </section>
  );
}

function isValidEmail(email: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}
