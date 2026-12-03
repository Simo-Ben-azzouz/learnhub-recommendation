"use client";

import { useRouter } from "next/navigation";
import * as React from "react";
import { apiFetch, ApiRequestError } from "@/lib/api";
import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";

type Overview = {
  users: number; learners: number; admins: number; onboarded_users: number; cold_users: number;
  categories: number; courses: number; lessons: number; enrollments: number; completions: number;
  ratings: number; interactions: number;
};
type Algo = { name: string; label: string; description: string; family: string; requires_ratings: boolean };
type EvalResult = {
  algo: string; n_users: number; precision_at_5: number; recall_at_5: number; ndcg_at_5: number;
  precision_at_10: number; recall_at_10: number; ndcg_at_10: number; map_at_10: number;
  coverage_at_10: number; diversity_at_10: number; rmse: number | null; mae: number | null;
};
type TrainingRun = { id: number; status: string; model_version: string; created_at: string; finished_at: string | null; error: string | null; metrics: Record<string, unknown> | null };

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-border bg-surface p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value.toLocaleString("fr-FR")}</p>
    </div>
  );
}

function fmt(n: number | null | undefined, digits = 4) {
  return n == null ? "—" : n.toFixed(digits);
}

export default function AdminPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [overview, setOverview] = React.useState<Overview | null>(null);
  const [algos, setAlgos] = React.useState<{ algorithms: Algo[]; active_model_version: string | null } | null>(null);
  const [evaluation, setEvaluation] = React.useState<{ results: EvalResult[]; split: Record<string, unknown> } | null>(null);
  const [runs, setRuns] = React.useState<TrainingRun[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [polling, setPolling] = React.useState<number | null>(null);

  const load = React.useCallback(async () => {
    const [o, a, r] = await Promise.all([
      apiFetch<Overview>("/admin/overview"),
      apiFetch<{ algorithms: Algo[]; active_model_version: string | null }>("/admin/algorithms"),
      apiFetch<TrainingRun[]>("/admin/training-runs?limit=8"),
    ]);
    setOverview(o); setAlgos(a); setRuns(r);
    try {
      setEvaluation(await apiFetch<{ results: EvalResult[]; split: Record<string, unknown> }>("/admin/evaluation"));
    } catch {
      setEvaluation(null);
    }
  }, []);

  React.useEffect(() => {
    if (!authLoading && (!user || user.role !== "admin")) router.replace("/connexion");
  }, [authLoading, user, router]);

  React.useEffect(() => {
    if (!user || user.role !== "admin") return;
    load().catch((e) => setError(e instanceof ApiRequestError ? e.message : "Chargement impossible."));
  }, [user, load]);

  React.useEffect(() => {
    if (polling == null) return;
    const timer = setInterval(async () => {
      try {
        const run = await apiFetch<TrainingRun>(`/admin/training-runs/${polling}`);
        setRuns((prev) => [run, ...prev.filter((x) => x.id !== run.id)].slice(0, 8));
        if (run.status === "succeeded" || run.status === "failed") {
          setPolling(null);
          setNotice(run.status === "succeeded" ? `Réentraînement terminé (${run.model_version}).` : `Réentraînement échoué : ${run.error ?? "erreur"}.`);
          void load();
        }
      } catch { /* keep polling */ }
    }, 2500);
    return () => clearInterval(timer);
  }, [polling, load]);

  async function retrain() {
    setError(null); setNotice(null);
    try {
      const accepted = await apiFetch<{ run_id: number; model_version: string }>("/admin/models/retrain", { method: "POST" });
      setNotice(`Réentraînement lancé (run ${accepted.run_id}).`);
      setPolling(accepted.run_id);
    } catch (e) {
      setError(e instanceof ApiRequestError ? e.message : "Impossible de lancer le réentraînement.");
    }
  }

  if (authLoading || !user || user.role !== "admin") return <main className="mx-auto max-w-6xl px-4 py-8"><Skeleton className="h-40 w-full" /></main>;

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Administration</h1>
          <p className="mt-1 text-sm text-muted-foreground">Statistiques, comparaison des algorithmes et gestion des modèles.</p>
        </div>
        <Button onClick={() => void retrain()} disabled={polling != null}>
          {polling != null ? "Réentraînement en cours…" : "Réentraîner les modèles"}
        </Button>
      </header>

      {notice ? <p className="mt-4 rounded-md bg-accent px-3 py-2 text-sm text-accent-foreground" role="status">{notice}</p> : null}
      {error ? <p className="mt-4 text-sm text-danger" role="alert">{error}</p> : null}

      {overview ? (
        <section className="mt-8" aria-labelledby="stats-title">
          <h2 id="stats-title" className="text-lg font-semibold">Vue d&apos;ensemble</h2>
          <div className="mt-4 grid gap-3 grid-cols-2 md:grid-cols-4">
            <Stat label="Utilisateurs" value={overview.users} /><Stat label="Cours" value={overview.courses} />
            <Stat label="Interactions" value={overview.interactions} /><Stat label="Inscriptions" value={overview.enrollments} />
            <Stat label="Notes" value={overview.ratings} /><Stat label="Complétions" value={overview.completions} />
            <Stat label="Onboardés" value={overview.onboarded_users} /><Stat label="Cold-start" value={overview.cold_users} />
          </div>
        </section>
      ) : <Skeleton className="mt-8 h-32 w-full" />}

      <section className="mt-10" aria-labelledby="eval-title">
        <h2 id="eval-title" className="text-lg font-semibold">Comparaison des algorithmes (évaluation réelle)</h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Source : <code>evaluation_results/evaluation.json</code>. Modèle actif : <code>{algos?.active_model_version ?? "—"}</code>.
        </p>
        {evaluation ? (
          <div className="mt-4 overflow-x-auto rounded-lg border border-border bg-surface">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-border bg-muted/50 text-xs uppercase tracking-wide text-muted-foreground">
                <tr>
                  <th className="px-3 py-2">Algo</th><th className="px-3 py-2">Users</th><th className="px-3 py-2">P@10</th>
                  <th className="px-3 py-2">R@10</th><th className="px-3 py-2">NDCG@10</th><th className="px-3 py-2">MAP@10</th>
                  <th className="px-3 py-2">Cov@10</th><th className="px-3 py-2">Div@10</th><th className="px-3 py-2">RMSE</th><th className="px-3 py-2">MAE</th>
                </tr>
              </thead>
              <tbody>
                {evaluation.results.map((r) => (
                  <tr key={r.algo} className="border-b border-border last:border-0">
                    <td className="px-3 py-2 font-medium">{r.algo}</td>
                    <td className="px-3 py-2 tabular-nums">{r.n_users}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.precision_at_10)}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.recall_at_10)}</td>
                    <td className="px-3 py-2 tabular-nums font-medium">{fmt(r.ndcg_at_10)}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.map_at_10)}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.coverage_at_10)}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.diversity_at_10)}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.rmse)}</td>
                    <td className="px-3 py-2 tabular-nums">{fmt(r.mae)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="mt-4"><EmptyState title="Rapport d'évaluation absent" description="Exécutez `python scripts/evaluate.py --copy-to ../EVALUATION.md` dans backend/ pour générer la comparaison." /></div>
        )}
      </section>

      <section className="mt-10" aria-labelledby="algos-title">
        <h2 id="algos-title" className="text-lg font-semibold">Algorithmes</h2>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {algos?.algorithms.map((a) => (
            <Card key={a.name}>
              <CardHeader className="pb-3">
                <div className="flex items-center gap-2"><CardTitle className="text-base">{a.label}</CardTitle><Badge variant="accent">{a.family}</Badge></div>
                <CardDescription>{a.description}</CardDescription>
              </CardHeader>
            </Card>
          ))}
        </div>
      </section>

      <section className="mt-10 mb-8" aria-labelledby="runs-title">
        <h2 id="runs-title" className="text-lg font-semibold">Runs d&apos;entraînement</h2>
        {runs.length ? (
          <div className="mt-4 grid gap-2">
            {runs.map((run) => (
              <div key={run.id} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-border bg-surface px-4 py-3 text-sm">
                <div><span className="font-medium">{run.model_version}</span> <span className="text-muted-foreground">· run {run.id}</span></div>
                <Badge variant={run.status === "succeeded" ? "success" : run.status === "failed" ? "danger" : "warning"}>{run.status}</Badge>
              </div>
            ))}
          </div>
        ) : <p className="mt-4 text-sm text-muted-foreground">Aucun run.</p>}
      </section>
    </main>
  );
}
