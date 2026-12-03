"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { useAuth } from "@/components/auth-provider";
import { ApiRequestError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export default function RegisterPage() {
  const router = useRouter();
  const { register, user } = useAuth();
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
      await register(
        String(form.get("email") ?? ""),
        String(form.get("password") ?? ""),
        String(form.get("full_name") ?? ""),
      );
      router.push("/catalogue");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Inscription impossible.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-4 py-12 sm:px-6">
      <Card>
        <CardHeader>
          <CardTitle>Créer un compte</CardTitle>
          <CardDescription>Un compte apprenant pour suivre vos cours et recevoir des recommandations.</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="grid gap-4" onSubmit={onSubmit}>
            <div className="grid gap-1.5">
              <label htmlFor="full_name" className="text-sm font-medium">Nom complet</label>
              <Input id="full_name" name="full_name" autoComplete="name" required minLength={2} />
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="email" className="text-sm font-medium">Adresse e-mail</label>
              <Input id="email" name="email" type="email" autoComplete="email" required />
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="password" className="text-sm font-medium">Mot de passe</label>
              <Input id="password" name="password" type="password" autoComplete="new-password" required minLength={8} />
              <p className="text-xs text-muted-foreground">Au moins 8 caractères, avec une lettre et un chiffre.</p>
            </div>
            {error ? <p className="text-sm text-danger" role="alert">{error}</p> : null}
            <Button type="submit" disabled={pending} className="w-full">
              {pending ? "Création…" : "Créer mon compte"}
            </Button>
          </form>
          <p className="mt-4 text-sm text-muted-foreground">
            Déjà inscrit ? <Link href="/connexion" className="font-medium text-primary hover:underline">Se connecter</Link>
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
