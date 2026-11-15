// ========================================
// VOICEVISION — SHOWCASE (Horizontal Scroll)
// ========================================

import React, { useRef, useEffect } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { makeTilt3D, getReducedMotion, animateReveal } from '../animation-utils';

interface Project {
  id: string;
  title: string;
  category: string;
  image: string;
  color: string;
  gradient: string;
}

const projects: Project[] = [
  {
    id: '1',
    title: 'Neural Nexus',
    category: 'Brand Identity + 3D',
    image: 'https://picsum.photos/seed/neural-nexus/800/600.jpg',
    color: '#FF5C39',
    gradient: 'linear-gradient(135deg, #FF5C39, #FFD84D)',
  },
  {
    id: '2',
    title: 'Lumina',
    category: 'Motion + Web',
    image: 'https://picsum.photos/seed/lumina/800/600.jpg',
    color: '#2B6BFF',
    gradient: 'linear-gradient(135deg, #2B6BFF, #B08CFF)',
  },
  {
    id: '3',
    title: 'Verdant',
    category: '3D + Interactive',
    image: 'https://picsum.photos/seed/verdant/800/600.jpg',
    color: '#C6FF3D',
    gradient: 'linear-gradient(135deg, #C6FF3D, #2B6BFF)',
  },
  {
    id: '4',
    title: 'Prism',
    category: 'Brand + Motion',
    image: 'https://picsum.photos/seed/prism/800/600.jpg',
    color: '#B08CFF',
    gradient: 'linear-gradient(135deg, #B08CFF, #FF5C39)',
  },
];

interface ShowcaseProps {
  className?: string;
}

export const Showcase = ({ className = '' }: ShowcaseProps) => {
  const wrapperRef = useRef<HTMLDivElement>(null);
  const cardsRef = useRef<HTMLDivElement[]>([]);
  const reducedMotion = getReducedMotion();

  useEffect(() => {
    if (reducedMotion) return;
    const wrapper = wrapperRef.current;
    if (!wrapper) return;

    // Horizontal scroll
    const st = ScrollTrigger.create({
      trigger: wrapper,
      start: 'top top',
      end: () => `+=${wrapper.scrollWidth - window.innerWidth}`,
      pin: true,
      scrub: 1,
      anticipatePin: 1,
    });

    // Card entrance animations
    const ctx = gsap.context(() => {
      cardsRef.current.forEach((card, i) => {
        if (!card) return;
        
        gsap.fromTo(
          card,
          { x: 100, opacity: 0, scale: 0.9 },
          {
            x: 0,
            opacity: 1,
            scale: 1,
            duration: 1,
            ease: 'power3.out',
            scrollTrigger: {
              trigger: card,
              start: 'left 85%',
              end: 'left 50%',
              scrub: 0.5,
            },
          }
        );
      });
    });

    return () => {
      st.kill();
      ctx.revert();
    };
  }, [reducedMotion]);

  // 3D tilt on cards
  useEffect(() => {
    if (reducedMotion) return;
    const cleanup = makeTilt3D('.showcase-card', { 
      maxRotateX: 12, 
      maxRotateY: 12, 
      perspective: 1000,
      scale: 1.03 
    });
    return cleanup;
  }, [reducedMotion]);

  const setCardRef = (index: number) => (el: HTMLDivElement | null) => {
    cardsRef.current[index] = el || undefined;
  };

  return (
    <section id="showcase" className={`vv-showcase ${className}`} aria-labelledby="showcase-heading">
      <div className="showcase-header">
        <h2 id="showcase-heading" className="section-title">
          <span className="title-word">Selected</span>
          <span className="title-word title-word--gradient">Work</span>
        </h2>
        <p className="section-desc">
          A curated collection of recent collaborations across brand, motion, and spatial design.
        </p>
      </div>

      <div 
        ref={wrapperRef} 
        className="showcase-wrapper"
        role="list"
        aria-label="Project showcase"
      >
        <div className="showcase-track" role="list">
          {projects.map((project, i) => (
            <article
              key={project.id}
              ref={setCardRef(i)}
              className="showcase-card vv-tilt"
              role="listitem"
              style={{ '--card-color': project.color, '--card-gradient': project.gradient }}
            >
              <div className="card-media">
                <img 
                  src={project.image} 
                  alt="" 
                  loading={i === 0 ? 'eager' : 'lazy'}
                  width="800"
                  height="600"
                />
                <div className="card-gradient-overlay" style={{ background: project.gradient }} />
              </div>
              <div className="card-content">
                <span className="card-category" style={{ color: project.color }}>
                  {project.category}
                </span>
                <h3 className="card-title">{project.title}</h3>
                <button className="card-link vv-btn vv-btn--ghost vv-btn--sm" aria-label={`View ${project.title} case study`}>
                  <span className="btn-text">View Case</span>
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                    <path d="M5 12h14M12 5l7 7-7 7" />
                  </svg>
                </button>
              </div>
              <div className="card-glow" style={{ background: project.gradient }} />
            </article>
          ))}
        </div>
      </div>

      {/* Scroll hint */}
      <div className="showcase-scroll-hint" aria-hidden="true">
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M19 12H5M12 5l-7 7 7 7" />
        </svg>
        <span>Scroll to explore</span>
      </div>
    </section>
  );
};

export default Showcase;