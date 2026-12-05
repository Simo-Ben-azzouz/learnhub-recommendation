"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ApiRequestError, apiFetch, coverUrl } from "@/lib/api";
import type { RecommendedItem } from "@/lib/types";
import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

type Overview = {
  users: number;
  learners: number;
  admins: number;
  onboarded_users: number;
  cold_users: number;
  categories: number;
  courses: number;
  lessons: number;
  enrollments: number;
  completions: number;
  ratings: number;
  interactions: number;
};

type Algo = {
  name: string;
  label: string;
  description: string;
  family: string;
  requires_ratings: boolean;
  baseline: boolean;
  formula: string;
  steps: string[];
  complexity: string;
  limits: string;
  params: Record<string, unknown>;
};

type AlgorithmsPayload = {
  algorithms: Algo[];
  hybrid_weights: Record<string, number>;
  active_model_version: string | null;
};

type EvalResult = {
  algo: string;
  n_users: number;
  precision_at_5: number;
  recall_at_5: number;
  ndcg_at_5: number;
  precision_at_10: number;
  recall_at_10: number;
  ndcg_at_10: number;
  map_at_10: number;
  coverage_at_10: number;
  diversity_at_10: number;
  rmse: number | null;
  mae: number | null;
  rating_test_count: number;
};

type EvaluationPayload = {
  generated_at: string;
  dataset_fingerprint: string;
  split: Record<string, string | number>;
  results: EvalResult[];
  notes: string[];
};

type TrainingRun = {
  id: number;
  status: string;
  model_version: string;
  created_at: string;
  finished_at: string | null;
  error: string | null;
  metrics: Record<string, unknown> | null;
};

type AdminUser = {
  id: number;
  full_name: string;
  email: string;
  role: string;
  onboarded: boolean;
  interactions: number;
};

type TestResponse = {
  algo: string;
  label: string;
  model_version: string;
  user_id: number;
  personalized: boolean;
  duration_ms: number;
  weights: Record<string, number> | null;
  items: RecommendedItem[];
};

const TABS = [
  { id: "comparaison", label: "Comparaison" },
  { id: "laboratoire", label: "Laboratoire" },
  { id: "entrainements", label: "Entraînements" },
] as const;

type TabId = (typeof TABS)[number]["id"];

const METRICS: { key: keyof EvalResult; label: string }[] = [
  { key: "ndcg_at_10", label: "NDCG@10" },
  { key: "precision_at_10", label: "P@10" },
  { key: "recall_at_10", label: "R@10" },
  { key: "map_at_10", label: "MAP@10" },
  { key: "coverage_at_10", label: "Cov@10" },
  { key: "diversity_at_10", label: "Div@10" },
];

function fmt(value: number | null | undefined, digits = 4) {
  return value == null ? "—" : value.toFixed(digits);
}

function formatDate(value: string | null) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("fr-FR", { dateStyle: "short", timeStyle: "short" }).format(
    new Date(value),
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-border bg-surface p-4">
      <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value.toLocaleString("fr-FR")}</p>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const variant =
    status === "succeeded" ? "success" : status === "failed" ? "danger" : "warning";
  const label =
    status === "succeeded"
      ? "Réussi"
      : status === "failed"
        ? "Échoué"
        : status === "running"
          ? "En cours"
          : "En attente";
  return <Badge variant={variant}>{label}</Badge>;
}

