import Link from "next/link";
import { coverUrl, formatDuration, levelLabel } from "@/lib/api";
import type { CourseSummary } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function CourseCard({
  course,
  reason,
}: {
  course: CourseSummary;
  reason?: string;
}) {
  return (
    <Card className="flex h-full flex-col overflow-hidden">
      <Link href={`/cours/${course.slug}`} className="block focus-visible:outline-none">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={coverUrl(course.cover_url)}
          alt=""
          className="h-36 w-full border-b border-border object-cover"
          loading="lazy"
        />
      </Link>
      <CardHeader className="gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="accent">{levelLabel(course.level)}</Badge>
          <Badge>{course.language === "en" ? "Anglais" : "Français"}</Badge>
        </div>
        <CardTitle className="text-base leading-6">
          <Link href={`/cours/${course.slug}`} className="hover:text-primary">
            {course.title}
          </Link>
        </CardTitle>
        <CardDescription className="line-clamp-2">{course.summary}</CardDescription>
      </CardHeader>
      <CardContent className="mt-auto pt-0">
        <p className="text-sm text-muted-foreground">
          {course.rating_avg.toFixed(1)} · {course.rating_count} avis ·{" "}
          {formatDuration(course.duration_minutes)}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">{course.category.name}</p>
        {reason ? (
          <p className="mt-3 rounded-md bg-accent px-3 py-2 text-sm text-accent-foreground">
            {reason}
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}
