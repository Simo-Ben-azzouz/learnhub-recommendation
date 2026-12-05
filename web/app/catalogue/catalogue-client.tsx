"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { apiFetch } from "@/lib/api";
import type { Category, CourseSummary, Page } from "@/lib/types";
import { CourseCard } from "@/components/course-card";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";

export function CatalogueClient() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [categories, setCategories] = React.useState<Category[]>([]);
  const [result, setResult] = React.useState<{ query: string; data: Page<CourseSummary> } | null>(null);
  const [q, setQ] = React.useState(searchParams.get("q") ?? "");

  const queryString = searchParams.toString();
  // Le chargement est dérivé de la requête courante : le squelette réapparaît
  // dès que l'URL change, sans setState synchrone dans l'effet.
  const loading = result?.query !== queryString;
  const data = result?.data ?? null;

  React.useEffect(() => {
    void apiFetch<Category[]>("/categories").then(setCategories).catch(() => setCategories([]));
  }, []);

  React.useEffect(() => {
    let active = true;
    const qs = queryString ? `?${queryString}` : "?page_size=12";
    apiFetch<Page<CourseSummary>>(`/courses${qs}`)
      .then((page) => {
        if (active) setResult({ query: queryString, data: page });
      })
      .catch(() => {
        if (active) setResult({ query: queryString, data: { items: [], page: 1, page_size: 12, total: 0 } });
      });
    return () => {
      active = false;
    };
  }, [queryString]);

  function update(next: Record<string, string | null>) {
    const params = new URLSearchParams(searchParams.toString());
    for (const [key, value] of Object.entries(next)) {
      if (!value) params.delete(key);
      else params.set(key, value);
    }
    if (!("page" in next)) params.set("page", "1");
    router.push(`${pathname}?${params.toString()}`);
  }

  const page = data?.page ?? 1;
  const total = data?.total ?? 0;
  const pageSize = data?.page_size ?? 12;
  const pages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
      <header className="max-w-3xl">
        <h1 className="text-2xl font-semibold tracking-tight">Catalogue</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Recherchez un sujet, filtrez par catégorie, niveau ou langue, puis comparez les formats.
        </p>
      </header>

      <form
        className="mt-6 grid gap-3 rounded-lg border border-border bg-surface p-4 md:grid-cols-5"
        onSubmit={(e) => {
          e.preventDefault();
          update({ q: q.trim() || null });
        }}
      >
        <div className="md:col-span-2">
          <label htmlFor="q" className="sr-only">Recherche</label>
          <Input id="q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Rechercher un cours, un sujet, un formateur…" />
        </div>
        <div>
          <label htmlFor="category" className="sr-only">Catégorie</label>
          <Select id="category" value={searchParams.get("category") ?? ""} onChange={(e) => update({ category: e.target.value || null })}>
            <option value="">Toutes les catégories</option>
            {categories.map((category) => (
              <option key={category.id} value={category.slug}>{category.name}</option>
            ))}
          </Select>
        </div>
        <div>
          <label htmlFor="level" className="sr-only">Niveau</label>
          <Select id="level" value={searchParams.get("level") ?? ""} onChange={(e) => update({ level: e.target.value || null })}>
            <option value="">Tous les niveaux</option>
            <option value="debutant">Débutant</option>
            <option value="intermediaire">Intermédiaire</option>
            <option value="avance">Avancé</option>
          </Select>
        </div>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-1">
          <label htmlFor="sort" className="sr-only">Tri</label>
          <Select id="sort" value={searchParams.get("sort") ?? "popularity"} onChange={(e) => update({ sort: e.target.value })}>
            <option value="popularity">Popularité</option>
            <option value="relevance">Pertinence</option>
            <option value="rating">Note</option>
            <option value="newest">Nouveautés</option>
            <option value="duration">Durée</option>
          </Select>
          <Button type="submit" className="md:hidden">Rechercher</Button>
        </div>
      </form>

      <div className="mt-6 flex items-center justify-between gap-3">
        <p className="text-sm text-muted-foreground">
          {loading ? "Chargement du catalogue…" : `${total} cours`}
        </p>
        <div className="hidden md:block">
          <Button type="button" variant="secondary" size="sm" onClick={() => update({ q: q.trim() || null })}>
            Appliquer la recherche
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="rounded-lg border border-border bg-surface p-4">
              <Skeleton className="h-32 w-full" />
              <Skeleton className="mt-4 h-4 w-2/3" />
              <Skeleton className="mt-2 h-4 w-full" />
              <Skeleton className="mt-2 h-4 w-5/6" />
            </div>
          ))}
        </div>
      ) : data && data.items.length ? (
        <>
          <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {data.items.map((course) => (
              <CourseCard key={course.id} course={course} />
            ))}
          </div>
          <nav className="mt-8 flex items-center justify-between gap-3" aria-label="Pagination">
            <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => update({ page: String(page - 1) })}>
              Précédent
            </Button>
            <p className="text-sm text-muted-foreground">Page {page} sur {pages}</p>
            <Button variant="secondary" size="sm" disabled={page >= pages} onClick={() => update({ page: String(page + 1) })}>
              Suivant
            </Button>
          </nav>
        </>
      ) : (
        <div className="mt-6">
          <EmptyState
            title="Aucun cours ne correspond"
            description="Essayez un autre terme, élargissez les filtres ou revenez au catalogue complet."
            action={<Button size="sm" onClick={() => router.push("/catalogue")}>Réinitialiser</Button>}
          />
        </div>
      )}
    </main>
  );
}
