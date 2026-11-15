// ========================================
// VOICEVISION — PRELOADER (Simplified)
// ========================================

import React, { useEffect, useState, useRef } from 'react';
import { getReducedMotion } from '../animation-utils';

interface PreloaderProps {
  onComplete: () => void;
}

export const Preloader = ({ onComplete }: PreloaderProps) => {
  const [progress, setProgress] = useState(0);
  const [isExiting, setIsExiting] = useState(false);
  const [isExited, setIsExited] = useState(false);
  const doodleRef = useRef<HTMLDivElement>(null);
  const reducedMotion = getReducedMotion();

  // Simulate loading progress
  useEffect(() => {
    const duration = reducedMotion ? 300 : 1800;
    const startTime = Date.now();
    let timer: ReturnType<typeof setTimeout>;

    const animate = () => {
      const now = Date.now();
      const elapsed = now - startTime;
      const p = Math.min(1, elapsed / duration);
      
      // Eased progress
      const eased = 1 - Math.pow(1 - p, 3);
      setProgress(eased);

      if (p < 1) {
        // Driven by setTimeout rather than requestAnimationFrame: rAF is
        // throttled to a standstill in a background tab, which would leave
        // the loader stuck on 0% forever.
        timer = setTimeout(animate, 32);
      } else {
        setProgress(1);
        // Trigger exit after brief pause
        setTimeout(() => {
          setIsExiting(true);
          // Wait for CSS transition, then complete
          setTimeout(() => {
            setIsExited(true);
            onComplete();
          }, reducedMotion ? 200 : 600);
        }, 100);
      }
    };

    timer = setTimeout(animate, 0);
    return () => clearTimeout(timer);
  }, [onComplete, reducedMotion]);

  // Doodle particles animation
  useEffect(() => {
    if (reducedMotion) return;
    
    const doodle = doodleRef.current;
    if (!doodle) return;

    const particles = Array.from({ length: 12 }, (_, i) => {
      const el = document.createElement('div');
      el.className = 'doodle-particle';
      el.style.cssText = `
        position: absolute;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        left: ${10 + i * 7}%;
        top: 50%;
        transform: translateY(-50%) scale(0);
        background: ${['var(--coral)', 'var(--blue)', 'var(--lime)', 'var(--lav)'][i % 4]};
        opacity: 0.8;
        animation: doodle-pop 0.6s cubic-bezier(0.34, 1.56, 0.64, 1) ${i * 0.05}s forwards;
      `;
      doodle.appendChild(el);
      return el;
    });

    // Add keyframes if not exists
    if (!document.getElementById('doodle-keyframes')) {
      const style = document.createElement('style');
      style.id = 'doodle-keyframes';
      style.textContent = `
        @keyframes doodle-pop {
          0% { transform: translateY(-50%) scale(0) rotate(0deg); opacity: 0; }
          50% { transform: translateY(-50%) scale(1.2) rotate(180deg); opacity: 1; }
          100% { transform: translateY(-50%) scale(1) rotate(360deg); opacity: 1; }
        }
      `;
      document.head.appendChild(style);
    }

    return () => {
      particles.forEach(p => p.remove());
    };
  }, [reducedMotion]);

  if (isExited) return null;

  const transitionDuration = reducedMotion ? '0.2s' : '0.6s';
  
  return (
    <div 
      className="vv-preloader" 
      role="status" 
      aria-label="Loading VoiceVision" 
      style={{ 
        background: '#FFFCF7', 
        position: 'fixed', 
        inset: 0, 
        zIndex: 99999, 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'center',
        opacity: isExiting ? 0 : 1,
        transition: `opacity ${reducedMotion ? '0.2s' : '0.6s'} ease-out`,
        pointerEvents: isExiting ? 'none' : 'auto',
      }}
    >
      <div className="preloader-bg" style={{ background: 'linear-gradient(135deg, #FFFCF7, #F1EEFF)' }} />
      
      <div className="preloader-content">
        {/* Counter */}
        <div className="preloader-counter">
          <span className="counter-number" data-progress={Math.round(progress * 100)}>
            {Math.round(progress * 100).toString().padStart(3, '0')}
          </span>
          <span className="counter-label">%</span>
        </div>

        {/* Progress bar with doodle */}
        <div className="preloader-bar-wrap">
          <div className="preloader-bar-track" />
          <div className="preloader-bar-fill" style={{ width: `${progress * 100}%` }} />
          <div className="preloader-doodle" ref={doodleRef} />
        </div>

        {/* Loading text */}
        <p className="preloader-text">
          <span className="text-word">Initializing</span>
          <span className="text-word">creative</span>
          <span className="text-word">playground</span>
          <span className="text-dots">...</span>
        </p>
      </div>
    </div>
  );
};

export default Preloader;