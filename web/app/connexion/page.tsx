"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { useAuth } from "@/components/auth-provider";
import { ApiRequestError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const DEMO_ACCOUNTS = [
  { role: "Administrateur", email: "admin@learnhub.dev", password: "Admin123!" },
  { role: "Apprenant actif", email: "simo@learnhub.dev", password: "Learner123!" },
  { role: "Apprenant cold-start", email: "cold@learnhub.dev", password: "Learner123!" },
] as const;

export default function LoginPage() {
  const router = useRouter();
  const { login, user } = useAuth();
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);
  const [email, setEmail] = React.useState("simo@learnhub.dev");
  const [password, setPassword] = React.useState("Learner123!");

  React.useEffect(() => {
    if (user) router.replace("/tableau-de-bord");
  }, [user, router]);

  async function onSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setPending(true);
    const form = new FormData(event.currentTarget);
    try {
      await login(String(form.get("email") ?? ""), String(form.get("password") ?? ""));
      router.push("/tableau-de-bord");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Connexion impossible.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-12 sm:px-6">
      <Card>
        <CardHeader>
          <CardTitle>Connexion</CardTitle>
          <CardDescription>Accédez à votre catalogue, votre progression et vos recommandations.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid gap-4" onSubmit={onSubmit}>
            <div className="grid gap-1.5">
              <label htmlFor="email" className="text-sm font-medium">Adresse e-mail</label>
              <Input id="email" name="email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="password" className="text-sm font-medium">Mot de passe</label>
              <Input id="password" name="password" type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
            </div>
            {error ? <p className="text-sm text-danger" role="alert">{error}</p> : null}
            <Button type="submit" disabled={pending} className="w-full">
              {pending ? "Connexion…" : "Se connecter"}
            </Button>
          </form>
          <div className="mt-5 rounded-lg border border-border bg-surface p-3">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Comptes de démonstration</p>
            <ul className="mt-2 grid gap-2">
              {DEMO_ACCOUNTS.map((account) => (
                <li key={account.email} className="grid gap-1">
                  <span className="text-xs text-muted-foreground">{account.role}</span>
                  <button
                    type="button"
                    onClick={() => {
                      setEmail(account.email);
                      setPassword(account.password);
                    }}
                    title={`Préremplir avec le compte ${account.role}`}
                    className="w-full rounded-md border border-border px-2 py-1 text-left font-mono text-[11px] text-foreground hover:bg-muted"
                  >
                    {account.email} · {account.password}
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-muted-foreground">Cliquez sur un compte pour préremplir le formulaire.</p>
          </div>
          <p className="mt-4 text-sm text-muted-foreground">
            Pas encore de compte ? <Link href="/inscription" className="font-medium text-primary hover:underline">Créer un compte</Link>
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
