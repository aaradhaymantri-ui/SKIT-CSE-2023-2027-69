import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import "../styles/Signin.css";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { useAuth } from "../auth/AuthContext";

const Signin = () => {
  const navigate = useNavigate(); // hook to redirect
  const { signIn } = useAuth();
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [formData, setFormData] = useState({
    email: "",
    password: "",
    portal: "student",
  });

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const selectPortal = (portal) => {
    setError("");
    setFormData((prev) => ({ ...prev, portal }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const user = await signIn(formData.email, formData.password, formData.portal);
      if (user.role === "teacher") {
        navigate("/teacher-dashboard");
      } else if (user.role === "admin") {
        navigate(formData.portal === "teacher" ? "/teacher-dashboard" : "/admin");
      } else {
        navigate("/dashboard");
      }
    } catch (err) {
      console.error("Error during signin:", err);
      setError(err.message || "Something went wrong!");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="signin-container">
      <AnimatedBackground />
      <form className="signin-form" onSubmit={handleSubmit}>
        <h2>Sign In</h2>
        <div className="role-toggle-grid" role="radiogroup" aria-label="Sign in account type">
          <button
            type="button"
            role="radio"
            aria-checked={formData.portal === "student"}
            className={`role-option-btn ${formData.portal === "student" ? "active" : ""}`}
            onClick={() => selectPortal("student")}
          >
            <span aria-hidden="true">🎓</span> Student
          </button>
          <button
            type="button"
            role="radio"
            aria-checked={formData.portal === "teacher"}
            className={`role-option-btn ${formData.portal === "teacher" ? "active" : ""}`}
            onClick={() => selectPortal("teacher")}
          >
            <span aria-hidden="true">👩‍🏫</span> Teacher
          </button>
        </div>
        {error && (
          <p role="alert" className="mb-3 rounded-lg bg-red-900/60 p-2.5 text-sm text-red-100">
            {error}
          </p>
        )}

        <label>Email</label>
        <input
          type="email"
          name="email"
          placeholder="Enter your email"
          value={formData.email}
          onChange={handleChange}
          required
        />

        <label>Password</label>
        <input
          type="password"
          name="password"
          placeholder="Enter your password"
          value={formData.password}
          onChange={handleChange}
          required
        />

        <button type="submit" disabled={submitting}>
          {submitting ? "Signing In…" : "Sign In"}
        </button>

        <p className="link-text">
          <Link to="/recover">Forgot password? Recover account</Link>
        </p>

        <p className="link-text">
          Don't have an account? <Link to="/signup">Sign Up</Link>
        </p>
      </form>
    </div>
  );
};

export default Signin;
