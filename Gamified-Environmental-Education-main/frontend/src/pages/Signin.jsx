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
  });

  const handleChange = (e) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const user = await signIn(formData.email, formData.password);
      navigate(user.role === "admin" ? "/admin" : "/dashboard");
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
