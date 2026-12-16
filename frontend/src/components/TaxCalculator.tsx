"use client";

import { useState } from "react";
import { uiSound } from "@/lib/sound";

export function TaxCalculator() {
  const [base, setBase] = useState("");
  const [mode, setMode] = useState<"igv" | "ir">("igv");
  const [result, setResult] = useState<{ label: string; value: string }[] | null>(null);

  function calculate() {
    const value = Number(base);
    if (!Number.isFinite(value) || value < 0) {
      setResult([{ label: "Revisa el monto ingresado.", value: "" }]);
      return;
    }
    if (mode === "igv") {
      const igv = value * 0.18;
      setResult([
        { label: "Base", value: `S/ ${value.toFixed(2)}` },
        { label: "IGV (18%)", value: `S/ ${igv.toFixed(2)}` },
        { label: "Total", value: `S/ ${(value + igv).toFixed(2)}` },
      ]);
    } else {
      // estimación simple referencial; no reemplaza la norma vigente
      const estimated = value * 0.05;
      setResult([
        { label: "Base anual", value: `S/ ${value.toFixed(2)}` },
        { label: "Estimación referencial", value: `S/ ${estimated.toFixed(2)}` },
      ]);
    }
    uiSound.success();
  }

  return (
    <div className="page-panel panel">
      <div className="page-head">
        <h1>Calculadora tributaria</h1>
        <p>Una ayuda rápida para hacer cuentas. Confirma siempre la norma vigente en las fuentes oficiales.</p>
      </div>
      <div className="notice warn">
        Esta calculadora es una referencia sencilla. No reemplaza una declaración ni el criterio de un profesional.
      </div>

      <div style={{ marginTop: 18, maxWidth: 560 }}>
        <label className="field-label">¿Qué quieres calcular?</label>
        <select className="select" value={mode} onChange={(e) => setMode(e.target.value as "igv" | "ir")}>
          <option value="igv">IGV sobre una base</option>
          <option value="ir">Estimación simple de impuesto a la renta</option>
        </select>

        <label className="field-label" style={{ marginTop: 14 }}>Monto base (S/)</label>
        <input
          className="input"
          inputMode="decimal"
          value={base}
          onChange={(e) => setBase(e.target.value)}
          placeholder="Ejemplo: 1000"
        />

        <div className="form-actions">
          <button className="btn-primary" onClick={calculate}>Calcular</button>
          <button className="btn-secondary" onClick={() => { setBase(""); setResult(null); }}>Limpiar</button>
        </div>

        {result && (
          <div className="kpi-grid" style={{ marginTop: 18 }}>
            {result.map((r) => (
              <div className="kpi" key={r.label}>
                <div className="kpi-label">{r.label}</div>
                <div className="kpi-value">{r.value}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
