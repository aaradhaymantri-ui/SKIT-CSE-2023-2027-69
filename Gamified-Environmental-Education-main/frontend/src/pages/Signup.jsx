import React, { useCallback, useEffect, useRef, useState } from "react";
import "../styles/Signup.css";
import { Link } from "react-router-dom";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL } from "../auth/api";
import { getSupabaseClient } from "../auth/supabase";

const PENDING_SIGNUP_KEY = "ecoquest-pending-signup";
const VERIFIED_TOKEN_HANDOFF_KEY = "ecoquest-verified-signup-token";
const VERIFICATION_CHANNEL = "ecoquest-signup-verification";
const HANDOFF_TTL_MS = 5 * 60 * 1000;
const phonePattern = /^\+91[6-9]\d{9}$/;
const emailPattern = new RegExp(
  "^[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\\.)+[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$",
  "u"
);

function isEmailDeliveryError(error) {
  return (
    error?.status >= 500 ||
    /error sending (confirmation|magic link) email/i.test(error?.message || "")
  );
}

function getEmailSendErrorMessage(error) {
  if (/failed to fetch|network error/i.test(error?.message || "")) {
    return "Could not reach the configured Supabase project to send your verification email. Check VITE_SUPABASE_URL in the repository-root .env.local and make sure that project is active.";
  }
  if (
    error?.status === 429 ||
    error?.code === "over_email_send_rate_limit" ||
    /rate limit|only request this after/i.test(error?.message || "")
  ) {
    return error?.message && /after \d+ seconds/i.test(error.message)
      ? error.message
      : "Supabase's email limit has been reached. Wait before requesting another verification email.";
  }
  if (isEmailDeliveryError(error)) {
    const rawDetail =
      error?.message && error.message.trim() !== "{}"
        ? error.message.trim()
        : error?.status
          ? `HTTP ${error.status}`
          : "";
    const detail = rawDetail ? ` (${rawDetail})` : "";
    return `Supabase could not send the verification email${detail}. In Supabase Dashboard -> Authentication -> SMTP Settings, configure a working Custom SMTP sender for external emails or verify the recipient is an authorized Supabase project member.`;
  }
  return error?.message || "Unable to send the verification email. Please try again.";
}

function getUrlAuthError() {
  const hashParams = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  const searchParams = new URLSearchParams(window.location.search);
  return (
    hashParams.get("error_description") ||
    searchParams.get("error_description") ||
    hashParams.get("error") ||
    searchParams.get("error") ||
    ""
  );
}

function clearAuthParamsFromUrl() {
  if (window.location.hash || window.location.search) {
    window.history.replaceState(null, "", window.location.pathname);
  }
}

function publishVerificationHandoff(email, accessToken) {
  const normalizedEmail = email.trim().toLowerCase();
  const payload = {
    email: normalizedEmail,
    accessToken,
    expiresAt: Date.now() + HANDOFF_TTL_MS,
  };
  try {
    localStorage.setItem(VERIFIED_TOKEN_HANDOFF_KEY, JSON.stringify(payload));
  } catch {
    // Ignore storage quota or private browsing errors.
  }
  if (typeof BroadcastChannel !== "undefined") {
    const channel = new BroadcastChannel(VERIFICATION_CHANNEL);
    channel.postMessage({
      type: "ecoquest-email-verified",
      email: normalizedEmail,
      accessToken,
    });
    channel.close();
  }
}

function consumeVerificationHandoff(expectedEmail) {
  try {
    const raw = localStorage.getItem(VERIFIED_TOKEN_HANDOFF_KEY);
    if (!raw) return "";
    const parsed = JSON.parse(raw);
    if (!parsed?.expiresAt || parsed.expiresAt <= Date.now()) {
      localStorage.removeItem(VERIFIED_TOKEN_HANDOFF_KEY);
      return "";
    }
    if (
      parsed.accessToken &&
      parsed.email?.trim().toLowerCase() === expectedEmail.trim().toLowerCase()
    ) {
      localStorage.removeItem(VERIFIED_TOKEN_HANDOFF_KEY);
      return parsed.accessToken;
    }
  } catch {
    localStorage.removeItem(VERIFIED_TOKEN_HANDOFF_KEY);
  }
  return "";
}

