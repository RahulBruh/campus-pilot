export type Priority = 'low' | 'medium' | 'high'

export interface User {
  id: string
  name: string
  email: string
  is_demo?: boolean
  created_at: string
}

export interface Meeting {
  id: string
  course_id: string
  day_of_week: number
  start_time: string
  end_time: string
  location: string | null
  kind: string
}

export interface Course {
  id: string
  name: string
  code: string
  semester: string
  instructor: string | null
  credits: number | null
  color: string
  term_start: string | null
  term_end: string | null
  created_at: string
  updated_at: string
  meetings: Meeting[]
  open_assignments: number
}

export interface Grade {
  id: string
  assignment_id: string
  score_earned: string
  score_possible: string
}

export interface Assignment {
  id: string
  course_id: string
  title: string
  description: string | null
  due_date: string | null
  completed: boolean
  priority: Priority
  grade_category_id: string | null
  source_document_id: string | null
  created_at: string
  updated_at: string
  grade: Grade | null
}

export interface AssignmentWithCourse extends Assignment {
  course_code: string
  course_name: string
  course_color: string
}

export interface Page<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface GradeCategory {
  id: string
  course_id: string
  name: string
  weight_percent: string
}

export interface CategorySummary {
  id: string
  name: string
  weight_percent: string
  graded_count: number
  earned: string
  possible: string
  average_percent: string | null
}

export interface GradeSummary {
  course_id: string
  weights_total: string
  scheme_complete: boolean
  current_percent: string | null
  letter: string | null
  graded_weight: string
  categories: CategorySummary[]
}

export interface ScheduleItem {
  meeting_id: string
  course_id: string
  course_code: string
  course_name: string
  course_color: string
  kind: string
  location: string | null
  start: string
  end: string
  status: 'past' | 'now' | 'upcoming'
}

export interface Today {
  date: string
  timezone: string
  schedule: ScheduleItem[]
  next_class: ScheduleItem | null
  due_today: AssignmentWithCourse[]
  overdue: AssignmentWithCourse[]
  upcoming: AssignmentWithCourse[]
  term: { semester: string; week: number; total_weeks: number } | null
}

export interface WeekEvent {
  kind: 'class' | 'due'
  title: string
  course_id: string
  course_code: string
  course_color: string
  start: string
  end: string
  location: string | null
  assignment_id: string | null
  completed: boolean
}

export type DocStatus = 'pending' | 'processing' | 'completed' | 'failed'

export interface DocumentT {
  id: string
  course_id: string
  type: string
  title: string
  original_filename: string
  content_type: string
  size_bytes: number
  page_count: number | null
  processing_status: DocStatus
  error_message: string | null
  created_at: string
  updated_at: string
  chunk_count: number
  preview_text?: string | null
}

export interface Citation {
  n: number
  chunk_id: string
  document_id: string
  document_title: string
  course_code: string
  score: number
  snippet: string
  page_start: number | null
  page_end: number | null
}

export interface ChatSession {
  id: string
  course_id: string | null
  title: string
  created_at: string
}

export interface ChatMessage {
  id: string
  chat_session_id: string
  role: 'user' | 'assistant'
  content: string
  citation_json: Citation[]
  created_at: string
}

export interface ProposedAssignment {
  title: string
  kind: string
  due_date: string | null
  date_note: string | null
  category_name: string | null
  priority: Priority
  duplicate: boolean
  warnings: string[]
}

export interface SyllabusProposal {
  document_id: string
  course_id: string
  course_name: string | null
  course_code: string | null
  instructor: string | null
  semester: string | null
  categories: { name: string; weight_percent: string; exists: boolean }[]
  weights_total: string
  assignments: ProposedAssignment[]
  policies: string[]
  warnings: string[]
}

export interface QuizQuestion {
  id: string
  position: number
  question_text: string
  question_type: 'multiple_choice' | 'true_false' | 'short_answer'
  options_json: string[]
  correct_answer: string
  explanation: string | null
}

export interface Quiz {
  id: string
  course_id: string
  source_document_id: string | null
  title: string
  created_at: string
  questions: QuizQuestion[]
}

export interface QuizSummary {
  id: string
  course_id: string
  title: string
  created_at: string
  question_count: number
}

export interface Deck {
  id: string
  course_id: string
  title: string
  created_at: string
  card_count: number
  due_count: number
}

export interface Card {
  id: string
  deck_id: string
  front_text: string
  back_text: string
  difficulty: number
  ease: number
  interval_days: number
  repetitions: number
  next_review_at: string
}

export type Rating = 'again' | 'hard' | 'good' | 'easy'

export interface ReviewQueue {
  deck: Deck
  due: Card[]
  total: number
  previews: Record<string, Record<Rating, string>>
}
