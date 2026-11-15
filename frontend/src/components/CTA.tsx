// ========================================
// VOICEVISION — CTA SECTION
// ========================================

import React, { useRef, useEffect, useState } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { makeMagnetic, animateReveal, getReducedMotion, createCursorFollower } from '../animation-utils';
import { useNavigate } from 'react-router-dom';

interface CTAProps {
  className?: string;
}

export const CTA = ({ className = '' }: CTAProps) => {
  const sectionRef = useRef<HTMLSectionElement>(null);
  const headlineRef = useRef<HTMLHeadingElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const blobRef = useRef<HTMLDivElement>(null);
  const reducedMotion = getReducedMotion();
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 });
  const navigate = useNavigate();

  useEffect(() => {
    if (reducedMotion || !sectionRef.current) return;

    const section = sectionRef.current;
    const ctx = gsap.context(() => {
      // Headline word reveal
      animateReveal(headlineRef.current, {
        type: 'words',
        stagger: 0.06,
        duration: 0.9,
        scrollTrigger: {
          trigger: section,
          start: 'top 80%',
        },
      });

      // Button reveal
      gsap.fromTo(
        buttonRef.current,
        { y: 40, opacity: 0, scale: 0.95 },
        {
          y: 0,
          opacity: 1,
          scale: 1,
          duration: 0.9,
          ease: 'elastic.out(1, 0.5)',
          delay: 0.4,
          scrollTrigger: {
            trigger: section,
            start: 'top 80%',
          },
        }
      );
    });

    return () => ctx.revert();
  }, [reducedMotion]);

  // Magnetic button + blob follow
  useEffect(() => {
    if (reducedMotion) return;

    const cleanup = makeMagnetic(buttonRef.current, { strength: 0.5, area: 200 });

    const section = sectionRef.current;
    if (!section || !blobRef.current) return;

    const handleMove = (e: MouseEvent) => {
      const rect = section.getBoundingClientRect();
      const x = ((e.clientX - rect.left) / rect.width - 0.5) * 100;
      const y = ((e.clientY - rect.top) / rect.height - 0.5) * 100;
      setMousePos({ x, y });
    };

    section.addEventListener('mousemove', handleMove);
    section.addEventListener('mouseleave', () => {
      gsap.to(blobRef.current, {
        x: 0,
        y: 0,
        duration: 1,
        ease: 'elastic.out(1, 0.5)',
      });
    });

    return () => {
      cleanup?.revert?.();
      section.removeEventListener('mousemove', handleMove);
    };
  }, [reducedMotion]);

  // Blob follow animation
  useEffect(() => {
    if (reducedMotion || !blobRef.current) return;
    
    gsap.to(blobRef.current, {
      x: mousePos.x * 0.8,
      y: mousePos.y * 0.8,
      duration: 0.6,
      ease: 'power3.out',
    });
  }, [mousePos, reducedMotion]);

  // Cursor follower
  useEffect(() => {
    if (reducedMotion) return;
    return createCursorFollower();
  }, [reducedMotion]);

  return (
    <section 
      ref={sectionRef} 
      className={`vv-cta ${className}`}
      aria-labelledby="cta-headline"
      onMouseMove={(e) => {
        if (!reducedMotion) {
          const rect = sectionRef.current?.getBoundingClientRect();
          if (rect) {
            setMousePos({
              x: ((e.clientX - rect.left) / rect.width - 0.5) * 100,
              y: ((e.clientY - rect.top) / rect.height - 0.5) * 100,
            });
          }
        }
      }}
    >
      {/* Background layers */}
      <div className="cta-bg">
        <div className="cta-gradient" />
        <div className="cta-grain" aria-hidden="true" />
      </div>

      {/* Reactive blob */}
      <div 
        ref={blobRef} 
        className="cta-blob" 
        aria-hidden="true"
        style={{ transform: `translate(${mousePos.x * 0.5}%, ${mousePos.y * 0.5}%)` }}
      />

      <div className="cta-content">
        <h2 ref={headlineRef} id="cta-headline" className="cta-headline">
          <span className="headline-word">Ready to</span>
          <span className="headline-word headline-word--gradient">Create Something</span>
          <span className="headline-word">Extraordinary?</span>
        </h2>

        <p className="cta-subhead">
          Let's build a digital playground your audience won't forget. 
          <br />Select a time, we'll bring the ideas.
        </p>

        <div className="cta-actions">
          <button 
            ref={buttonRef} 
            className="vv-btn vv-btn--primary vv-btn--xl vv-magnetic"
            aria-label="Schedule a discovery call with VoiceVision"
            onClick={() => navigate('/start-project')}
          >
            <span className="btn-text">Start a Project</span>
            <span className="btn-arrow" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
            </span>
            <span className="btn-ripple" aria-hidden="true" />
          </button>

          <a href="mailto:hello@voicevision.studio" className="vv-btn vv-btn--outline vv-btn--xl">
            <span className="btn-text">Email Us</span>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z" />
              <polyline points="22,6 12,13 2,6" />
            </svg>
          </a>
        </div>

        {/* Trust indicators */}
        <div className="cta-trust" aria-label="Trusted by">
          <span className="trust-label">Trusted by innovative teams at</span>
          <div className="trust-logos" aria-hidden="true">
            <span className="trust-logo" style={{ '--logo-color': '#FF5C39' }}>Lumina</span>
            <span className="trust-logo" style={{ '--logo-color': '#2B6BFF' }}>Nexus</span>
            <span className="trust-logo" style={{ '--logo-color': '#C6FF3D' }}>Verdant</span>
            <span className="trust-logo" style={{ '--logo-color': '#B08CFF' }}>Prism</span>
            <span className="trust-logo" style={{ '--logo-color': '#FFD84D' }}>Aether</span>
          </div>
        </div>
      </div>
    </section>
  );
};

export default CTA;