import React, { useState } from "react";
import "../styles/Signup.css";
import { Link } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL } from "../auth/api";
import { getSupabaseClient } from "../auth/supabase";

const phonePattern = /^\+91[6-9]\d{9}$/;
const emailPattern = new RegExp(
  "^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\\.)+[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$",
  "u"
);

function getOtpSendErrorMessage(error) {
  if (/failed to fetch|network error/i.test(error?.message || "")) {
    return "Could not reach the configured Supabase project to send your code. Check VITE_SUPABASE_URL in the repository-root .env.local and make sure that project is active.";
  }
  if (error?.status === 429 || /rate limit/i.test(error?.message || "")) {
    return "Supabase's email limit has been reached. Wait before requesting another code.";
  }
  if (
    error?.status >= 500 ||
    /error sending (confirmation|magic link) email/i.test(error?.message || "")
  ) {
    return "Supabase could not send the confirmation email. In Supabase, turn off Custom SMTP to use the built-in sender, or correct the SMTP settings and use a sender address authorized by your email provider. If the email limit was reached, wait before retrying.";
  }
  return error?.message || "Unable to send the verification code. Please try again.";
}

const Signup = () => {
  const [step, setStep] = useState("details");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [nameWarning, setNameWarning] = useState("");
  const [phoneWarning, setPhoneWarning] = useState("");
  const [emailWarning, setEmailWarning] = useState("");
  const [otp, setOtp] = useState("");
  const [verifiedAccessToken, setVerifiedAccessToken] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [formData, setFormData] = useState({
    name: "",
    phone: "",
    email: "",
    password: "",
    confirmPassword: "",
  });

  const handleChange = (e) => {
    if (e.target.name === "name") {
      const normalizedName = e.target.value.trim().replace(/\s+/g, " ");
      const validName = !normalizedName || /^[\p{L}]+(?:[ '\u2019.-][\p{L}]+)*$/u.test(normalizedName);
      setNameWarning(
        normalizedName && !validName
          ? "Name must use letters only (spaces, apostrophes, periods, and hyphens are okay)."
          : ""
      );
      e.target.setCustomValidity(validName ? "" : "Enter a name using letters, spaces, apostrophes, periods, or hyphens");
    } else if (e.target.name === "phone") {
      const phone = e.target.value.trim();
      const validPhone = !phone || phonePattern.test(phone);
      setPhoneWarning(phone && !validPhone ? "Enter a valid Indian mobile number in +91 format, such as +919876543210." : "");
      e.target.setCustomValidity(validPhone ? "" : "Enter a valid Indian mobile number in +91 format, such as +919876543210");
      setFormData((current) => ({ ...current, phone }));
      return;
    } else if (e.target.name === "email") {
      const normalizedEmail = e.target.value.trim().toLowerCase();
      const validEmail = !normalizedEmail || emailPattern.test(normalizedEmail);
      setEmailWarning(normalizedEmail && !validEmail ? "Enter an email in the format name@example.com." : "");
      e.target.setCustomValidity(validEmail ? "" : "Enter a valid email address");
      setFormData((current) => ({ ...current, email: e.target.value }));
      return;
    }

    setFormData((current) => ({ ...current, [e.target.name]: e.target.value }));
  };

  const sendOtp = async () => {
    setMessage("");
    setError("");
    setIsBusy(true);

    try {
      const { error: otpError } = await getSupabaseClient().auth.signInWithOtp({
        email: formData.email.trim().toLowerCase(),
        options: {
          shouldCreateUser: true,
          data: {
            full_name: formData.name.trim(),
            phone: formData.phone.trim(),
          },
        },
      });

      if (otpError) throw otpError;
      setOtp("");
      setStep("otp");
      setMessage(`A 6-digit verification code was sent to ${formData.email}.`);
    } catch (err) {
      console.error("Unable to send signup OTP:", err);
      setError(getOtpSendErrorMessage(err));
    } finally {
      setIsBusy(false);
    }
  };

  const createAccount = async (accessToken) => {
    const response = await fetch(`${API_URL}/signup`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${accessToken}`,
      },
      body: JSON.stringify({
        ...formData,
        email: formData.email.trim().toLowerCase(),
        phone: formData.phone.trim(),
      }),
    });

    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || "Unable to create your account.");
    }

    setStep("done");
    setMessage(result.message || "Signup successful.");
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setMessage("");
    setError("");

    if (step === "details") {
      const form = e.currentTarget;
      const email = form.elements.email.value.trim();
      const phone = form.elements.phone.value.trim();
      const validEmail = emailPattern.test(email);
      const validPhone = phonePattern.test(phone);
      setEmailWarning(validEmail ? "" : "Enter a valid email address.");
      setPhoneWarning(validPhone ? "" : "Enter a valid Indian mobile number in +91 format, such as +919876543210.");
      form.elements.email.setCustomValidity(validEmail ? "" : "Enter a valid email address");
      form.elements.phone.setCustomValidity(validPhone ? "" : "Enter a valid Indian mobile number in +91 format, such as +919876543210");

      if (!form.reportValidity()) return;
      if (formData.password !== formData.confirmPassword) {
        setError("Passwords do not match.");
        return;
      }

      await sendOtp();
      return;
    }

    if (step === "otp") {
      if (!/^\d{6}$/.test(otp)) {
        setError("Enter the 6-digit verification code.");
        return;
      }

      setIsBusy(true);
      try {
        const { data, error: otpError } = await getSupabaseClient().auth.verifyOtp({
          email: formData.email.trim().toLowerCase(),
          token: otp,
          type: "email",
        });

        if (otpError) throw otpError;
        if (!data.session?.access_token) {
          throw new Error("The verification succeeded but no access token was returned.");
        }

        setVerifiedAccessToken(data.session.access_token);
        setStep("finish");
        await createAccount(data.session.access_token);
      } catch (err) {
        console.error("Unable to verify signup OTP:", err);
        setError(err.message || "Unable to verify the code. Check it and try again.");
      } finally {
        setIsBusy(false);
      }
      return;
    }

    if (step === "finish" && verifiedAccessToken) {
      setIsBusy(true);
      try {
        await createAccount(verifiedAccessToken);
      } catch (err) {
        console.error("Unable to finish signup:", err);
        setError(err.message || "Unable to create your account. Please try again.");
      } finally {
        setIsBusy(false);
      }
    }
  };

  return (
    <div className="signup-container">
      <AnimatedBackground />
      <form className="signup-form" onSubmit={handleSubmit}>
        <h2>{step === "otp" ? "Verify your email" : "Sign Up"}</h2>
        {message && <p className="signup-feedback" role="status">{message}</p>}
        {error && <p className="signup-feedback signup-feedback-error" role="alert">{error}</p>}

        {step === "details" && (
          <fieldset disabled={isBusy}>
            <input type="text" name="name" placeholder="Full Name" value={formData.name} onChange={handleChange} title="Enter a name using letters, spaces, apostrophes, periods, or hyphens" maxLength="100" aria-invalid={Boolean(nameWarning)} aria-describedby={nameWarning ? "signup-name-warning" : undefined} required />
            {nameWarning && <p className="signup-field-warning" id="signup-name-warning" role="alert">{nameWarning}</p>}

            <input type="tel" name="phone" placeholder="Indian mobile number (for example, +919876543210)" value={formData.phone} onChange={handleChange} inputMode="tel" pattern="\+91[6-9][0-9]{9}" maxLength="13" title="Enter a 10-digit Indian mobile number with the +91 country code" aria-invalid={Boolean(phoneWarning)} aria-describedby={phoneWarning ? "signup-phone-warning" : undefined} required />
            {phoneWarning && <p className="signup-field-warning" id="signup-phone-warning" role="alert">{phoneWarning}</p>}

            <input type="email" name="email" placeholder="Email" value={formData.email} onChange={handleChange} maxLength="100" title="Enter a valid email address" aria-invalid={Boolean(emailWarning)} aria-describedby={emailWarning ? "signup-email-warning" : undefined} required />
            {emailWarning && <p className="signup-field-warning" id="signup-email-warning" role="alert">{emailWarning}</p>}

            <input type="password" name="password" placeholder="Password (8–128 characters)" value={formData.password} onChange={handleChange} minLength="8" maxLength="128" required />
            <input type="password" name="confirmPassword" placeholder="Confirm Password" value={formData.confirmPassword} onChange={handleChange} required />

            <button type="submit" disabled={isBusy}>{isBusy ? "Sending code…" : "Send verification code"}</button>
          </fieldset>
        )}

        {step === "otp" && (
          <>
            <p className="signup-otp-instructions">Enter the 6-digit code sent to {formData.email}.</p>
            <input
              type="text"
              name="otp"
              placeholder="6-digit verification code"
              value={otp}
              onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
              inputMode="numeric"
              autoComplete="one-time-code"
              pattern="[0-9]{6}"
              maxLength="6"
              aria-label="6-digit email verification code"
              required
            />
            <button type="submit" disabled={isBusy}>{isBusy ? "Verifying…" : "Verify code"}</button>
            <button type="button" className="signup-secondary-button" onClick={sendOtp} disabled={isBusy}>Resend code</button>
            <button type="button" className="signup-secondary-button" onClick={() => { setError(""); setMessage(""); setStep("details"); }} disabled={isBusy}>Change signup details</button>
          </>
        )}

        {step === "finish" && (
          <>
            <p className="signup-otp-instructions">Your email is verified. Complete account creation below.</p>
            <button type="submit" disabled={isBusy}>{isBusy ? "Creating account…" : "Complete sign up"}</button>
          </>
        )}

        {step === "done" && <p>Already have an account? <Link to="/signin">Sign in</Link></p>}
        {step !== "done" && <p>Already have an account? <Link to="/signin">Sign in</Link></p>}
      </form>
    </div>
  );
};

export default Signup;
