import React, { useEffect, useRef } from "react";
import { useTheme } from "../context/ThemeContext";

function setupCanvas(canvas, height) {
  const rect = canvas.getBoundingClientRect();
  const width = Math.max(280, Math.floor(rect.width || 520));
  const dpr = window.devicePixelRatio || 1;
  canvas.width = Math.floor(width * dpr);
  canvas.height = Math.floor(height * dpr);
  canvas.style.height = `${height}px`;
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, width, height };
}

function drawBarChart(canvas, topics, isDark) {
  if (!canvas) return;
  const { ctx, width, height } = setupCanvas(canvas, 260);
  const textColor = isDark ? "#e2e8f0" : "#1e293b";
  const mutedColor = isDark ? "#94a3b8" : "#64748b";
  const gridColor = isDark ? "rgba(148,163,184,0.18)" : "rgba(15,23,42,0.08)";

  ctx.clearRect(0, 0, width, height);
  ctx.font = "12px system-ui, -apple-system, sans-serif";

  if (!topics || topics.length === 0) {
    ctx.fillStyle = mutedColor;
    ctx.textAlign = "center";
    ctx.fillText("Complete a quiz to view topic-wise accuracy on Canvas.", width / 2, height / 2);
    return;
  }

  const pad = { top: 24, right: 16, bottom: 58, left: 42 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  // Horizontal grid lines (0, 25, 50, 75, 100)
  for (let pct = 0; pct <= 100; pct += 25) {
    const y = pad.top + plotH - (pct / 100) * plotH;
    ctx.strokeStyle = gridColor;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();

    ctx.fillStyle = mutedColor;
    ctx.textAlign = "right";
    ctx.fillText(`${pct}%`, pad.left - 6, y + 4);
  }

  // 70% mastery threshold dashed line
  const y70 = pad.top + plotH - 0.7 * plotH;
  ctx.save();
  ctx.setLineDash([5, 4]);
  ctx.strokeStyle = "#f59e0b";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(pad.left, y70);
  ctx.lineTo(width - pad.right, y70);
  ctx.stroke();
  ctx.restore();

  const items = topics.slice(0, 8);
  const slotW = plotW / items.length;
  const barW = Math.min(38, Math.max(14, slotW * 0.56));

  items.forEach((t, idx) => {
    const acc = Math.max(0, Math.min(100, Number(t.accuracy || 0)));
    const barH = (acc / 100) * plotH;
    const x = pad.left + idx * slotW + (slotW - barW) / 2;
    const y = pad.top + plotH - barH;

    const grad = ctx.createLinearGradient(0, y, 0, pad.top + plotH);
    if (acc >= 70) {
      grad.addColorStop(0, "#10b981");
      grad.addColorStop(1, "#06b6d4");
    } else {
      grad.addColorStop(0, "#f59e0b");
      grad.addColorStop(1, "#ef4444");
    }

    ctx.fillStyle = grad;
    const radius = Math.min(6, barW / 2, barH / 2);
    ctx.beginPath();
    ctx.moveTo(x, pad.top + plotH);
    ctx.lineTo(x, y + radius);
    ctx.quadraticCurveTo(x, y, x + radius, y);
    ctx.lineTo(x + barW - radius, y);
    ctx.quadraticCurveTo(x + barW, y, x + barW, y + radius);
    ctx.lineTo(x + barW, pad.top + plotH);
    ctx.closePath();
    ctx.fill();

    ctx.fillStyle = textColor;
    ctx.textAlign = "center";
    ctx.font = "bold 11px system-ui, -apple-system, sans-serif";
    ctx.fillText(`${Math.round(acc)}%`, x + barW / 2, Math.max(12, y - 6));

    const label = (t.categoryName || t.category || "").split(" ")[0].slice(0, 10);
    ctx.fillStyle = mutedColor;
    ctx.font = "11px system-ui, -apple-system, sans-serif";
    ctx.save();
    ctx.translate(x + barW / 2, pad.top + plotH + 12);
    ctx.rotate(-0.35);
    ctx.textAlign = "right";
    ctx.fillText(label, 6, 8);
    ctx.restore();
  });
}

function drawProgressChart(canvas, topics, attempts, isDark) {
  if (!canvas) return;
  const { ctx, width, height } = setupCanvas(canvas, 260);
  const textColor = isDark ? "#e2e8f0" : "#1e293b";
  const mutedColor = isDark ? "#94a3b8" : "#64748b";
  const gridColor = isDark ? "rgba(148,163,184,0.18)" : "rgba(15,23,42,0.08)";

  ctx.clearRect(0, 0, width, height);
  ctx.font = "12px system-ui, -apple-system, sans-serif";

  const hasAttempts = Array.isArray(attempts) && attempts.length > 0;
  const series = hasAttempts
    ? [...attempts].slice(0, 12).reverse().map((a, idx) => ({
        label: a.levelNumber ? `L${a.levelNumber}` : `#${idx + 1}`,
        value: Number(a.scorePercentage || 0),
      }))
    : (topics || []).slice(0, 8).map((t) => ({
        label: (t.categoryName || t.category || "").split(" ")[0].slice(0, 8),
        value: Number(t.avgScore || 0),
      }));

  if (series.length === 0) {
    ctx.fillStyle = mutedColor;
    ctx.textAlign = "center";
    ctx.fillText("No quiz progress data recorded yet.", width / 2, height / 2);
    return;
  }

  const pad = { top: 24, right: 20, bottom: 44, left: 42 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  for (let pct = 0; pct <= 100; pct += 25) {
    const y = pad.top + plotH - (pct / 100) * plotH;
    ctx.strokeStyle = gridColor;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();

    ctx.fillStyle = mutedColor;
    ctx.textAlign = "right";
    ctx.fillText(`${pct}%`, pad.left - 6, y + 4);
  }

  const points = series.map((item, idx) => {
    const x =
      series.length === 1
        ? pad.left + plotW / 2
        : pad.left + (idx / (series.length - 1)) * plotW;
    const y = pad.top + plotH - (Math.max(0, Math.min(100, item.value)) / 100) * plotH;
    return { x, y, ...item };
  });

  // Area fill under line
  if (points.length > 1) {
    const areaGrad = ctx.createLinearGradient(0, pad.top, 0, pad.top + plotH);
    areaGrad.addColorStop(0, "rgba(16,185,129,0.28)");
    areaGrad.addColorStop(1, "rgba(6,182,212,0.02)");
    ctx.fillStyle = areaGrad;
    ctx.beginPath();
    ctx.moveTo(points[0].x, pad.top + plotH);
    points.forEach((pt) => ctx.lineTo(pt.x, pt.y));
    ctx.lineTo(points[points.length - 1].x, pad.top + plotH);
    ctx.closePath();
    ctx.fill();

    // Line stroke
    ctx.strokeStyle = "#10b981";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    points.forEach((pt, idx) => {
      if (idx === 0) ctx.moveTo(pt.x, pt.y);
      else ctx.lineTo(pt.x, pt.y);
    });
    ctx.stroke();
  }

  points.forEach((pt) => {
    ctx.fillStyle = "#06b6d4";
    ctx.beginPath();
    ctx.arc(pt.x, pt.y, 4.5, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = isDark ? "#0f172a" : "#ffffff";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    ctx.fillStyle = textColor;
    ctx.textAlign = "center";
    ctx.font = "bold 11px system-ui, -apple-system, sans-serif";
    ctx.fillText(`${Math.round(pt.value)}%`, pt.x, Math.max(12, pt.y - 9));

    ctx.fillStyle = mutedColor;
    ctx.font = "11px system-ui, -apple-system, sans-serif";
    ctx.fillText(pt.label, pt.x, pad.top + plotH + 18);
  });
}

export default function CanvasAnalyticsCharts({ topics = [], attempts = null, forceDark = false }) {
  const accuracyCanvasRef = useRef(null);
  const progressCanvasRef = useRef(null);
  const { theme } = useTheme();
  const isDark = forceDark || theme === "dark";

  useEffect(() => {
    const renderAll = () => {
      drawBarChart(accuracyCanvasRef.current, topics, isDark);
      drawProgressChart(progressCanvasRef.current, topics, attempts, isDark);
    };
    renderAll();
    window.addEventListener("resize", renderAll);
    return () => window.removeEventListener("resize", renderAll);
  }, [topics, attempts, isDark]);

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div
        className="rounded-2xl p-4"
        style={{
          background: isDark ? "rgba(15,23,42,0.7)" : "rgba(16,185,129,0.04)",
          border: "1px solid var(--border-subtle)",
        }}
      >
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-bold">Topic-Wise Accuracy (Canvas)</h3>
          <span className="text-xs" style={{ color: isDark ? "#fbbf24" : "#b45309" }}>
            --- 70% Focus Line
          </span>
        </div>
        <canvas
          ref={accuracyCanvasRef}
          aria-label="Topic-wise quiz accuracy chart"
          className="w-full block"
        />
      </div>

      <div
        className="rounded-2xl p-4"
        style={{
          background: isDark ? "rgba(15,23,42,0.7)" : "rgba(6,182,212,0.04)",
          border: "1px solid var(--border-subtle)",
        }}
      >
        <div className="mb-2 flex items-center justify-between">
          <h3 className="text-sm font-bold">
            {attempts ? "Recent Quiz Score Progress (Canvas)" : "Average Score by Topic (Canvas)"}
          </h3>
          <span className="text-xs" style={{ color: isDark ? "#94a3b8" : "var(--muted)" }}>
            0% – 100%
          </span>
        </div>
        <canvas
          ref={progressCanvasRef}
          aria-label="Quiz progress chart"
          className="w-full block"
        />
      </div>
    </div>
  );
}
