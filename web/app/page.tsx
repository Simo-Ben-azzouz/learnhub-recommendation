import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function HomePage() {
  return (
    <main className="mx-auto max-w-5xl px-4 py-12 sm:px-6 lg:px-8">
      <section className="max-w-2xl">
        <Badge variant="accent">Plateforme d&apos;apprentissage</Badge>
        <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
          Apprendre avec clarté, progresser avec méthode.
        </h1>
        <p className="mt-4 text-base leading-7 text-muted-foreground">
          LearnHub réunit un catalogue structuré, un suivi de progression fiable et six
          algorithmes de recommandation comparables. Explorez les cours, suivez vos leçons et
          comparez les recommandations selon l&apos;approche qui vous convient.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link
            href="/design"
            className="inline-flex h-10 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground transition-colors hover:opacity-90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          >
            Voir le design system
          </Link>
          <a
            href="http://localhost:8000/docs"
            target="_blank"
            rel="noreferrer"
            className="inline-flex h-10 items-center justify-center rounded-md border border-border bg-surface px-4 text-sm font-medium text-foreground transition-colors hover:bg-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background"
          >
            API (documentation)
          </a>
        </div>
      </section>

      <section className="mt-16 grid gap-4 sm:grid-cols-3" aria-label="Piliers produit">
        {[
          {
            title: "Catalogue",
            description: "Recherche, filtres et fiches cours avec progression et avis.",
          },
          {
            title: "Recommandation",
            description:
              "Six approches comparables, explications lisibles et cache maîtrisé.",
          },
          {
            title: "Administration",
            description: "Statistiques, comparaison des algorithmes et réentraînement.",
          },
        ].map((item) => (
          <Card key={item.title}>
            <CardHeader>
              <CardTitle>{item.title}</CardTitle>
              <CardDescription>{item.description}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </section>
    </main>
  );
}
