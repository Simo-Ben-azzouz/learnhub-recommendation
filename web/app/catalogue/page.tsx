import { Suspense } from "react";
import { CatalogueClient } from "./catalogue-client";
import { Skeleton } from "@/components/ui/skeleton";

export default function CataloguePage() {
  return (
    <Suspense
      fallback={
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
          <Skeleton className="h-8 w-48" />
          <Skeleton className="mt-4 h-24 w-full" />
        </main>
      }
    >
      <CatalogueClient />
    </Suspense>
  );
}
