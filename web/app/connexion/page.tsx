"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { useAuth } from "@/components/auth-provider";
import { ApiRequestError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function LoginPage() {
  const router = useRouter();
  const { login, user } = useAuth();
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState(false);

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
              <Input id="email" name="email" type="email" autoComplete="email" required defaultValue="simo@learnhub.dev" />
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="password" className="text-sm font-medium">Mot de passe</label>
              <Input id="password" name="password" type="password" autoComplete="current-password" required defaultValue="Learner123!" />
            </div>
            {error ? <p className="text-sm text-danger" role="alert">{error}</p> : null}
            <Button type="submit" disabled={pending} className="w-full">
              {pending ? "Connexion…" : "Se connecter"}
            </Button>
          </form>
          <p className="mt-4 text-sm text-muted-foreground">
            Pas encore de compte ? <Link href="/inscription" className="font-medium text-primary hover:underline">Créer un compte</Link>
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
