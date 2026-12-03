import type { Metadata } from "next";
import { ThemeToggle } from "@/components/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";

export const metadata: Metadata = {
  title: "Design system",
  description: "Référence visuelle LearnHub : tokens, composants et états.",
};

function Swatch({ name, value, text }: { name: string; value: string; text: string }) {
  return (
    <div className="overflow-hidden rounded-md border border-border bg-surface">
      <div className="h-14" style={{ background: `var(${value})` }} />
      <div className="p-3">
        <p className="text-sm font-medium">{name}</p>
        <p className="text-xs text-muted-foreground">
          <code>{value}</code> · {text}
        </p>
      </div>
    </div>
  );
}

function Section({
  title,
  description,
  children,
}: {
  title: string;
  description: string;
  children: React.ReactNode;
}) {
  return (
    <section className="mt-12">
      <h2 className="text-lg font-semibold tracking-tight">{title}</h2>
      <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{description}</p>
      <div className="mt-5">{children}</div>
    </section>
  );
}

export default function DesignPage() {
  return (
    <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <header className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <Badge variant="accent">Validation M5</Badge>
          <h1 className="mt-3 text-2xl font-semibold tracking-tight sm:text-3xl">
            Design system LearnHub
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-muted-foreground">
            Référence des tokens, composants et états d&apos;interface. Palette neutre avec
            accent sarcelle, Inter uniquement, thèmes clair/sombre, cible mobile-first et
            lisibilité AA. Aucun dégradé, aucun violet, aucune image factice.
          </p>
        </div>
        <ThemeToggle />
      </header>

      <Section
        title="Couleurs et rôles"
        description="Variables sémantiques utilisées par les composants. Les valeurs changent selon le thème sans modifier les classes métier."
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Swatch name="Arrière-plan" value="--background" text="page" />
          <Swatch name="Surface" value="--surface" text="cartes, champs" />
          <Swatch name="Premier plan" value="--foreground" text="texte principal" />
          <Swatch name="Texte secondaire" value="--muted-foreground" text="descriptions" />
          <Swatch name="Primaire" value="--primary" text="action principale" />
          <Swatch name="Accent" value="--accent" text="mise en avant douce" />
          <Swatch name="Bordure" value="--border" text="séparation" />
          <Swatch name="Danger" value="--danger" text="erreur destructive" />
        </div>
      </Section>

      <Section
        title="Typographie"
        description="Inter, hiérarchie courte et lisible. Les textes d'interface sont en français."
      >
        <Card>
          <CardContent className="space-y-4">
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Titre de page
              </p>
              <p className="text-3xl font-semibold tracking-tight">Parcours d&apos;apprentissage</p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Titre de section
              </p>
              <p className="text-lg font-semibold">Recommandations pour vous</p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                Corps
              </p>
              <p className="max-w-2xl text-sm leading-6 text-muted-foreground">
                Les recommandations sont calculées hors des requêtes HTTP, mises en cache et
                accompagnées d&apos;une raison explicite. L&apos;apprenant peut comparer les
                algorithmes sans changer de contexte.
              </p>
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section
        title="Actions et statuts"
        description="Boutons avec états désactivés, badges de statut et indicateurs compacts."
      >
        <Card>
          <CardContent className="space-y-5">
            <div className="flex flex-wrap gap-3">
              <Button>Action principale</Button>
              <Button variant="secondary">Secondaire</Button>
              <Button variant="ghost">Discret</Button>
              <Button variant="danger">Supprimer</Button>
              <Button disabled>Indisponible</Button>
            </div>
            <div className="flex flex-wrap gap-2">
              <Badge>Débutant</Badge>
              <Badge variant="accent">Recommandé</Badge>
              <Badge variant="success">Terminé</Badge>
              <Badge variant="warning">En cours</Badge>
              <Badge variant="danger">Échec</Badge>
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section
        title="Formulaires"
        description="Champs avec étiquettes visibles, aide contextuelle et message d'erreur."
      >
        <Card>
          <CardContent className="grid gap-5 sm:max-w-xl">
            <div className="grid gap-1.5">
              <label htmlFor="email" className="text-sm font-medium">
                Adresse e-mail
              </label>
              <Input id="email" type="email" placeholder="nom@exemple.fr" autoComplete="email" />
              <p className="text-xs text-muted-foreground">
                Utilisée pour la connexion et les notifications de compte.
              </p>
            </div>
            <div className="grid gap-1.5">
              <label htmlFor="search" className="text-sm font-medium">
                Rechercher un cours
              </label>
              <Input id="search" type="search" placeholder="Python, design, données…" />
            </div>
            <div className="grid gap-1.5" aria-invalid="true">
              <label htmlFor="password" className="text-sm font-medium">
                Mot de passe
              </label>
              <Input id="password" type="password" defaultValue="court" aria-describedby="pwd-error" />
              <p id="pwd-error" className="text-xs text-danger">
                Le mot de passe doit contenir au moins 8 caractères, une lettre et un chiffre.
              </p>
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section
        title="Carte cours (exemple)"
        description="Structure de présentation utilisée par le catalogue et les recommandations. L'image est un bloc neutre ici ; en production, l'API sert une couverture SVG déterministe."
      >
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          <Card className="overflow-hidden">
            <div
              className="flex h-36 items-end bg-muted p-4"
              role="img"
              aria-label="Exemple de couverture de cours"
            >
              <span className="rounded-md bg-surface/90 px-2 py-1 text-xs font-medium text-foreground">
                Data Science
              </span>
            </div>
            <CardHeader>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="accent">Intermédiaire</Badge>
                <Badge>Français</Badge>
              </div>
              <CardTitle className="mt-2">Fondamentaux de l&apos;analyse de données</CardTitle>
              <CardDescription>
                Nettoyer, explorer et interpréter des jeux de données avec une démarche
                reproductible.
              </CardDescription>
            </CardHeader>
            <CardContent className="pt-0">
              <p className="text-sm text-muted-foreground">4,7 · 128 avis · 6 h 30</p>
              <p className="mt-3 rounded-md bg-accent px-3 py-2 text-sm text-accent-foreground">
                Proche des cours que vous avez suivis en Data Science.
              </p>
            </CardContent>
          </Card>
        </div>
      </Section>

      <Section
        title="Chargement (squelettes)"
        description="États de chargement stables, sans saut de mise en page."
      >
        <Card>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-3">
              <Skeleton className="h-28 w-full" />
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-2/3" />
            </div>
            <div className="space-y-3">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-1/2" />
            </div>
          </CardContent>
        </Card>
      </Section>

      <Section
        title="États vides"
        description="Messages utiles quand une liste ne contient pas encore de données."
      >
        <div className="grid gap-4 lg:grid-cols-2">
          <EmptyState
            title="Aucune inscription pour le moment"
            description="Parcourez le catalogue pour trouver un cours adapté à votre niveau et à vos objectifs."
            action={<Button size="sm">Explorer le catalogue</Button>}
          />
          <EmptyState
            title="Aucune recommandation disponible"
            description="Les recommandations apparaîtront après l'entraînement du modèle ou après vos premières interactions."
          />
        </div>
      </Section>

      <Section
        title="Accessibilité (liste de contrôle)"
        description="Règles appliquées dès le socle ; les pages M6/M7 doivent les conserver."
      >
        <Card>
          <CardContent>
            <ul className="grid gap-2 text-sm text-muted-foreground sm:grid-cols-2">
              <li>Langue du document : français (<code>lang=&quot;fr&quot;</code>).</li>
              <li>Focus visible sur les éléments interactifs.</li>
              <li>Étiquettes associées aux champs de formulaire.</li>
              <li>Messages d&apos;erreur textuels, pas uniquement par la couleur.</li>
              <li>Contrastes visés AA sur texte, surfaces et actions.</li>
              <li>Respect de <code>prefers-reduced-motion</code>.</li>
              <li>Navigation clavier et tailles tactiles adaptées au mobile.</li>
              <li>États de chargement/vides explicites, sans contenu factice.</li>
            </ul>
          </CardContent>
        </Card>
      </Section>
    </main>
  );
}
