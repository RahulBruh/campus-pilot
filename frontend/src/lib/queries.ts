import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { del, get, patch, post, userTz } from './api'
import type {
  Assignment,
  AssignmentWithCourse,
  Course,
  Deck,
  DocumentT,
  GradeCategory,
  GradeSummary,
  Page,
  QuizSummary,
  Today,
  WeekEvent,
} from './types'

export const qk = {
  courses: ['courses'] as const,
  course: (id: string) => ['courses', id] as const,
  assignments: (courseId: string) => ['assignments', courseId] as const,
  today: ['today'] as const,
  upcoming: ['upcoming'] as const,
  week: (start: string) => ['week', start] as const,
  documents: (courseId?: string) => ['documents', courseId ?? 'all'] as const,
  categories: (courseId: string) => ['categories', courseId] as const,
  summary: (courseId: string) => ['summary', courseId] as const,
  decks: ['decks'] as const,
  quizzes: ['quizzes'] as const,
}

export const useCourses = () => useQuery({ queryKey: qk.courses, queryFn: () => get<Course[]>('/courses') })
export const useCourse = (id: string) => useQuery({ queryKey: qk.course(id), queryFn: () => get<Course>(`/courses/${id}`) })
export const useToday = () =>
  useQuery({
    queryKey: qk.today,
    queryFn: () => get<Today>(`/today?tz=${encodeURIComponent(userTz())}`),
    refetchInterval: 60_000,
  })
export const useUpcoming = () =>
  useQuery({
    queryKey: qk.upcoming,
    queryFn: () => get<AssignmentWithCourse[]>('/assignments/upcoming?days=60&include_no_date=true'),
  })
export const useWeek = (start: string) =>
  useQuery({
    queryKey: qk.week(start),
    queryFn: () => get<WeekEvent[]>(`/schedule/week?start=${start}&tz=${encodeURIComponent(userTz())}`),
  })
export const useCourseAssignments = (courseId: string) =>
  useQuery({
    queryKey: qk.assignments(courseId),
    queryFn: () => get<Page<Assignment>>(`/courses/${courseId}/assignments?limit=200`),
  })
export const useDocuments = (courseId?: string) =>
  useQuery({
    queryKey: qk.documents(courseId),
    queryFn: () => get<DocumentT[]>(courseId ? `/courses/${courseId}/documents` : '/documents'),
    refetchInterval: (q) =>
      q.state.data?.some((d) => d.processing_status === 'pending' || d.processing_status === 'processing')
        ? 1500
        : false,
  })
export const useCategories = (courseId: string) =>
  useQuery({ queryKey: qk.categories(courseId), queryFn: () => get<GradeCategory[]>(`/courses/${courseId}/grade-categories`) })
export const useGradeSummary = (courseId: string) =>
  useQuery({ queryKey: qk.summary(courseId), queryFn: () => get<GradeSummary>(`/courses/${courseId}/grade-summary`) })
export const useDecks = () => useQuery({ queryKey: qk.decks, queryFn: () => get<Deck[]>('/decks') })
export const useQuizzes = () => useQuery({ queryKey: qk.quizzes, queryFn: () => get<QuizSummary[]>('/quizzes') })

/** Invalidate everything assignment-related after a change. */
export function useInvalidatePlanning() {
  const qc = useQueryClient()
  return () =>
    Promise.all(
      [['assignments'], qk.today, qk.upcoming, ['week'], qk.courses, ['summary']].map((k) =>
        qc.invalidateQueries({ queryKey: k }),
      ),
    )
}

export function useToggleComplete() {
  const invalidate = useInvalidatePlanning()
  return useMutation({
    mutationFn: ({ id, completed }: { id: string; completed: boolean }) =>
      patch<Assignment>(`/assignments/${id}`, { completed }),
    onSuccess: invalidate,
  })
}

export function useDeleteAssignment() {
  const invalidate = useInvalidatePlanning()
  return useMutation({ mutationFn: (id: string) => del(`/assignments/${id}`), onSuccess: invalidate })
}

export function useSaveAssignment(courseId: string) {
  const invalidate = useInvalidatePlanning()
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: Record<string, unknown> }) =>
      id ? patch<Assignment>(`/assignments/${id}`, body) : post<Assignment>(`/courses/${courseId}/assignments`, body),
    onSuccess: invalidate,
  })
}
