import React from "react";
import { BrowserRouter as Router, Routes, Route, useLocation, Navigate } from "react-router-dom";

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
import FloatingChatbot from "./components/FloatingChatbot";
import { AuthProvider, useAuth } from "./auth/AuthContext";

function ConditionalChatbot() {
  const location = useLocation();
  const excludedPaths = ["/", "/signup", "/signin"];

  if (excludedPaths.includes(location.pathname)) {
    return null;
  }

  return <FloatingChatbot />;
}

function ProtectedRoute({ children, adminOnly = false }) {
  const { user, loading } = useAuth();

  if (loading) {
    return <p role="status" className="p-8 text-center">Checking your session…</p>;
  }
  if (!user?.id) {
    return <Navigate to="/signin" replace />;
  }
  if (adminOnly && user.role !== "admin") {
    return <Navigate to="/signin" replace />;
  }
  if (!adminOnly && user.role === "admin") {
    return <Navigate to="/admin" replace />;
  }
  if (!adminOnly && user.role !== "user") {
    return <Navigate to="/signin" replace />;
  }
  return children;
}

function App() {
  return (
    <AuthProvider>
      <Router>
        <div className="relative">
          <Routes>
            <Route path="/" element={<Landing />} />
            <Route path="/signup" element={<Signup />} />
            <Route path="/signin" element={<Signin />} />
            <Route path="/livedashboard" element={<Dashboard />} />
            <Route path="/dashboard" element={<ProtectedRoute><UserDashboard /></ProtectedRoute>} />
            <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
            <Route path="/quiz" element={<ProtectedRoute><QuizPage /></ProtectedRoute>} />
            <Route path="/challenges" element={<ProtectedRoute><Challenges /></ProtectedRoute>} />
            <Route path="/leaderboard" element={<ProtectedRoute><Leaderboard /></ProtectedRoute>} />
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
            <Route path="/admin/login" element={<Navigate to="/signin" replace />} />
            <Route path="/admin" element={<ProtectedRoute adminOnly><AdminPanel /></ProtectedRoute>} />
          </Routes>
          <ConditionalChatbot />
        </div>
      </Router>
    </AuthProvider>
  );
}

export default App;
