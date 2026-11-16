// ========================================
// VOICEVISION — SHARED DETAIL CONTENT
// ========================================
// Building blocks shared by the Showcase and Services detail dialogs so
// both sections render identical typography, spacing and list styling.

import React from 'react';

export interface DetailStep {
  title: string;
  description: string;
}

/** Grid of short capability statements. */
export function DetailFeatures({ items }: { items: string[] }) {
  return (
    <ul className="detail-features">
      {items.map((item) => (
        <li key={item} className="detail-feature">
          <span className="detail-feature-dot" aria-hidden="true" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

/** Numbered "how it works" sequence. */
export function DetailSteps({ steps }: { steps: DetailStep[] }) {
  return (
    <ol className="detail-steps">
      {steps.map((step, i) => (
        <li key={step.title} className="detail-step">
          <span className="detail-step-number">{i + 1}</span>
          <div>
            <h5 className="detail-step-title">{step.title}</h5>
            <p className="detail-step-text">{step.description}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

/** Bordered card holding a bulleted list. */
export function DetailListCard({ title, items }: { title: string; items: string[] }) {
  return (
    <section className="detail-section detail-section--card">
      <h4 className="detail-heading">{title}</h4>
      <ul className="detail-list">
        {items.map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </section>
  );
}

/** Highlighted accuracy / integration note. */
export function DetailNote({ title, body }: { title: string; body: string }) {
  return (
    <div className="detail-note">
      <strong>{title}</strong>
      <span>{body}</span>
    </div>
  );
}

/** Closing call-to-action row. */
export function DetailCta({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <div className="detail-cta">
      <button type="button" className="vv-btn vv-btn--primary vv-btn--lg" onClick={onClick}>
        <span className="btn-text">{label}</span>
        <svg
          className="btn-arrow"
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M5 12h14M12 5l7 7-7 7" />
        </svg>
      </button>
    </div>
  );
}
