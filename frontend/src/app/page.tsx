"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAppDispatch } from "@/store";
import { setAuth } from "@/store/slices/auth";

export default function Home() {
  const router = useRouter();
  const dispatch = useAppDispatch();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const username = String(form.get("username"));
    const password = String(form.get("password"));
    setLoading(true);
    setError("");

    try {
      const res = await fetch("/api/backend/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });

      if (res.ok) {
        const data = await res.json();
        dispatch(setAuth({ user: data.user, role: data.role }));
        router.push("/suche");
      } else {
        const errorData = await res.json().catch(() => ({}));
        setError(errorData.detail || "Anmeldung fehlgeschlagen");
      }
    } catch (err) {
      setError("Netzwerkfehler. Bitte versuchen Sie es erneut.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-base-200" suppressHydrationWarning>
      <div className="w-full max-w-md">
        <div className="text-center mb-6">
          <h1 className="text-3xl font-bold text-base-content">Anmeldung</h1>
          <p className="text-base-content opacity-70">Bitte melden Sie sich mit Ihrem Konto an.</p>
        </div>

        <form className="card bg-base-100 shadow-xl p-6 space-y-4" onSubmit={onSubmit} suppressHydrationWarning>
          <div className="form-control">
            <label className="label">
              <span className="label-text text-base-content">Benutzername</span>
            </label>
            <input
              className="input input-bordered bg-base-100 text-base-content"
              name="username"
              required
              placeholder="z.B. testuser"
            />
          </div>
          <div className="form-control">
            <label className="label">
              <span className="label-text text-base-content">Passwort</span>
            </label>
            <input
              type="password"
              className="input input-bordered bg-base-100 text-base-content"
              name="password"
              required
              placeholder="Beliebiges Passwort"
            />
          </div>
          {error && (
            <div className="alert alert-error">
              <span>{error}</span>
            </div>
          )}
          <button className="btn btn-primary w-full" type="submit" disabled={loading}>
            {loading ? "Wird angemeldet…" : "Anmelden"}
          </button>
        </form>

        <div className="text-center mt-4 text-sm text-base-content opacity-60">
          <p>Demo-Benutzer: testuser, admin, developer</p>
          <p>Passwort: beliebig</p>
        </div>
      </div>
    </div>
  );
}
