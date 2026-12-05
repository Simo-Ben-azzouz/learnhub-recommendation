"use client";

import { useParams } from "next/navigation";
import * as React from "react";
import { apiFetch, ApiRequestError, coverUrl, formatDuration, levelLabel } from "@/lib/api";
import type { CourseDetail, Lesson, RecommendationResponse, RecommendedItem } from "@/lib/types";
import { useAuth } from "@/components/auth-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";

export default function CourseDetailPage() {
  const params = useParams<{ slug: string }>();
  const slug = params.slug;
  const { user } = useAuth();
  const [course, setCourse] = React.useState<CourseDetail | null>(null);
  const [similar, setSimilar] = React.useState<RecommendedItem[]>([]);
  const [loadedSlug, setLoadedSlug] = React.useState<string | null>(null);
  const [message, setMessage] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [pending, setPending] = React.useState<string | null>(null);

  // Le chargement est dérivé du slug : aucun setState synchrone dans l'effet,
  // et le squelette réapparaît immédiatement si l'on change de cours.
  const loading = loadedSlug !== slug;

  const fetchDetail = React.useCallback(async () => {
    const detail = await apiFetch<CourseDetail>(`/courses/${slug}`);
    // Les cours similaires sont un complément : une panne du moteur de
    // recommandation ne doit pas invalider l'affichage du cours lui-même.
    let items: RecommendedItem[] = [];
    try {
      const sim = await apiFetch<RecommendationResponse>(`/courses/${slug}/similar?algo=content&limit=4`);
      items = sim.items;
    } catch {
      items = [];
    }
    return { detail, items };
  }, [slug]);

  const applyDetail = React.useCallback(
    ({ detail, items }: { detail: CourseDetail; items: RecommendedItem[] }) => {
      setCourse(detail);
      setSimilar(items);
      setError(null);
    },
    [],
  );

  const load = React.useCallback(async () => {
    setError(null);
    try {
      applyDetail(await fetchDetail());
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Cours introuvable.");
    } finally {
      setLoadedSlug(slug);
    }
  }, [fetchDetail, applyDetail, slug]);

  React.useEffect(() => {
    let active = true;
    fetchDetail()
      .then((payload) => {
        if (active) applyDetail(payload);
      })
      .catch((err) => {
        if (active) setError(err instanceof ApiRequestError ? err.message : "Cours introuvable.");
      })
      .finally(() => {
        if (active) setLoadedSlug(slug);
      });
    return () => {
      active = false;
    };
  }, [fetchDetail, applyDetail, slug]);

  async function run(key: string, fn: () => Promise<void>) {
    setError(null);
    setMessage(null);
    setPending(key);
    try {
      await fn();
      await load();
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Action impossible.");
    } finally {
      setPending(null);
    }
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <Skeleton className="h-56 w-full" />
        <Skeleton className="mt-6 h-8 w-2/3" />
        <Skeleton className="mt-3 h-24 w-full" />
      </main>
    );
  }

  if (!course) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
        <EmptyState title="Cours introuvable" description={error ?? "Ce cours n'est pas disponible."} />
      </main>
    );
  }

  const enrollment = course.enrollment;

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <section>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={coverUrl(course.cover_url)} alt="" className="h-56 w-full rounded-lg border border-border object-cover sm:h-72" />
          <div className="mt-5 flex flex-wrap gap-2">
            <Badge variant="accent">{levelLabel(course.level)}</Badge>
            <Badge>{course.language === "en" ? "Anglais" : "Français"}</Badge>
            <Badge>{course.category.name}</Badge>
          </div>
          <h1 className="mt-4 text-2xl font-semibold tracking-tight sm:text-3xl">{course.title}</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            {course.instructor} · {course.rating_avg.toFixed(1)} ({course.rating_count} avis) · {formatDuration(course.duration_minutes)} · {course.enrollment_count} inscrits
          </p>
          <p className="mt-5 max-w-3xl text-sm leading-7 text-foreground/90 whitespace-pre-line">{course.description}</p>

          <section className="mt-10" aria-labelledby="lessons-title">
            <h2 id="lessons-title" className="text-lg font-semibold">Programme</h2>
            <div className="mt-4 grid gap-3">
              {course.lessons.map((lesson) => (
                <LessonRow
                  key={lesson.id}
                  lesson={lesson}
                  enrolled={!!enrollment?.enrolled}
                  pending={pending === `lesson-${lesson.id}`}
                  onComplete={() => run(`lesson-${lesson.id}`, async () => {
                    await apiFetch(`/lessons/${lesson.id}/complete`, { method: "POST" });
                    setMessage("Leçon marquée comme terminée.");
                  })}
                />
              ))}
            </div>
          </section>
        </section>

        <aside className="grid gap-4 content-start">
          <Card>
            <CardHeader>
              <CardTitle>Votre progression</CardTitle>
              <CardDescription>
                {enrollment?.enrolled
                  ? enrollment.completed_at ? "Cours terminé." : "Continuez à votre rythme."
                  : "Inscrivez-vous pour suivre le programme."}
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4">
              {enrollment?.enrolled ? (
                <>
                  <div>
                    <div className="mb-2 flex justify-between text-sm">
                      <span>{enrollment.completed_lessons} / {enrollment.total_lessons} leçons</span>
                      <span className="font-medium">{enrollment.progress_percent}%</span>
                    </div>
                    <Progress value={enrollment.progress_percent} />
                  </div>
                </>
              ) : (
                <p className="text-sm text-muted-foreground">Aucune progression tant que vous n&apos;êtes pas inscrit.</p>
              )}

              {!user ? (
                <p className="text-sm text-muted-foreground">Connectez-vous pour vous inscrire, suivre les leçons et noter ce cours.</p>
              ) : !enrollment?.enrolled ? (
                <Button disabled={pending === "enroll"} onClick={() => run("enroll", async () => {
                  await apiFetch(`/courses/${course.slug}/enroll`, { method: "POST" });
                  setMessage("Inscription enregistrée.");
                })}>
                  {pending === "enroll" ? "Inscription…" : "S'inscrire au cours"}
                </Button>
              ) : (
                <RatingForm slug={course.slug} disabled={!!pending} onRate={(score) => run("rate", async () => {
                  await apiFetch(`/courses/${course.slug}/rating`, { method: "POST", json: { score } });
                  setMessage("Votre note a été enregistrée.");
                })} />
              )}

              {message ? <p className="text-sm text-success" role="status">{message}</p> : null}
              {error ? <p className="text-sm text-danger" role="alert">{error}</p> : null}
            </CardContent>
          </Card>

          {similar.length ? (
            <Card>
              <CardHeader>
                <CardTitle>Cours similaires</CardTitle>
                <CardDescription>Suggestions basées sur le contenu et l&apos;audience.</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-3">
                {similar.map((item) => (
                  <a key={item.course.id} href={`/cours/${item.course.slug}`} className="rounded-md border border-border p-3 hover:bg-muted">
                    <p className="text-sm font-medium">{item.course.title}</p>
                    <p className="mt-1 text-xs text-muted-foreground">{item.reason}</p>
                  </a>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </aside>
      </div>
    </main>
  );
}

function LessonRow({ lesson, enrolled, pending, onComplete }: { lesson: Lesson; enrolled: boolean; pending: boolean; onComplete: () => void }) {
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <p className="text-sm font-medium">
          {lesson.position}. {lesson.title}
          {lesson.completed ? <span className="ml-2 text-success">· Terminée</span> : null}
        </p>
        <p className="mt-1 text-sm text-muted-foreground">{lesson.summary}</p>
        <p className="mt-1 text-xs text-muted-foreground">{formatDuration(lesson.duration_minutes)}</p>
      </div>
      {enrolled && !lesson.completed ? (
        <Button variant="secondary" size="sm" disabled={pending} onClick={onComplete}>
          {pending ? "Enregistrement…" : "Marquer terminée"}
        </Button>
      ) : null}
    </div>
  );
}

function RatingForm({ slug, disabled, onRate }: { slug: string; disabled: boolean; onRate: (score: number) => Promise<void> }) {
  const [score, setScore] = React.useState("5");
  return (
    <div className="grid gap-2">
      <label htmlFor={`rating-${slug}`} className="text-sm font-medium">Noter ce cours</label>
      <div className="flex gap-2">
        <select
          id={`rating-${slug}`}
          className="h-10 rounded-md border border-border bg-surface px-3 text-sm"
          value={score}
          onChange={(e) => setScore(e.target.value)}
          disabled={disabled}
        >
          {[5, 4, 3, 2, 1].map((value) => <option key={value} value={value}>{value} / 5</option>)}
        </select>
        <Button variant="secondary" disabled={disabled} onClick={() => void onRate(Number(score))}>Enregistrer</Button>
      </div>
    </div>
  );
}
