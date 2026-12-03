export type Category = {
  id: number;
  slug: string;
  name: string;
  color: string;
  course_count?: number;
};

export type CourseSummary = {
  id: number;
  slug: string;
  title: string;
  summary: string;
  category: Category;
  level: "debutant" | "intermediaire" | "avance";
  language: "fr" | "en";
  duration_minutes: number;
  instructor: string;
  rating_avg: number;
  rating_count: number;
  enrollment_count: number;
  published_at: string;
  cover_url: string;
};

export type Lesson = {
  id: number;
  position: number;
  title: string;
  summary: string;
  duration_minutes: number;
  completed: boolean;
};

export type EnrollmentState = {
  enrolled: boolean;
  enrolled_at: string | null;
  completed_at: string | null;
  completed_lessons: number;
  total_lessons: number;
  progress_percent: number;
  last_lesson_id: number | null;
};

export type CourseDetail = CourseSummary & {
  description: string;
  lessons: Lesson[];
  enrollment: EnrollmentState | null;
};

export type User = {
  id: number;
  email: string;
  full_name: string;
  role: "learner" | "admin";
  onboarded_at: string | null;
  created_at: string;
  interests: Category[];
};

export type Page<T> = {
  items: T[];
  page: number;
  page_size: number;
  total: number;
};

export type RecommendedItem = {
  course: CourseSummary;
  score: number;
  reason_code: string;
  reason: string;
  source_algo: string;
  model_version: string;
};

export type RecommendationResponse = {
  algo: string;
  model_version: string;
  cached: boolean;
  items: RecommendedItem[];
};

export type EnrollmentOut = {
  course: CourseSummary;
  enrolled_at: string;
  completed_at: string | null;
  completed_lessons: number;
  total_lessons: number;
  progress_percent: number;
  last_lesson_id: number | null;
};

export type ApiError = {
  code: string;
  message: string;
  details: unknown;
};
