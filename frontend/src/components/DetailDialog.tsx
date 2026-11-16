// ========================================
// VOICEVISION — SHARED DETAIL DIALOG
// ========================================
// A reusable modal shell used by the Showcase and Services sections.
// It owns the portal, backdrop, close button, escape handling, body
// scroll-lock, focus trap and focus restoration so each section only
// has to supply its own content.

import React, { useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';

interface DetailDialogProps {
  /** Whether the dialog is currently visible. */
  open: boolean;
  /** Called when the dialog should close (backdrop, close button, Escape). */
  onClose: () => void;
  /** id of the element that labels the dialog. */
  labelledBy: string;
  /** Accessible label for the close button. */
  closeLabel: string;
  /** Accent colour, applied as `--detail-color`. */
  color?: string;
  /** Accent gradient, applied as `--detail-gradient`. */
  gradient?: string;
  /** Extra class on the overlay root. */
  className?: string;
  /** Dialog body. */
  children: React.ReactNode;
}

const FOCUSABLE =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function DetailDialog({
  open,
  onClose,
  labelledBy,
  closeLabel,
  color,
  gradient,
  className = '',
  children,
}: DetailDialogProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;

    // Remember what had focus so it can be restored on close.
    triggerRef.current = (document.activeElement as HTMLElement | null) ?? null;

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }

      if (e.key !== 'Tab') return;

      // Keep tabbing inside the dialog.
      const panel = panelRef.current;
      if (!panel) return;
      const focusables = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE)).filter(
        (el) => el.offsetParent !== null || el === document.activeElement
      );
      if (focusables.length === 0) return;

      const first = focusables[0];
      const last = focusables[focusables.length - 1];

      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };

    document.addEventListener('keydown', onKeyDown);

    // Lock the page behind the dialog without shifting the layout.
    const { body } = document;
    const prevOverflow = body.style.overflow;
    const prevPadding = body.style.paddingRight;
    const scrollbar = window.innerWidth - document.documentElement.clientWidth;
    body.style.overflow = 'hidden';
    if (scrollbar > 0) body.style.paddingRight = `${scrollbar}px`;

    panelRef.current?.focus();

    return () => {
      document.removeEventListener('keydown', onKeyDown);
      body.style.overflow = prevOverflow;
      body.style.paddingRight = prevPadding;
      triggerRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!open || typeof document === 'undefined') return null;

  return createPortal(
    <div
      className={`detail-dialog ${className}`}
      role="dialog"
      aria-modal="true"
      aria-labelledby={labelledBy}
    >
      <div className="detail-dialog__backdrop" onClick={onClose} aria-hidden="true" />

      <div
        className="detail-dialog__panel"
        ref={panelRef}
        tabIndex={-1}
        style={
          {
            '--detail-color': color ?? 'var(--coral)',
            '--detail-gradient': gradient ?? 'linear-gradient(135deg, var(--coral), var(--coral-dark))',
          } as React.CSSProperties
        }
      >
        <button
          type="button"
          className="detail-dialog__close"
          onClick={onClose}
          aria-label={closeLabel}
        >
          <svg
            width="20"
            height="20"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.5"
            strokeLinecap="round"
            aria-hidden="true"
          >
            <path d="M18 6 6 18M6 6l12 12" />
          </svg>
        </button>

        {children}
      </div>
    </div>,
    document.body
  );
}

export default DetailDialog;