function ComparisonTable({ results, algos }: { results: EvalResult[]; algos: Algo[] }) {
  const labels = React.useMemo(
    () => Object.fromEntries(algos.map((algo) => [algo.name, algo.label])),
    [algos],
  );
  const best = React.useMemo(() => {
    const maxima: Partial<Record<keyof EvalResult, number>> = {};
    for (const metric of METRICS) {
      const values = results
        .map((result) => result[metric.key])
        .filter((value): value is number => typeof value === "number");
      if (values.length) maxima[metric.key] = Math.max(...values);
    }
    const bestRmse = results
      .map((result) => result.rmse)
      .filter((value): value is number => value != null);
    if (bestRmse.length) maxima.rmse = Math.min(...bestRmse);
    const bestMae = results
      .map((result) => result.mae)
      .filter((value): value is number => value != null);
    if (bestMae.length) maxima.mae = Math.min(...bestMae);
    return maxima;
  }, [results]);

  const cell = (result: EvalResult, key: keyof EvalResult) => (
    <td
      className={cn(
        "px-3 py-2 tabular-nums",
        best[key] != null && result[key] === best[key] ? "font-semibold text-primary" : "",
      )}
    >
      {fmt(result[key] as number | null)}
    </td>
  );

  return (
    <div className="mt-4 overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="min-w-[1000px] w-full text-left text-sm">
        <caption className="sr-only">
          Comparaison des algorithmes sur les métriques d&apos;évaluation hors ligne.
        </caption>
        <thead className="border-b border-border bg-muted/50 text-xs uppercase tracking-wide text-muted-foreground">
          <tr>
            <th scope="col" className="px-3 py-2">Algorithme</th>
            <th scope="col" className="px-3 py-2">Users</th>
            {METRICS.map((metric) => (
              <th key={metric.key} scope="col" className="px-3 py-2">{metric.label}</th>
            ))}
            <th scope="col" className="px-3 py-2">RMSE</th>
            <th scope="col" className="px-3 py-2">MAE</th>
          </tr>
        </thead>
        <tbody>
          {results.map((result) => (
            <tr key={result.algo} className="border-b border-border last:border-0">
              <th scope="row" className="px-3 py-2 font-medium">
                <span className="flex items-center gap-2">
                  {labels[result.algo] ?? result.algo}
                  {algos.find((algo) => algo.name === result.algo)?.baseline ? (
                    <Badge variant="default">référence</Badge>
                  ) : null}
                </span>
              </th>
              <td className="px-3 py-2 tabular-nums">{result.n_users}</td>
              {METRICS.map((metric) => (
                <React.Fragment key={metric.key}>{cell(result, metric.key)}</React.Fragment>
              ))}
              {cell(result, "rmse")}
              {cell(result, "mae")}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MetricChart({
  data,
  dataKey,
  title,
  description,
}: {
  data: { name: string; value: number; baseline: boolean }[];
  dataKey: string;
  title: string;
  description: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="pt-4">
        <div className="h-64" role="img" aria-label={`${title} par algorithme`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} layout="vertical" margin={{ top: 0, right: 16, bottom: 0, left: 8 }}>
              <CartesianGrid stroke="var(--border)" horizontal={false} />
              <XAxis type="number" tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} />
              <YAxis
                type="category"
                dataKey="name"
                width={110}
                tick={{ fill: "var(--muted-foreground)", fontSize: 11 }}
              />
              <Tooltip
                cursor={{ fill: "var(--muted)" }}
                contentStyle={{
                  background: "var(--surface)",
                  border: "1px solid var(--border)",
                  borderRadius: 8,
                  color: "var(--foreground)",
                  fontSize: 12,
                }}
                formatter={(value) => [Number(value).toFixed(4), title]}
              />
              <Bar dataKey={dataKey} radius={[0, 4, 4, 0]} isAnimationActive={false}>
                {data.map((entry) => (
                  <Cell
                    key={entry.name}
                    fill={entry.baseline ? "var(--muted-foreground)" : "var(--primary)"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

function AlgorithmDetail({
  algo,
  weights,
  onWeightsChange,
  onSource,
  source,
  sourceLoading,
}: {
  algo: Algo;
  weights: Record<string, number>;
  onWeightsChange: (name: string, value: number) => void;
  onSource: () => void;
  source: string | null;
  sourceLoading: boolean;
}) {
  return (
    <Card className="h-fit">
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle>{algo.label}</CardTitle>
          <Badge variant="accent">{algo.family}</Badge>
          {algo.baseline ? <Badge>baseline</Badge> : null}
          {algo.requires_ratings ? <Badge variant="warning">notes requises</Badge> : null}
        </div>
        <CardDescription>{algo.description}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 pt-4 text-sm">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Formule</h3>
          <code className="mt-1 block overflow-x-auto rounded-md bg-muted px-3 py-2 text-xs">
            {algo.formula}
          </code>
        </div>
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Étapes</h3>
          <ol className="mt-1 list-decimal space-y-1 pl-5 text-muted-foreground">
            {algo.steps.map((step) => <li key={step}>{step}</li>)}
          </ol>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Complexité</h3>
            <p className="mt-1 text-muted-foreground">{algo.complexity}</p>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Paramètres</h3>
            <p className="mt-1 break-words text-muted-foreground">
              {Object.keys(algo.params).length
                ? Object.entries(algo.params).map(([key, value]) => `${key}=${String(value)}`).join(", ")
                : "aucun"}
            </p>
          </div>
        </div>
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Limites</h3>
          <p className="mt-1 text-muted-foreground">{algo.limits}</p>
        </div>
        {algo.name === "hybrid" ? (
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
              Poids du test ({Object.values(weights).reduce((sum, value) => sum + value, 0).toFixed(2)})
            </h3>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {Object.entries(weights).map(([name, value]) => (
                <label key={name} className="flex items-center justify-between gap-2 text-xs">
                  <span className="text-muted-foreground">{name}</span>
                  <Input
                    type="number"
                    min={0}
                    max={1}
                    step={0.05}
                    value={value}
                    onChange={(event) => onWeightsChange(name, Number(event.target.value))}
                    className="h-8 w-20 text-right"
                  />
                </label>
              ))}
            </div>
          </div>
        ) : null}
        <div>
          <Button variant="secondary" size="sm" onClick={onSource} disabled={sourceLoading}>
            {sourceLoading ? "Chargement…" : "Voir le code source"}
          </Button>
          {source ? (
            <pre className="mt-2 max-h-72 overflow-auto rounded-md bg-muted p-3 text-[11px] leading-relaxed">
              <code>{source}</code>
            </pre>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}

function LabResults({ result }: { result: TestResponse }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle className="text-base">Résultat — {result.label}</CardTitle>
          <Badge variant="accent">{result.model_version}</Badge>
          <Badge variant={result.personalized ? "success" : "warning"}>
            {result.personalized ? "profil personnalisé" : "cold-start"}
          </Badge>
          <Badge>{result.duration_ms.toFixed(2)} ms</Badge>
        </div>
        <CardDescription>
          Utilisateur #{result.user_id} · classement calculé sans cache pour ce test.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 pt-4">
        {result.items.length ? (
          <ol className="space-y-2">
            {result.items.map((item, index) => (
              <li
                key={item.course.id}
                className="flex gap-3 rounded-md border border-border bg-surface-raised p-3"
              >
                <span className="mt-0.5 w-5 shrink-0 text-xs font-semibold text-muted-foreground tabular-nums">
                  {index + 1}
                </span>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={coverUrl(item.course.cover_url)}
                  alt=""
                  className="h-12 w-16 shrink-0 rounded object-cover"
                />
                <div className="min-w-0 flex-1">
                  <Link
                    href={`/cours/${item.course.slug}`}
                    className="line-clamp-1 font-medium hover:underline"
                  >
                    {item.course.title}
                  </Link>
                  <p className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">{item.reason}</p>
                  <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                    <span>{item.course.category.name}</span>
                    <span>·</span>
                    <span className="tabular-nums">score {item.score.toFixed(4)}</span>
                    <Badge variant="default">{item.reason_code}</Badge>
                  </div>
                </div>
              </li>
            ))}
          </ol>
        ) : (
          <p className="text-sm text-muted-foreground">Aucun cours à proposer pour ce profil.</p>
        )}
      </CardContent>
    </Card>
  );
}

export default function AdminPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [tab, setTab] = React.useState<TabId>("comparaison");
  const [overview, setOverview] = React.useState<Overview | null>(null);
  const [algos, setAlgos] = React.useState<AlgorithmsPayload | null>(null);
  const [evaluation, setEvaluation] = React.useState<EvaluationPayload | null>(null);
  const [runs, setRuns] = React.useState<TrainingRun[]>([]);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const [polling, setPolling] = React.useState<number | null>(null);

  const [selectedAlgo, setSelectedAlgo] = React.useState("hybrid");
  const [users, setUsers] = React.useState<AdminUser[]>([]);
  const [userQuery, setUserQuery] = React.useState("");
  const [userId, setUserId] = React.useState<number | "">("");
  const [limit, setLimit] = React.useState(10);
  const [weights, setWeights] = React.useState<Record<string, number>>({});
  const [testResult, setTestResult] = React.useState<TestResponse | null>(null);
  const [testing, setTesting] = React.useState(false);
  const [testError, setTestError] = React.useState<string | null>(null);
  const [source, setSource] = React.useState<{ algo: string; text: string } | null>(null);
  const [sourceLoading, setSourceLoading] = React.useState(false);

  const load = React.useCallback(async () => {
    const [o, a, r] = await Promise.all([
      apiFetch<Overview>("/admin/overview"),
      apiFetch<AlgorithmsPayload>("/admin/algorithms"),
      apiFetch<TrainingRun[]>("/admin/training-runs?limit=8"),
    ]);
    setOverview(o);
    setAlgos(a);
    setRuns(r);
    setWeights((current) => (Object.keys(current).length ? current : { ...a.hybrid_weights }));
    try {
      setEvaluation(await apiFetch<EvaluationPayload>("/admin/evaluation"));
    } catch {
      setEvaluation(null);
    }
  }, []);

  React.useEffect(() => {
    if (!authLoading && (!user || user.role !== "admin")) router.replace("/connexion");
  }, [authLoading, user, router]);

  React.useEffect(() => {
    if (!user || user.role !== "admin") return;
    // `load` est asynchrone : les setState surviennent après les awaits, donc
    // pas de rendu en cascade. La règle ne modélise pas cette frontière async.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load().catch((cause) =>
      setError(cause instanceof ApiRequestError ? cause.message : "Chargement impossible."),
    );
  }, [user, load]);

  React.useEffect(() => {
    if (!user || user.role !== "admin") return;
    apiFetch<AdminUser[]>("/admin/users?limit=20")
      .then((rows) => {
        setUsers(rows);
        const preferred = rows.find((row) => row.role === "learner" && row.interactions > 0);
        setUserId(preferred?.id ?? rows[0]?.id ?? "");
      })
      .catch(() => undefined);
  }, [user]);

  React.useEffect(() => {
    if (polling == null) return;
    const timer = setInterval(async () => {
      try {
        const run = await apiFetch<TrainingRun>(`/admin/training-runs/${polling}`);
        setRuns((previous) => [run, ...previous.filter((item) => item.id !== run.id)].slice(0, 8));
        if (run.status === "succeeded" || run.status === "failed") {
          setPolling(null);
          setNotice(
            run.status === "succeeded"
              ? `Réentraînement terminé (${run.model_version}).`
              : `Réentraînement échoué : ${run.error ?? "erreur"}.`,
          );
          void load();
        }
      } catch {
        /* le polling continue jusqu'à la fin du run */
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [polling, load]);

  async function retrain() {
    setError(null);
    setNotice(null);
    try {
      const accepted = await apiFetch<{ run_id: number; model_version: string }>(
        "/admin/models/retrain",
        { method: "POST" },
      );
      setNotice(`Réentraînement lancé (run ${accepted.run_id}).`);
      setPolling(accepted.run_id);
    } catch (cause) {
      setError(
        cause instanceof ApiRequestError ? cause.message : "Impossible de lancer le réentraînement.",
      );
    }
  }

  async function searchUsers() {
    try {
      const rows = await apiFetch<AdminUser[]>(
        `/admin/users?limit=20&q=${encodeURIComponent(userQuery)}`,
      );
      setUsers(rows);
      if (rows.length && !rows.some((row) => row.id === userId)) setUserId(rows[0].id);
    } catch {
      setTestError("Recherche d'utilisateurs impossible.");
    }
  }

  async function loadSource(algo: string) {
    if (source?.algo === algo) {
      setSource(null);
      return;
    }
    setSourceLoading(true);
    setTestError(null);
    try {
      const payload = await apiFetch<{ source: string }>(`/admin/algorithms/${algo}/source`);
      setSource({ algo, text: payload.source });
    } catch (cause) {
      setTestError(
        cause instanceof ApiRequestError ? cause.message : "Code source indisponible.",
      );
    } finally {
      setSourceLoading(false);
    }
  }

  async function runTest() {
    setTesting(true);
    setTestError(null);
    setTestResult(null);
    const total = Object.values(weights).reduce((sum, value) => sum + value, 0);
    if (selectedAlgo === "hybrid" && Math.abs(total - 1) > 0.001) {
      setTestError("Les poids de l'hybride doivent sommer à 1.00.");
      setTesting(false);
      return;
    }
    try {
      const payload = await apiFetch<TestResponse>(`/admin/algorithms/${selectedAlgo}/test`, {
        method: "POST",
        json: {
          user_id: userId === "" ? undefined : userId,
          limit,
          ...(selectedAlgo === "hybrid" ? { hybrid_weights: weights } : {}),
        },
      });
      setTestResult(payload);
    } catch (cause) {
      setTestError(cause instanceof ApiRequestError ? cause.message : "Test impossible.");
    } finally {
      setTesting(false);
    }
  }

  if (authLoading || !user || user.role !== "admin") {
    return (
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Skeleton className="h-40 w-full" />
      </main>
    );
  }

  const selected = algos?.algorithms.find((algo) => algo.name === selectedAlgo) ?? null;
  const chartData = (evaluation?.results ?? []).map((result) => ({
    name: algos?.algorithms.find((algo) => algo.name === result.algo)?.label ?? result.algo,
    value: result.ndcg_at_10,
    baseline: algos?.algorithms.find((algo) => algo.name === result.algo)?.baseline ?? false,
  }));
  const coverageData = (evaluation?.results ?? []).map((result) => ({
    name: algos?.algorithms.find((algo) => algo.name === result.algo)?.label ?? result.algo,
    value: result.coverage_at_10,
    baseline: algos?.algorithms.find((algo) => algo.name === result.algo)?.baseline ?? false,
  }));

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Administration</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Comparez, testez et gérez les six algorithmes de recommandation et la baseline de popularité.
          </p>
        </div>
        <Button onClick={() => void retrain()} disabled={polling != null}>
          {polling != null ? "Réentraînement en cours…" : "Réentraîner les modèles"}
        </Button>
      </header>

      {notice ? (
        <p className="mt-4 rounded-md bg-accent px-3 py-2 text-sm text-accent-foreground" role="status">
          {notice}
        </p>
      ) : null}
      {error ? <p className="mt-4 text-sm text-danger" role="alert">{error}</p> : null}

      {overview ? (
        <section className="mt-8" aria-labelledby="stats-title">
          <h2 id="stats-title" className="text-lg font-semibold">Vue d&apos;ensemble</h2>
          <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Utilisateurs" value={overview.users} />
            <Stat label="Cours" value={overview.courses} />
            <Stat label="Interactions" value={overview.interactions} />
            <Stat label="Inscriptions" value={overview.enrollments} />
            <Stat label="Notes" value={overview.ratings} />
            <Stat label="Complétions" value={overview.completions} />
            <Stat label="Onboardés" value={overview.onboarded_users} />
            <Stat label="Cold-start" value={overview.cold_users} />
          </div>
        </section>
      ) : (
        <Skeleton className="mt-8 h-32 w-full" />
      )}

      <div
        className="mt-8 flex gap-1 overflow-x-auto border-b border-border"
        role="tablist"
        aria-label="Sections d'administration"
      >
        {TABS.map((item) => (
          <button
            key={item.id}
            id={`tab-${item.id}`}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            aria-controls={`panel-${item.id}`}
            onClick={() => setTab(item.id)}
            className={cn(
              "whitespace-nowrap border-b-2 px-4 py-2 text-sm font-medium transition-colors",
              tab === item.id
                ? "border-primary text-foreground"
                : "border-transparent text-muted-foreground hover:text-foreground",
            )}
          >
            {item.label}
          </button>
        ))}
      </div>

      <div
        id={`panel-${tab}`}
        role="tabpanel"
        aria-labelledby={`tab-${tab}`}
        className="mt-6"
      >
        {tab === "comparaison" ? (
          <section aria-labelledby="eval-title">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <h2 id="eval-title" className="text-lg font-semibold">
                  Comparaison des algorithmes
                </h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Évaluation hors ligne réelle · modèle actif{" "}
                  <code>{algos?.active_model_version ?? "—"}</code> · empreinte{" "}
                  <code>{evaluation?.dataset_fingerprint ?? "—"}</code>
                </p>
              </div>
              {evaluation ? (
                <p className="text-xs text-muted-foreground">
                  Généré le {formatDate(evaluation.generated_at)}
                </p>
              ) : null}
            </div>

            {evaluation ? (
              <>
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  <MetricChart
                    data={chartData}
                    dataKey="value"
                    title="NDCG@10"
                    description="Qualité du classement : plus haut, mieux."
                  />
                  <MetricChart
                    data={coverageData}
                    dataKey="value"
                    title="Couverture@10"
                    description="Part du catalogue exposée : plus haut, plus divers."
                  />
                </div>
                <ComparisonTable results={evaluation.results} algos={algos?.algorithms ?? []} />
                <p className="mt-3 text-xs text-muted-foreground">
                  {String(evaluation.split.eligible_users ?? "—")} utilisateurs évalués ·{" "}
                  {String(evaluation.split.held_out_pairs ?? "—")} paires masquées ·{" "}
                  {String(evaluation.split.rating_test_rows ?? "—")} notes de test.
                </p>
              </>
            ) : (
              <div className="mt-4">
                <EmptyState
                  title="Rapport d'évaluation absent"
                  description="Exécutez `python scripts/evaluate.py --copy-to ../EVALUATION.md` dans backend/ pour générer la comparaison."
                />
              </div>
            )}
          </section>
        ) : null}

        {tab === "laboratoire" ? (
          <section aria-labelledby="lab-title" className="space-y-6">
            <div>
              <h2 id="lab-title" className="text-lg font-semibold">Laboratoire d&apos;algorithmes</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                Choisissez un algorithme, un apprenant et un nombre de résultats. Le test est
                calculé en direct, sans cache et sans modifier les données.
              </p>
            </div>

            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
              {algos?.algorithms.map((algo) => (
                <button
                  key={algo.name}
                  type="button"
                  onClick={() => {
                    setSelectedAlgo(algo.name);
                    setTestResult(null);
                    setTestError(null);
                    setSource(null);
                  }}
                  aria-pressed={selectedAlgo === algo.name}
                  className={cn(
                    "rounded-lg border p-4 text-left transition-colors",
                    selectedAlgo === algo.name
                      ? "border-primary bg-accent"
                      : "border-border bg-surface hover:bg-muted",
                  )}
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold">{algo.label}</span>
                    {algo.baseline ? <Badge>réf.</Badge> : null}
                  </span>
                  <span className="mt-1 block text-xs text-muted-foreground">{algo.family}</span>
                </button>
              ))}
            </div>

            <div className="grid gap-4 lg:grid-cols-[1.05fr_0.95fr]">
              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Lancer un test</CardTitle>
                  <CardDescription>
                    Les résultats affichent le score, la raison et la version du modèle utilisés.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4 pt-4">
                  <div className="grid gap-3 sm:grid-cols-[1fr_auto]">
                    <label className="space-y-1 text-sm">
                      <span className="font-medium">Rechercher un apprenant</span>
                      <div className="flex gap-2">
                        <Input
                          value={userQuery}
                          onChange={(event) => setUserQuery(event.target.value)}
                          onKeyDown={(event) => {
                            if (event.key === "Enter") {
                              event.preventDefault();
                              void searchUsers();
                            }
                          }}
                          placeholder="Nom ou email"
                        />
                        <Button variant="secondary" onClick={() => void searchUsers()}>
                          Chercher
                        </Button>
                      </div>
                    </label>
                  </div>

                  <label className="block space-y-1 text-sm">
                    <span className="font-medium">Apprenant</span>
                    <Select
                      value={userId}
                      onChange={(event) =>
                        setUserId(event.target.value === "" ? "" : Number(event.target.value))
                      }
                    >
                      {users.length ? null : <option value="">Aucun utilisateur</option>}
                      {users.map((row) => (
                        <option key={row.id} value={row.id}>
                          {row.full_name} — {row.email} ({row.interactions} interactions)
                        </option>
                      ))}
                    </Select>
                  </label>

                  <label className="block space-y-1 text-sm">
                    <span className="flex items-center justify-between font-medium">
                      Nombre de résultats
                      <span className="tabular-nums text-muted-foreground">{limit}</span>
                    </span>
                    <input
                      type="range"
                      min={1}
                      max={20}
                      value={limit}
                      onChange={(event) => setLimit(Number(event.target.value))}
                      className="w-full accent-[var(--primary)]"
                      aria-label="Nombre de résultats"
                    />
                  </label>

                  <div className="flex flex-wrap items-center gap-3">
                    <Button onClick={() => void runTest()} disabled={testing || userId === ""}>
                      {testing ? "Calcul en cours…" : "Tester cet algorithme"}
                    </Button>
                    <span className="text-xs text-muted-foreground">
                      Algorithme sélectionné : <strong>{selected?.label ?? "—"}</strong>
                    </span>
                  </div>

                  {testError ? (
                    <p className="text-sm text-danger" role="alert">{testError}</p>
                  ) : null}
                </CardContent>
              </Card>

              {selected ? (
                <AlgorithmDetail
                  algo={selected}
                  weights={weights}
                  onWeightsChange={(name, value) =>
                    setWeights((current) => ({ ...current, [name]: value }))
                  }
                  onSource={() => void loadSource(selected.name)}
                  source={source?.algo === selected.name ? source.text : null}
                  sourceLoading={sourceLoading}
                />
              ) : (
                <Skeleton className="h-72 w-full" />
              )}
            </div>

            {testResult ? <LabResults result={testResult} /> : null}
          </section>
        ) : null}

        {tab === "entrainements" ? (
          <section aria-labelledby="runs-title">
            <h2 id="runs-title" className="text-lg font-semibold">Runs d&apos;entraînement</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Chaque run produit un artefact versionné et purge le cache de recommandations.
            </p>
            {runs.length ? (
              <div className="mt-4 overflow-x-auto rounded-lg border border-border bg-surface">
                <table className="min-w-[720px] w-full text-left text-sm">
                  <thead className="border-b border-border bg-muted/50 text-xs uppercase tracking-wide text-muted-foreground">
                    <tr>
                      <th scope="col" className="px-3 py-2">Version</th>
                      <th scope="col" className="px-3 py-2">Statut</th>
                      <th scope="col" className="px-3 py-2">Créé</th>
                      <th scope="col" className="px-3 py-2">Terminé</th>
                      <th scope="col" className="px-3 py-2">Détails</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map((run) => (
                      <tr key={run.id} className="border-b border-border last:border-0">
                        <th scope="row" className="px-3 py-2 font-medium">
                          {run.model_version}
                          <span className="ml-2 text-xs font-normal text-muted-foreground">
                            run {run.id}
                          </span>
                        </th>
                        <td className="px-3 py-2"><StatusBadge status={run.status} /></td>
                        <td className="px-3 py-2 text-muted-foreground">{formatDate(run.created_at)}</td>
                        <td className="px-3 py-2 text-muted-foreground">{formatDate(run.finished_at)}</td>
                        <td className="px-3 py-2 text-xs text-muted-foreground">
                          {run.error
                            ? run.error
                            : run.metrics
                              ? Object.entries(run.metrics)
                                  .slice(0, 3)
                                  .map(([key, value]) => `${key}=${String(value)}`)
                                  .join(" · ")
                              : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-4 text-sm text-muted-foreground">Aucun run.</p>
            )}
          </section>
        ) : null}
      </div>
    </main>
  );
}