const Signup = () => {
  const [step, setStep] = useState("details");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [nameWarning, setNameWarning] = useState("");
  const [phoneWarning, setPhoneWarning] = useState("");
  const [emailWarning, setEmailWarning] = useState("");
  const [verifiedAccessToken, setVerifiedAccessToken] = useState("");
  const [verificationMethod, setVerificationMethod] = useState("signup");
  const [isBusy, setIsBusy] = useState(false);
  const [formData, setFormData] = useState({
    name: "",
    phone: "",
    email: "",
    password: "",
    confirmPassword: "",
    accountType: "student",
    teacherCode: "",
  });
  const formDataRef = useRef(formData);
  const stepRef = useRef(step);
  const creatingAccountRef = useRef(false);

  formDataRef.current = formData;
  stepRef.current = step;

  const createAccount = useCallback(async (accessToken, payload = formDataRef.current) => {
    if (creatingAccountRef.current) return;
    creatingAccountRef.current = true;
    try {
      let response;
      try {
        response = await fetch(`${API_URL}/signup`, {
          method: "POST",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${accessToken}`,
          },
          body: JSON.stringify({
            name: payload.name,
            phone: payload.phone.trim(),
            email: payload.email.trim().toLowerCase(),
            password: payload.password,
            accountType: payload.accountType || "student",
            ...(payload.accountType === "teacher" && payload.teacherCode?.trim()
              ? { teacherCode: payload.teacherCode.trim() }
              : {}),
          }),
        });
      } catch (networkErr) {
        if (/failed to fetch|network/i.test(networkErr?.message || "")) {
          throw new Error(
            `Could not reach the EcoQuest backend server at ${API_URL}. Make sure the Flask backend is running on port 5000, then click "Complete sign up" again.`
          );
        }
        throw networkErr;
      }

      const result = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(result.error || "Unable to create your account.");
      }

      sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      localStorage.removeItem(VERIFIED_TOKEN_HANDOFF_KEY);
      setStep("done");
      setMessage(result.message || "Signup successful.");
    } finally {
      creatingAccountRef.current = false;
    }
  }, []);

  const persistPendingSignup = (method, data = formData) => {
    setVerificationMethod(method);
    sessionStorage.setItem(
      PENDING_SIGNUP_KEY,
      JSON.stringify({ ...data, verificationMethod: method })
    );
  };

  useEffect(() => {
    let active = true;
    const rawPending = sessionStorage.getItem(PENDING_SIGNUP_KEY);
    let pending = null;

    if (rawPending) {
      try {
        const parsed = JSON.parse(rawPending);
        if (parsed?.email && parsed?.password) {
          pending = {
            name: parsed.name || "",
            phone: parsed.phone || "",
            email: parsed.email,
            password: parsed.password,
            confirmPassword: parsed.confirmPassword || parsed.password,
            accountType: parsed.accountType === "teacher" ? "teacher" : "student",
            teacherCode: parsed.teacherCode || "",
          };
          setFormData(pending);
          setVerificationMethod(parsed.verificationMethod === "otp" ? "otp" : "signup");
          setStep("verify");
        }
      } catch {
        sessionStorage.removeItem(PENDING_SIGNUP_KEY);
      }
    }

    const urlError = getUrlAuthError();
    if (urlError) {
      setError(urlError);
      clearAuthParamsFromUrl();
    }

    getSupabaseClient()
      .auth.getSession()
      .then(async ({ data }) => {
        if (!active) return;
        const session = data?.session;
        if (!session?.access_token || !session.user?.email_confirmed_at) {
          return;
        }

        clearAuthParamsFromUrl();
        const sessionEmail = session.user.email?.trim().toLowerCase() || "";

        if (pending && sessionEmail === pending.email.trim().toLowerCase()) {
          setIsBusy(true);
          try {
            setVerifiedAccessToken(session.access_token);
            await createAccount(session.access_token, pending);
          } catch (err) {
            if (active) {
              setStep("finish");
              setError(err.message || "Unable to create your account.");
            }
          } finally {
            if (active) setIsBusy(false);
          }
          return;
        }

        if (sessionEmail) {
          publishVerificationHandoff(sessionEmail, session.access_token);
          setStep("verified-elsewhere");
          setError("");
          setMessage(
            `Your email (${sessionEmail}) is verified. Return to your original Sign Up tab to finish creating your account.`
          );
        }
      })
      .catch(() => {
        // User can complete verification manually in the verify step.
      });

    return () => {
      active = false;
    };
  }, [createAccount]);

  useEffect(() => {
    let active = true;

    const completeFromCrossTab = async (verifiedEmail, accessToken) => {
      if (!active || stepRef.current !== "verify" || !accessToken) return;
      const currentPayload = formDataRef.current;
      if (verifiedEmail.trim().toLowerCase() !== currentPayload.email.trim().toLowerCase()) {
        return;
      }

      localStorage.removeItem(VERIFIED_TOKEN_HANDOFF_KEY);
      setVerifiedAccessToken(accessToken);
      setError("");
      setIsBusy(true);
      try {
        await createAccount(accessToken, currentPayload);
      } catch (err) {
        if (active) {
          setStep("finish");
          setError(err.message || "Unable to create your account.");
        }
      } finally {
        if (active) setIsBusy(false);
      }
    };

    const handleStorage = (event) => {
      if (event.key !== VERIFIED_TOKEN_HANDOFF_KEY || !event.newValue) return;
      try {
        const parsed = JSON.parse(event.newValue);
        if (parsed?.email && parsed?.accessToken) {
          completeFromCrossTab(parsed.email, parsed.accessToken);
        }
      } catch {
        // Ignore malformed storage values.
      }
    };

    window.addEventListener("storage", handleStorage);

    let channel;
    if (typeof BroadcastChannel !== "undefined") {
      channel = new BroadcastChannel(VERIFICATION_CHANNEL);
      channel.onmessage = (event) => {
        if (event.data?.type === "ecoquest-email-verified") {
          completeFromCrossTab(event.data.email || "", event.data.accessToken || "");
        }
      };
    }

    return () => {
      active = false;
      window.removeEventListener("storage", handleStorage);
      if (channel) channel.close();
    };
  }, [createAccount]);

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

  const sendOtpVerificationLink = async (
    supabase,
    normalizedEmail,
    redirectTo,
    { shouldCreateUser = false } = {}
  ) => {
    const { error: otpError } = await supabase.auth.signInWithOtp({
      email: normalizedEmail,
      options: {
        shouldCreateUser,
        emailRedirectTo: redirectTo,
      },
    });
    if (otpError) throw otpError;
    persistPendingSignup("otp");
    setStep("verify");
    setMessage(
      `A verification link was sent to ${normalizedEmail}. Open the link in your email, then click "I've Verified My Email" below.`
    );
  };

  const sendVerificationEmail = async () => {
    setMessage("");
    setError("");
    setIsBusy(true);

    const normalizedEmail = formData.email.trim().toLowerCase();
    const redirectTo = `${window.location.origin}/signup`;
    const supabase = getSupabaseClient();

    try {
      const { data, error: signUpError } = await supabase.auth.signUp({
        email: normalizedEmail,
        password: formData.password,
        options: {
          emailRedirectTo: redirectTo,
          data: {
            full_name: formData.name.trim(),
            phone: formData.phone.trim(),
          },
        },
      });

      const alreadyRegistered =
        Boolean(signUpError && /already registered/i.test(signUpError.message || "")) ||
        (!signUpError && Array.isArray(data?.user?.identities) && data.user.identities.length === 0);

      if (signUpError && !alreadyRegistered) {
        if (isEmailDeliveryError(signUpError)) {
          await sendOtpVerificationLink(supabase, normalizedEmail, redirectTo, {
            shouldCreateUser: true,
          });
          return;
        }
        throw signUpError;
      }

      if (alreadyRegistered) {
        const { data: signInData, error: signInErr } = await supabase.auth.signInWithPassword({
          email: normalizedEmail,
          password: formData.password,
        });
        if (!signInErr && signInData.session?.access_token && signInData.session.user?.email_confirmed_at) {
          setVerifiedAccessToken(signInData.session.access_token);
          await createAccount(signInData.session.access_token, formData);
          return;
        }

        if (/email not confirmed/i.test(signInErr?.message || "")) {
          const { error: resendErr } = await supabase.auth.resend({
            type: "signup",
            email: normalizedEmail,
            options: { emailRedirectTo: redirectTo },
          });
          if (resendErr) {
            if (isEmailDeliveryError(resendErr)) {
              await sendOtpVerificationLink(supabase, normalizedEmail, redirectTo, {
                shouldCreateUser: true,
              });
              return;
            }
            throw resendErr;
          }
          persistPendingSignup("signup");
          setStep("verify");
          setMessage(
            `A verification link was sent to ${normalizedEmail}. Open the link in your email, then click "I've Verified My Email" below.`
          );
          return;
        }

        await sendOtpVerificationLink(supabase, normalizedEmail, redirectTo);
        return;
      }

      if (data.session?.access_token && data.session.user?.email_confirmed_at) {
        setVerifiedAccessToken(data.session.access_token);
        await createAccount(data.session.access_token, formData);
        return;
      }

      persistPendingSignup("signup");
      setStep("verify");
      setMessage(
        `A verification link was sent to ${normalizedEmail}. Click the link in your email, then click "I've Verified My Email" below.`
      );
    } catch (err) {
      console.error("Unable to send verification email:", err);
      setError(getEmailSendErrorMessage(err));
    } finally {
      setIsBusy(false);
    }
  };

  const resendVerificationEmail = async () => {
    setMessage("");
    setError("");
    setIsBusy(true);
    const normalizedEmail = formData.email.trim().toLowerCase();
    const redirectTo = `${window.location.origin}/signup`;
    const supabase = getSupabaseClient();
    try {
      if (verificationMethod === "otp") {
        await sendOtpVerificationLink(supabase, normalizedEmail, redirectTo, {
          shouldCreateUser: true,
        });
        setMessage(`Verification email resent to ${normalizedEmail}.`);
        return;
      }

      const { error: resendError } = await supabase.auth.resend({
        type: "signup",
        email: normalizedEmail,
        options: { emailRedirectTo: redirectTo },
      });
      if (resendError) {
        if (isEmailDeliveryError(resendError)) {
          await sendOtpVerificationLink(supabase, normalizedEmail, redirectTo, {
            shouldCreateUser: true,
          });
          setMessage(`Verification email resent to ${normalizedEmail}.`);
          return;
        }
        throw resendError;
      }
      setMessage(`Verification email resent to ${normalizedEmail}.`);
    } catch (err) {
      console.error("Unable to resend verification email:", err);
      setError(getEmailSendErrorMessage(err));
    } finally {
      setIsBusy(false);
    }
  };

  const confirmEmailVerified = async () => {
    setMessage("");
    setError("");
    setIsBusy(true);
    const normalizedEmail = formData.email.trim().toLowerCase();
    const supabase = getSupabaseClient();

    try {
      let accessToken = verifiedAccessToken || consumeVerificationHandoff(normalizedEmail);

      if (!accessToken) {
        const { data: sessionData } = await supabase.auth.getSession();
        const session = sessionData?.session;
        if (
          session?.access_token &&
          session.user?.email_confirmed_at &&
          session.user.email?.trim().toLowerCase() === normalizedEmail
        ) {
          accessToken = session.access_token;
        }
      }

      if (!accessToken) {
        const { data: signInData, error: signInError } = await supabase.auth.signInWithPassword({
          email: normalizedEmail,
          password: formData.password,
        });
        if (signInError) {
          if (/email not confirmed/i.test(signInError.message || "")) {
            throw new Error("Your email is not verified yet. Open the verification link in your inbox first, then try again.");
          }
          if (verificationMethod === "otp" || /invalid login credentials/i.test(signInError.message || "")) {
            throw new Error(
              "Your email verification has not been detected in this browser yet. Open the verification link in this browser, or resend the verification email."
            );
          }
          throw signInError;
        }
        if (signInData.session?.access_token && signInData.session.user?.email_confirmed_at) {
          accessToken = signInData.session.access_token;
        }
      }

      if (!accessToken) {
        throw new Error("Your email is not verified yet. Open the verification link in your inbox first, then try again.");
      }

      setVerifiedAccessToken(accessToken);
      setStep("finish");
      await createAccount(accessToken, formData);
    } catch (err) {
      console.error("Unable to verify email status:", err);
      setError(err.message || "Unable to confirm email verification. Please try again.");
    } finally {
      setIsBusy(false);
    }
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

      await sendVerificationEmail();
      return;
    }

    if (step === "verify") {
      await confirmEmailVerified();
      return;
    }

    if (step === "finish" && verifiedAccessToken) {
      setIsBusy(true);
      try {
        await createAccount(verifiedAccessToken, formData);
      } catch (err) {
        console.error("Unable to finish signup:", err);
        setError(err.message || "Unable to create your account. Please try again.");
      } finally {
        setIsBusy(false);
      }
    }
  };

  const resetToDetails = () => {
    sessionStorage.removeItem(PENDING_SIGNUP_KEY);
    localStorage.removeItem(VERIFIED_TOKEN_HANDOFF_KEY);
    setVerifiedAccessToken("");
    setVerificationMethod("signup");
    setError("");
    setMessage("");
    setStep("details");
  };

  return (
    <div className="signup-container">
      <AnimatedBackground />
      <form className="signup-form" onSubmit={handleSubmit}>
        <h2>{step === "verify" ? "Verify your email" : step === "verified-elsewhere" ? "Email verified" : "Sign Up"}</h2>
        {message && <p className="signup-feedback" role="status">{message}</p>}
        {error && <p className="signup-feedback signup-feedback-error" role="alert">{error}</p>}

        {step === "details" && (
          <fieldset disabled={isBusy}>
            <div className="role-toggle-grid" role="radiogroup" aria-label="Sign up account type">
              <button
                type="button"
                role="radio"
                aria-checked={formData.accountType === "student"}
                className={`role-option-btn ${formData.accountType === "student" ? "active" : ""}`}
                onClick={() => setFormData((current) => ({ ...current, accountType: "student", teacherCode: "" }))}
              >
                <span aria-hidden="true">🎓</span> Student
              </button>
              <button
                type="button"
                role="radio"
                aria-checked={formData.accountType === "teacher"}
                className={`role-option-btn ${formData.accountType === "teacher" ? "active" : ""}`}
                onClick={() => setFormData((current) => ({ ...current, accountType: "teacher" }))}
              >
                <span aria-hidden="true">👩‍🏫</span> Teacher
              </button>
            </div>

            {formData.accountType === "teacher" && (
              <div className="signup-teacher-box">
                <input
                  type="text"
                  name="teacherCode"
                  placeholder="Teacher Access Code (optional — blank requests admin approval)"
                  value={formData.teacherCode}
                  onChange={handleChange}
                  maxLength="64"
                />
                <p className="signup-teacher-hint">
                  Enter your school&apos;s Teacher Access Code for instant Teacher Dashboard access, or leave it blank to request admin approval.
                </p>
              </div>
            )}

            <input type="text" name="name" placeholder="Full Name" value={formData.name} onChange={handleChange} title="Enter a name using letters, spaces, apostrophes, periods, or hyphens" maxLength="100" aria-invalid={Boolean(nameWarning)} aria-describedby={nameWarning ? "signup-name-warning" : undefined} required />
            {nameWarning && <p className="signup-field-warning" id="signup-name-warning" role="alert">{nameWarning}</p>}

            <input type="tel" name="phone" placeholder="Indian mobile number (for example, +919876543210)" value={formData.phone} onChange={handleChange} inputMode="tel" pattern="\+91[6-9][0-9]{9}" maxLength="13" title="Enter a 10-digit Indian mobile number with the +91 country code" aria-invalid={Boolean(phoneWarning)} aria-describedby={phoneWarning ? "signup-phone-warning" : undefined} required />
            {phoneWarning && <p className="signup-field-warning" id="signup-phone-warning" role="alert">{phoneWarning}</p>}

            <input type="email" name="email" placeholder="Email" value={formData.email} onChange={handleChange} maxLength="100" title="Enter a valid email address" aria-invalid={Boolean(emailWarning)} aria-describedby={emailWarning ? "signup-email-warning" : undefined} required />
            {emailWarning && <p className="signup-field-warning" id="signup-email-warning" role="alert">{emailWarning}</p>}

            <input type="password" name="password" placeholder="Password (8–128 characters)" value={formData.password} onChange={handleChange} minLength="8" maxLength="128" required />
            <input type="password" name="confirmPassword" placeholder="Confirm Password" value={formData.confirmPassword} onChange={handleChange} required />

            <button type="submit" disabled={isBusy}>{isBusy ? "Sending verification email…" : "Verify Email"}</button>
          </fieldset>
        )}

        {step === "verify" && (
          <>
            <p className="signup-otp-instructions">
              Check your inbox at <strong>{formData.email}</strong> and click the verification link, then click below to finish creating your account.
            </p>
            <button type="submit" disabled={isBusy}>{isBusy ? "Checking verification…" : "I've Verified My Email"}</button>
            <button type="button" className="signup-secondary-button" onClick={resendVerificationEmail} disabled={isBusy}>Resend verification email</button>
            <button
              type="button"
              className="signup-secondary-button"
              onClick={resetToDetails}
              disabled={isBusy}
            >
              Change signup details
            </button>
          </>
        )}

        {step === "verified-elsewhere" && (
          <button
            type="button"
            className="signup-secondary-button"
            onClick={resetToDetails}
          >
            Start a new sign up
          </button>
        )}

        {step === "finish" && (
          <>
            <p className="signup-otp-instructions">Your email is verified. Complete account creation below.</p>
            <button type="submit" disabled={isBusy}>{isBusy ? "Creating account…" : "Complete sign up"}</button>
          </>
        )}

        <p>Already have an account? <Link to="/signin">Sign in</Link></p>
      </form>
    </div>
  );
};

export default Signup;
