"use client";

export type MascotState = "idle" | "thinking" | "analyzing" | "talking" | "done";

export function Mascot({ state = "idle", small = false }: { state?: MascotState; small?: boolean }) {
  const size = small ? 72 : 120;
  const eyeOpen = state === "thinking" || state === "analyzing" || state === "talking" || state === "done";
  return (
    <div
      className={`mascot ${state === "thinking" || state === "analyzing" ? "thinking" : ""} ${state === "talking" ? "talking" : ""}`}
      style={{ width: size, height: size }}
      aria-label={`Asistente ${state}`}
    >
      <svg viewBox="0 0 120 120" role="img" style={{ width: size, height: size }}>
        <ellipse className="shadow" cx="60" cy="108" rx="32" ry="6" fill="#2a2040" opacity="0.22" />
        <g className="floaty">
          <g className="head">
            <path d="M34 42c0-16 12-27 26-27s26 11 26 27v27c0 18-12 29-26 29S34 87 34 69V42Z" fill="url(#body)" />
            <path d="M38 35c3-12 11-18 22-18s19 6 22 18c-6-5-13-8-22-8s-16 3-22 8Z" fill="#9b7cf2" opacity="0.55" />
            <ellipse cx="45" cy="58" rx="5.5" ry="7" fill="#fff" />
            <ellipse cx="75" cy="58" rx="5.5" ry="7" fill="#fff" />
            <g className="blink">
              {eyeOpen ? (
                <>
                  <circle cx="46" cy="59" r="3.2" fill="#1e162b" />
                  <circle cx="74" cy="59" r="3.2" fill="#1e162b" />
                </>
              ) : (
                <>
                  <path d="M41 58q4 5 8 0" stroke="#1e162b" strokeWidth="2.4" fill="none" strokeLinecap="round" />
                  <path d="M69 58q4 5 8 0" stroke="#1e162b" strokeWidth="2.4" fill="none" strokeLinecap="round" />
                </>
              )}
            </g>
            <circle cx="37" cy="70" r="4" fill="#ff9fbd" opacity="0.55" />
            <circle cx="83" cy="70" r="4" fill="#ff9fbd" opacity="0.55" />
            <g className="mouth">
              {state === "talking" ? (
                <ellipse cx="60" cy="76" rx="5" ry="4" fill="#1e162b" />
              ) : state === "done" ? (
                <path d="M53 74q7 8 14 0" stroke="#1e162b" strokeWidth="2.6" fill="none" strokeLinecap="round" />
              ) : state === "thinking" || state === "analyzing" ? (
                <path d="M55 76q5 -3 10 0" stroke="#1e162b" strokeWidth="2.4" fill="none" strokeLinecap="round" />
              ) : (
                <path d="M55 75q5 4 10 0" stroke="#1e162b" strokeWidth="2.4" fill="none" strokeLinecap="round" />
              )}
            </g>
            {state === "analyzing" && (
              <>
                <circle cx="96" cy="30" r="4" fill="#79c45c" />
                <circle cx="104" cy="20" r="2.5" fill="#79c45c" opacity="0.7" />
              </>
            )}
            <ellipse cx="41" cy="96" rx="8" ry="5" fill="#8a67e8" />
            <ellipse cx="79" cy="96" rx="8" ry="5" fill="#8a67e8" />
          </g>
        </g>
        <defs>
          <linearGradient id="body" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#a98bfa" />
            <stop offset="100%" stopColor="#7952d9" />
          </linearGradient>
        </defs>
      </svg>
    </div>
  );
}
