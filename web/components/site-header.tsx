"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BookOpen, LayoutDashboard, LogOut, Shield, Sparkles } from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

function NavLink({ href, children }: { href: string; children: React.ReactNode }) {
  const pathname = usePathname();
  const active = pathname === href || (href !== "/" && pathname.startsWith(href));
  return (
    <Link
      href={href}
      className={cn(
        "rounded-md px-3 py-2 text-sm font-medium transition-colors",
        active ? "bg-muted text-foreground" : "text-muted-foreground hover:text-foreground",
      )}
    >
      {children}
    </Link>
  );
}

export function SiteHeader() {
  const { user, loading, logout } = useAuth();
  const router = useRouter();

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-background/95 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3 sm:px-6 lg:px-8">
        <Link href="/" className="mr-2 flex items-center gap-2">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-primary text-xs font-semibold text-primary-foreground">
            LH
          </span>
          <span className="text-sm font-semibold tracking-tight">LearnHub</span>
        </Link>
        <nav className="hidden items-center gap-1 md:flex" aria-label="Principal">
          <NavLink href="/catalogue">
            <span className="inline-flex items-center gap-1.5"><BookOpen className="h-4 w-4" />Catalogue</span>
          </NavLink>
          {user ? (
            <NavLink href="/tableau-de-bord">
              <span className="inline-flex items-center gap-1.5"><LayoutDashboard className="h-4 w-4" />Tableau de bord</span>
            </NavLink>
          ) : null}
          {user?.role === "admin" ? (
            <NavLink href="/admin">
              <span className="inline-flex items-center gap-1.5"><Shield className="h-4 w-4" />Admin</span>
            </NavLink>
          ) : null}
          <NavLink href="/design">
            <span className="inline-flex items-center gap-1.5"><Sparkles className="h-4 w-4" />Design</span>
          </NavLink>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <ThemeToggle className="hidden sm:inline-flex" />
          {loading ? null : user ? (
            <>
              <span className="hidden max-w-[180px] truncate text-sm text-muted-foreground lg:inline">
                {user.full_name}
              </span>
              <Button
                variant="secondary"
                size="sm"
                onClick={async () => {
                  await logout();
                  router.push("/");
                  router.refresh();
                }}
              >
                <LogOut className="h-4 w-4" />
                <span className="hidden sm:inline">Déconnexion</span>
              </Button>
            </>
          ) : (
            <>
              <Link href="/connexion" className="text-sm font-medium text-muted-foreground hover:text-foreground px-2">
                Connexion
              </Link>
              <Link
                href="/inscription"
                className="inline-flex h-9 items-center rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground hover:opacity-90"
              >
                Créer un compte
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
