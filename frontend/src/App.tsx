import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { PageLoader } from './components/ui'
import { useAuth } from './lib/auth'
import AuthPage from './pages/AuthPage'
import ChatPage from './pages/ChatPage'
import CourseDetailPage from './pages/CourseDetailPage'
import CoursesPage from './pages/CoursesPage'
import DeckReviewPage from './pages/DeckReviewPage'
import LibraryPage from './pages/LibraryPage'
import PlannerPage from './pages/PlannerPage'
import QuizPage from './pages/QuizPage'
import StudyPage from './pages/StudyPage'
import TodayPage from './pages/TodayPage'

export default function App() {
  const { user, loading } = useAuth()
  if (loading) return <PageLoader />
  if (!user) {
    return (
      <Routes>
        <Route path="/login" element={<AuthPage mode="login" />} />
        <Route path="/register" element={<AuthPage mode="register" />} />
        <Route path="/demo" element={<AuthPage mode="demo" />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<TodayPage />} />
        <Route path="planner" element={<PlannerPage />} />
        <Route path="courses" element={<CoursesPage />} />
        <Route path="courses/:courseId" element={<CourseDetailPage />} />
        <Route path="library" element={<LibraryPage />} />
        <Route path="study" element={<StudyPage />} />
        <Route path="study/decks/:deckId" element={<DeckReviewPage />} />
        <Route path="study/quizzes/:quizId" element={<QuizPage />} />
        <Route path="chat" element={<ChatPage />} />
        <Route path="chat/:sessionId" element={<ChatPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
