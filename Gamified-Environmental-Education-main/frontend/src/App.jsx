import React, { useEffect } from "react";
import { BrowserRouter as Router, Routes, Route, useLocation, useNavigate, Navigate } from "react-router-dom";

import Signin from "./pages/Signin";
import Signup from "./pages/Signup";
import Dashboard from "./pages/Dashboard";
import UserDashboard from "./pages/UserDashboard";
import Profile from "./pages/Profile";
import QuizPage from "./pages/QuizPage";
import Challenges from "./pages/Challenges";
import Leaderboard from "./pages/Leaderboard";
import RecoverPassword from "./pages/RecoverPassword";
import DragAndDrop from "./pages/games/DragAndDrop";
import MemoryMatch from "./pages/games/MemoryMatch";
import WordPuzzle from "./pages/games/WordPuzzle";
import EcoCatcher from "./pages/games/EcoCatcher";
import EcoPopper from "./pages/games/EcoPopper";
import EcoBubble from "./pages/games/EcoBubble";
import FlashCardPage from "./pages/FlashCardPage";
import Deck from "./pages/Deck";
import Games from "./pages/GameLayout";
import Landing from "./pages/Landing";
import AdminPanel from "./pages/AdminPanel";
import AdminBackupPage from "./pages/AdminBackupPage";
import TeacherDashboard from "./pages/TeacherDashboard";
import ClassDashboard from "./pages/ClassDashboard";
import CustomGameCreator from "./pages/CustomGameCreator";
import CustomGamePlay from "./pages/CustomGamePlay";
import QuizHistory from "./pages/QuizHistory";
import QuizAttemptDetail from "./pages/QuizAttemptDetail";
import Badges from "./pages/Badges";
import Reports from "./pages/Reports";
import NotFound from "./pages/NotFound";
import ServerError from "./pages/ServerError";
import ErrorBoundary from "./components/ErrorBoundary";
import FloatingChatbot from "./components/FloatingChatbot";
import { AuthProvider, useAuth } from "./auth/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";

function SupabaseAuthRedirectHandler() {
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if (location.pathname !== "/") return;
    const hashParams = new URLSearchParams(location.hash.replace(/^#/, ""));
    const searchParams = new URLSearchParams(location.search);
    const hasAuthRedirect =
      hashParams.has("access_token") ||
      hashParams.has("error_description") ||
      hashParams.has("error") ||
      searchParams.has("code");
    if (hasAuthRedirect) {
      navigate(`/signup${location.search}${location.hash}`, { replace: true });
    }
  }, [location, navigate]);

  return null;
}

function ConditionalChatbot() {
  const location = useLocation();
  const excludedPaths = ["/", "/signup", "/signin"];

  if (excludedPaths.includes(location.pathname)) {
    return null;
  }

  return <FloatingChatbot />;
}

function ProtectedRoute({ children, adminOnly = false, educatorOnly = false }) {
  const { user, loading } = useAuth();

  if (loading) {
    return <p role="status" className="p-8 text-center">Checking your session…</p>;
  }
  if (!user?.id) {
    return <Navigate to="/signin" replace />;
  }
  if (adminOnly && user.role !== "admin") {
    return <Navigate to={user.role === "teacher" ? "/teacher-dashboard" : "/signin"} replace />;
  }
  if (educatorOnly && user.role !== "admin" && user.role !== "teacher") {
    return <Navigate to="/signin" replace />;
  }
  if (!adminOnly && !educatorOnly && user.role === "admin") {
    return <Navigate to="/admin" replace />;
  }
  if (!adminOnly && !educatorOnly && user.role === "teacher") {
    return <Navigate to="/teacher-dashboard" replace />;
  }
  if (!adminOnly && !educatorOnly && user.role !== "user") {
    return <Navigate to="/signin" replace />;
  }
  return children;
}

function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <Router>
          <SupabaseAuthRedirectHandler />
          <ErrorBoundary>
            <div className="relative">
              <Routes>
                <Route path="/" element={<Landing />} />
                <Route path="/signup" element={<Signup />} />
                <Route path="/signin" element={<Signin />} />
                <Route path="/livedashboard" element={<Dashboard />} />
                <Route path="/dashboard" element={<ProtectedRoute><UserDashboard /></ProtectedRoute>} />
                <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
                <Route path="/quiz" element={<ProtectedRoute><QuizPage /></ProtectedRoute>} />
                <Route path="/quiz/history" element={<ProtectedRoute><QuizHistory /></ProtectedRoute>} />
                <Route path="/quiz/attempts/:attemptId" element={<ProtectedRoute><QuizAttemptDetail /></ProtectedRoute>} />
                <Route path="/badges" element={<ProtectedRoute><Badges /></ProtectedRoute>} />
                <Route path="/challenges" element={<ProtectedRoute><Challenges /></ProtectedRoute>} />
                <Route path="/leaderboard" element={<ProtectedRoute><Leaderboard /></ProtectedRoute>} />
                <Route path="/reports" element={<ProtectedRoute><Reports /></ProtectedRoute>} />
                <Route path="/recover" element={<RecoverPassword />} />
                <Route path="/draganddrop" element={<DragAndDrop />} />
                <Route path="/memorymatch" element={<MemoryMatch />} />
                <Route path="/wordpuzzle" element={<WordPuzzle />} />
                <Route path="/ecocatcher" element={<EcoCatcher />} />
                <Route path="/ecobubble" element={<EcoBubble />} />
                <Route path="/ecopopper" element={<EcoPopper />} />
                <Route path="/learntopics" element={<FlashCardPage />} />
                <Route path="/deck/:topic" element={<Deck />} />
                <Route path="/games" element={<Games />} />
                <Route path="/custom-games/:gameId" element={<ProtectedRoute><CustomGamePlay /></ProtectedRoute>} />
                <Route path="/admin/login" element={<Navigate to="/signin" replace />} />
                <Route path="/admin" element={<ProtectedRoute adminOnly><AdminPanel /></ProtectedRoute>} />
                <Route path="/admin/backup" element={<ProtectedRoute adminOnly><AdminBackupPage /></ProtectedRoute>} />
                <Route path="/teacher-dashboard" element={<ProtectedRoute educatorOnly><TeacherDashboard /></ProtectedRoute>} />
                <Route path="/class-dashboard" element={<ProtectedRoute educatorOnly><ClassDashboard /></ProtectedRoute>} />
                <Route path="/game-creator" element={<ProtectedRoute educatorOnly><CustomGameCreator /></ProtectedRoute>} />
                <Route path="/404" element={<NotFound />} />
                <Route path="/500" element={<ServerError />} />
                <Route path="*" element={<NotFound />} />
              </Routes>
              <ConditionalChatbot />
            </div>
          </ErrorBoundary>
        </Router>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
