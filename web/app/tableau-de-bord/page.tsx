"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import * as React from "react";
import { apiFetch, ApiRequestError } from "@/lib/api";
import type { EnrollmentOut, Page, RecommendationResponse } from "@/lib/types";
import { useAuth } from "@/components/auth-provider";
import { CourseCard } from "@/components/course-card";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";

const ALGOS = [
  { value: "hybrid", label: "Hybride" },
  { value: "content", label: "Content-Based" },
  { value: "tfidf", label: "TF-IDF" },
  { value: "embeddings", label: "Embeddings" },
  { value: "item_cf", label: "Collaboratif (cours)" },
  { value: "svd", label: "SVD" },
  { value: "popularity", label: "Popularité" },
] as const;

export default function DashboardPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [algo, setAlgo] = React.useState("hybrid");
  const [enrollments, setEnrollments] = React.useState<Page<EnrollmentOut> | null>(null);
  const [recs, setRecs] = React.useState<RecommendationResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!authLoading && !user) router.replace("/connexion");
  }, [authLoading, user, router]);

  React.useEffect(() => {
    if (!user) return;
    Promise.all([
      apiFetch<Page<EnrollmentOut>>("/me/enrollments?page_size=6"),
      apiFetch<RecommendationResponse>(`/recommendations?algo=${algo}&limit=6&context=dashboard`),
    ])
      .then(([mine, recommendations]) => {
        setEnrollments(mine);
        setRecs(recommendations);
      })
      .catch((err) => setError(err instanceof ApiRequestError ? err.message : "Chargement impossible."))
      .finally(() => setLoading(false));
  }, [user, algo]);

  function changeAlgo(next: string) {
    if (next === algo) return;
    setLoading(true);
    setError(null);
    setAlgo(next);
  }

  if (authLoading || (!user && !authLoading)) {
    return <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8"><Skeleton className="h-40 w-full" /></main>;
  }

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Tableau de bord</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Vos inscriptions, votre progression et des recommandations explicables.
          </p>
        </div>
        <Button variant="secondary" onClick={() => router.push("/catalogue")}>Explorer le catalogue</Button>
      </header>

      {error ? <p className="mt-4 text-sm text-danger" role="alert">{error}</p> : null}

      <section className="mt-8" aria-labelledby="enrollments-title">
        <div className="flex items-center justify-between gap-3">
          <h2 id="enrollments-title" className="text-lg font-semibold">Mes cours</h2>
          <Link href="/catalogue" className="text-sm font-medium text-primary hover:underline">Voir le catalogue</Link>
        </div>
        {loading ? (
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            <Skeleton className="h-32 w-full" /><Skeleton className="h-32 w-full" />
          </div>
        ) : enrollments?.items.length ? (
          <div className="mt-4 grid gap-4 md:grid-cols-2">
            {enrollments.items.map((item) => (
              <Card key={item.course.id}>
                <CardHeader>
                  <CardTitle className="text-base">
                    <Link href={`/cours/${item.course.slug}`} className="hover:text-primary">{item.course.title}</Link>
                  </CardTitle>
                  <CardDescription>{item.course.category.name} · {item.course.level}</CardDescription>
                </CardHeader>
                <CardContent className="pt-0">
                  <div className="mb-2 flex justify-between text-sm text-muted-foreground">
                    <span>{item.completed_lessons} / {item.total_lessons} leçons</span>
                    <span>{item.progress_percent}%</span>
                  </div>
                  <Progress value={item.progress_percent} />
                </CardContent>
              </Card>
            ))}
          </div>
        ) : (
          <div className="mt-4">
            <EmptyState
              title="Vous n'êtes inscrit à aucun cours"
              description="Choisissez un cours dans le catalogue pour démarrer votre progression."
              action={<Link href="/catalogue" className="inline-flex h-9 items-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground">Explorer le catalogue</Link>}
            />
          </div>
        )}
      </section>

      <section className="mt-10" aria-labelledby="recs-title">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="recs-title" className="text-lg font-semibold">Recommandations</h2>
            <p className="mt-1 text-sm text-muted-foreground">
              Algorithme sélectionnable ; chaque suggestion inclut une raison.
              {recs ? <span> Version modèle : <code>{recs.model_version}</code>{recs.cached ? " (cache)" : ""}.</span> : null}
            </p>
          </div>
          <div className="w-full sm:w-72">
            <label htmlFor="algo" className="sr-only">Algorithme</label>
            <Select id="algo" value={algo} onChange={(e) => changeAlgo(e.target.value)}>
              {ALGOS.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
            </Select>
          </div>
        </div>
        {loading ? (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-64 w-full" />)}
          </div>
        ) : recs?.items.length ? (
          <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {recs.items.map((item) => (
              <CourseCard key={`${item.course.id}-${item.source_algo}`} course={item.course} reason={item.reason} />
            ))}
          </div>
        ) : (
          <div className="mt-4">
            <EmptyState title="Aucune recommandation" description="Les recommandations apparaîtront quand le modèle sera entraîné et que des données seront disponibles." />
          </div>
        )}
      </section>
    </main>
  );
}
