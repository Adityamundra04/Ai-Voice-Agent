// ========================================
// VOICEVISION — HERO SECTION
// ========================================

import React, { useRef, useEffect, useState } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { SplitText } from 'gsap/SplitText';
import { HeroCanvas } from './Hero3D';
import { animateTextIn, makeMagnetic, getReducedMotion, createCursorFollower } from '../animation-utils';
import { useNavigate } from 'react-router-dom';

interface HeroProps {
  onScrollStart: () => void;
}

export const Hero = ({ onScrollStart }: HeroProps) => {
  const heroRef = useRef<HTMLElement>(null);
  const headlineRef = useRef<HTMLElement>(null);
  const subheadRef = useRef<HTMLElement>(null);
  const ctaRef = useRef<HTMLButtonElement>(null);
  const scrollIndicatorRef = useRef<HTMLElement>(null);
  const mousePos = useRef({ x: 0, y: 0 });
  const [isLoaded, setIsLoaded] = useState(false);
  const reducedMotion = getReducedMotion();
  const navigate = useNavigate();

  // Mouse tracking for 3D parallax
  useEffect(() => {
    const hero = heroRef.current;
    if (!hero) return;

    const handleMove = (e: MouseEvent) => {
      const rect = hero.getBoundingClientRect();
      mousePos.current.x = (e.clientX - rect.left) / rect.width * 2 - 1;
      mousePos.current.y = (e.clientY - rect.top) / rect.height * 2 - 1;
    };

    hero.addEventListener('mousemove', handleMove);
    return () => hero.removeEventListener('mousemove', handleMove);
  }, []);

  // Entrance animations
  useEffect(() => {
    if (reducedMotion) {
      setIsLoaded(true);
      return;
    }

    const ctx = gsap.context(() => {
      // Headline words stagger
      animateTextIn(headlineRef.current!, {
        type: 'words',
        duration: 1,
        stagger: 0.06,
        ease: 'expo.out',
        from: { y: 60, opacity: 0, filter: 'blur(12px)', rotateX: -15 },
        to: { y: 0, opacity: 1, filter: 'blur(0px)', rotateX: 0 },
      });

      // Subheadline
      gsap.fromTo(
        subheadRef.current,
        { y: 30, opacity: 0 },
        { 
          y: 0, 
          opacity: 1, 
          duration: 0.9, 
          ease: 'power3.out', 
          delay: 0.4 
        }
      );

      // CTA button
      gsap.fromTo(
        ctaRef.current,
        { y: 30, opacity: 0, scale: 0.95 },
        { 
          y: 0, 
          opacity: 1, 
          scale: 1,
          duration: 0.9, 
          ease: 'elastic.out(1, 0.5)', 
          delay: 0.6 
        }
      );

      // Scroll indicator
      gsap.fromTo(
        scrollIndicatorRef.current,
        { y: 20, opacity: 0 },
        { 
          y: 0, 
          opacity: 1, 
          duration: 0.9, 
          ease: 'power3.out', 
          delay: 1 
        }
      );

      // Scroll indicator bounce animation
      gsap.to(scrollIndicatorRef.current, {
        y: 12,
        duration: 1.5,
        ease: 'sine.inOut',
        yoyo: true,
        repeat: -1,
        delay: 1.5,
      });
    });

    setIsLoaded(true);

    return () => ctx.revert();
  }, [reducedMotion]);

  // Magnetic CTA
  useEffect(() => {
    if (reducedMotion || !ctaRef.current) return;
    const ctx = makeMagnetic(ctaRef.current, { strength: 0.4, area: 150 });
    return () => ctx?.revert?.();
  }, [reducedMotion]);

  // Scroll trigger to notify parent
  useEffect(() => {
    const hero = heroRef.current;
    if (!hero) return;

    const st = ScrollTrigger.create({
      trigger: hero,
      start: 'bottom 90%',
      onEnter: () => onScrollStart(),
      once: true,
    });

    return () => st.kill();
  }, [onScrollStart]);

  // Cursor follower
  useEffect(() => {
    if (reducedMotion) return;
    return createCursorFollower();
  }, [reducedMotion]);

  return (
    <section 
      ref={heroRef} 
      className="vv-hero" 
      aria-labelledby="hero-headline"
      style={{ 
        '--mouse-x': mousePos.current.x, 
        '--mouse-y': mousePos.current.y 
      }}
    >
      {/* 3D Canvas Background */}
      <div className="hero-canvas-wrap" style={{ background: 'var(--bg)' }}>
        <HeroCanvas mousePos={mousePos.current} />
        <div className="hero-gradient-overlay" />
        <div className="hero-grain" aria-hidden="true" />
      </div>

      {/* Hero Content - Always visible fallback */}
      <div className="hero-content" style={{ opacity: 1, visibility: 'visible' }}>
        <header className="hero-header">
          <h1 
            ref={headlineRef} 
            id="hero-headline" 
            className="hero-headline"
            style={{ opacity: 1 }}
          >
            <span className="headline-word">VOICE</span>
            <span className="headline-word headline-gradient">VISION</span>
            <span className="headline-word">STUDIO</span>
          </h1>
        </header>

        <p ref={subheadRef} className="hero-subhead" style={{ opacity: 1 }}>
          We craft <strong>3D experiences</strong>, <strong>motion identities</strong> & 
          <strong>digital playgrounds</strong> that feel alive.
        </p>

        <div className="hero-cta-group" style={{ opacity: 1 }}>
          <button 
            ref={ctaRef} 
            className="vv-btn vv-btn--primary vv-magnetic"
            aria-label="Start a project with VoiceVision"
            onClick={() => navigate('/start-project')}
          >
            <span className="btn-text">Start a Project</span>
            <span className="btn-arrow" aria-hidden="true">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 12h14M12 5l7 7-7 7" />
              </svg>
            </span>
            <span className="btn-glow" aria-hidden="true" />
          </button>

          <button className="vv-btn vv-btn--ghost" aria-label="View our work" onClick={() => {
            const showcase = document.getElementById('showcase');
            if (showcase) {
              showcase.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }
          }}>
            <span className="btn-text">View Work</span>
            <span className="btn-icon" aria-hidden="true">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <polygon points="23 7 16 12 23 17 23 7" />
                <rect x="1" y="5" width="15" height="14" rx="2" />
              </svg>
            </span>
          </button>
        </div>
      </div>

      {/* Scroll Indicator */}
      <div 
        ref={scrollIndicatorRef} 
        className="hero-scroll-indicator" 
        style={{ opacity: 1 }}
        aria-hidden="true"
      >
        <span className="scroll-text">Scroll</span>
        <svg className="scroll-arrow" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 5v14M19 12l-7 7-7-7" />
        </svg>
      </div>
    </section>
  );
};

export default Hero;