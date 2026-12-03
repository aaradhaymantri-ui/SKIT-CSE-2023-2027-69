import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import "../styles/Dashboard.css";
import MetricCard from "../components/MetricCard.jsx";
import FactBox from "../components/FactBox.jsx";
import AnimatedBackground from "../components/AnimatedBackground.jsx";
import { API_URL } from "../auth/api";

function App() {
  const [data, setData] = useState({
    temperature: null,
    humidity: null,
    aqi: null,
    uvIndex: 6,
    co2: 387,
    pH: 8.2
  });
  const [error, setError] = useState("");
  const [retryCount, setRetryCount] = useState(0);
  const navigate = useNavigate();

  useEffect(() => {
    const controller = new AbortController();

    async function loadDashboardData() {
      setError("");
      try {
        const response = await fetch(`${API_URL.replace(/\/+$/, "")}/`, {
          signal: controller.signal,
        });
        const result = await response.json();
        if (!response.ok) {
          throw new Error(result.error || "Failed to load environmental data.");
        }
        setData((current) => ({ ...current, ...result }));
      } catch (requestError) {
        if (requestError.name !== "AbortError") {
          setError(
            requestError.message === "Failed to fetch"
              ? "Could not connect to the environmental data service. Check that the backend is running and try again."
              : requestError.message
          );
        }
      }
    }

    loadDashboardData();
    return () => controller.abort();
  }, [retryCount]);

  return (
    <div className="app full-screen">
      <AnimatedBackground />

      <header className="dashboard-header">
        <button 
          className="back-button" 
          onClick={() => navigate("/")}
          aria-label="Back to home"
        >
          ← Back
        </button>
      </header>

      <main className="dashboard elevated-section">
        <h1 className="title">Environmental Dashboard</h1>
        <p className="subtitle">
          Monitor real-time environmental data and learn how to make a positive impact.
        </p>

        {error && (
          <div
            role="alert"
            className="mx-auto mb-6 max-w-2xl rounded-xl border border-red-200 bg-red-50 p-4 text-red-800"
          >
            <p>{error}</p>
            <button
              type="button"
              className="mt-3 rounded-lg bg-red-700 px-4 py-2 font-semibold text-white hover:bg-red-800"
              onClick={() => setRetryCount((count) => count + 1)}
            >
              Try again
            </button>
          </div>
        )}

        <div className="metrics-grid">
          <MetricCard
            color="#4CAF50"
            icon="🌬️"
            value={data.aqi ?? "--"}
            unit="AQI"
            title="Air Quality Index"
            desc="Good air quality. Great for outdoor activities!"
          />
          <MetricCard
            color="#ef4444"
            icon="🌡️"
            value={data.temperature !== null ? `${data.temperature}°` : "--"}
            unit="Celsius"
            title="Temperature"
            desc="Pleasant temperature with mild conditions."
          />
          <MetricCard
            color="#29B6F6"
            icon="💧"
            value={data.humidity ?? "--"}
            unit="%"
            title="Humidity Level"
            desc="Comfortable humidity levels for the season."
          />
          <MetricCard
            color="#f59e0b"
            icon="☀️"
            value={data.uvIndex ?? "--"}
            unit="Moderate"
            title="UV Index"
            desc="Moderate UV levels. Sun protection recommended."
          />
          <MetricCard
            color="#16a34a"
            icon="🌲"
            value={data.co2 ?? "--"}
            unit="ppm CO₂"
            title="Carbon Emissions"
            desc="Current atmospheric CO₂ concentration levels."
          />
          <MetricCard
            color="#0288D1"
            icon="🌊"
            value={data.pH ?? "--"}
            unit="pH Level"
            title="Water Quality Index"
            desc="Excellent water quality with optimal pH balance."
          />
        </div>

        <FactBox />
      </main>
    </div>
  );
}

export default App;
