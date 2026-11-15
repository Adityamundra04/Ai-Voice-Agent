// ========================================
// VOICEVISION — SERVICES (Bento Grid)
// ========================================

import React, { useRef, useEffect } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { animateReveal, getReducedMotion } from '../animation-utils';

interface Service {
  id: string;
  title: string;
  description: string;
  icon: React.ReactNode;
  color: string;
  gradient: string;
  size: 'large' | 'small';
}

const services: Service[] = [
  {
    id: '1',
    title: '3D Art Direction',
    description: 'Immersive spatial narratives built with WebGL, Three.js & React Three Fiber. From hero scenes to full 3D web experiences.',
    color: '#FF5C39',
    gradient: 'linear-gradient(135deg, #FF5C39, #FFD84D)',
    size: 'large',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <circle cx="32" cy="32" r="26" stroke="currentColor" strokeWidth="2" strokeDasharray="163" strokeDashoffset="163" className="icon-stroke" />
        <path d="M32 10 L32 30 M22 20 L42 20 M22 44 L42 44" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="icon-stroke" />
        <circle cx="32" cy="32" r="8" fill="currentColor" />
      </svg>
    ),
  },
  {
    id: '2',
    title: 'Motion Identity',
    description: 'Kinetic brand systems — logos that breathe, typography that dances, and motion principles that scale across every touchpoint.',
    color: '#2B6BFF',
    gradient: 'linear-gradient(135deg, #2B6BFF, #B08CFF)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <path d="M14 32 C14 22 24 14 32 14 C40 14 50 22 50 32" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="icon-stroke" />
        <path d="M32 50 L32 34" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="icon-stroke" />
        <circle cx="32" cy="50" r="4" fill="currentColor" />
      </svg>
    ),
  },
  {
    id: '3',
    title: 'Interactive Installations',
    description: 'Physical-digital hybrids — projection mapping, sensor-driven environments, and touch-free interfaces for events & retail.',
    color: '#C6FF3D',
    gradient: 'linear-gradient(135deg, #C6FF3D, #2B6BFF)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <rect x="14" y="14" width="36" height="36" rx="6" stroke="currentColor" strokeWidth="2" className="icon-stroke" />
        <path d="M32 14 L32 32 M14 32 L50 32" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="icon-stroke" />
      </svg>
    ),
  },
  {
    id: '4',
    title: 'Creative Technology',
    description: 'Custom tools, generative systems, and creative pipelines. We build the tech that powers the magic — shaders, engines, frameworks.',
    color: '#B08CFF',
    gradient: 'linear-gradient(135deg, #B08CFF, #FF5C39)',
    size: 'large',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <path d="M14 32 L32 14 L50 32 L32 50 Z" stroke="currentColor" strokeWidth="2" className="icon-stroke" />
        <path d="M32 14 L32 50 M14 32 L50 32" stroke="currentColor" strokeWidth="1.5" strokeDasharray="4" className="icon-stroke" />
        <circle cx="32" cy="32" r="6" fill="currentColor" />
      </svg>
    ),
  },
  {
    id: '5',
    title: 'Digital Playgrounds',
    description: 'Experimental micro-sites, WebGL sketches, and creative coding explorations. Playful, performant, and delightfully useless.',
    color: '#FFD84D',
    gradient: 'linear-gradient(135deg, #FFD84D, #C6FF3D)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <circle cx="32" cy="32" r="20" stroke="currentColor" strokeWidth="2" strokeDasharray="8 4" className="icon-stroke" />
        <path d="M32 12 L32 20 M12 32 L20 32 M44 32 L52 32 M32 44 L32 52" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="icon-stroke" />
        <circle cx="32" cy="32" r="4" fill="currentColor" />
      </svg>
    ),
  },
  {
    id: '6',
    title: 'Design Systems',
    description: 'Scalable, accessible design systems with motion baked in. Tokens, components, patterns — documented and developer-ready.',
    color: '#FF5C39',
    gradient: 'linear-gradient(135deg, #FF5C39, #FFD84D)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <rect x="10" y="10" width="20" height="20" rx="3" stroke="currentColor" strokeWidth="2" className="icon-stroke" />
        <rect x="34" y="10" width="20" height="20" rx="3" stroke="currentColor" strokeWidth="2" className="icon-stroke" />
        <rect x="10" y="34" width="20" height="20" rx="3" stroke="currentColor" strokeWidth="2" className="icon-stroke" />
        <rect x="34" y="34" width="20" height="20" rx="3" stroke="currentColor" strokeWidth="2" className="icon-stroke" />
        <path d="M30 30 L34 30" stroke="currentColor" strokeWidth="2" strokeLinecap="round" className="icon-stroke" />
      </svg>
    ),
  },
];

interface ServicesProps {
  className?: string;
}

export const Services = ({ className = '' }: ServicesProps) => {
  const gridRef = useRef<HTMLDivElement>(null);
  const reducedMotion = getReducedMotion();

  useEffect(() => {
    if (reducedMotion) return;
    const grid = gridRef.current;
    if (!grid) return;

    const ctx = gsap.context(() => {
      // Staggered reveal for tiles
      animateReveal('.service-tile', {
        stagger: 0.1,
        duration: 0.9,
        scrollTrigger: {
          trigger: grid,
          start: 'top 80%',
        },
      });

      // Draw-on animation for SVG strokes
      const strokes = grid.querySelectorAll('.icon-stroke');
      strokes.forEach((stroke, i) => {
        const length = (stroke as SVGGeometryElement).getTotalLength();
        gsap.fromTo(
          stroke,
          { strokeDashoffset: length, strokeDasharray: length },
          {
            strokeDashoffset: 0,
            duration: 1.2,
            ease: 'power3.out',
            delay: i * 0.05,
            scrollTrigger: {
              trigger: stroke,
              start: 'top 90%',
            },
          }
        );
      });
    });

    return () => ctx.revert();
  }, [reducedMotion]);

  return (
    <section className={`vv-services ${className}`} aria-labelledby="services-heading">
      <div className="services-header">
        <h2 id="services-heading" className="section-title">
          <span className="title-word">What We</span>
          <span className="title-word title-word--gradient">Do</span>
        </h2>
        <p className="section-desc">
          End-to-end creative partnership — from strategy to pixels to code. We don't just deliver assets; we build systems that grow.
        </p>
      </div>

      <div ref={gridRef} className="services-grid" role="list">
        {services.map((service, i) => (
          <article
            key={service.id}
            className={`service-tile service-tile--${service.size}`}
            role="listitem"
            style={{ '--tile-color': service.color, '--tile-gradient': service.gradient }}
          >
            <div className="tile-icon-wrap" style={{ background: service.gradient }}>
              <div className="tile-icon" style={{ color: service.color }}>
                {service.icon}
              </div>
            </div>
            <div className="tile-content">
              <h3 className="tile-title">{service.title}</h3>
              <p className="tile-desc">{service.description}</p>
            </div>
            <div className="tile-glow" style={{ background: service.gradient }} />
            <div className="tile-border" style={{ borderColor: service.color }} />
          </article>
        ))}
      </div>
    </section>
  );
};

export default Services;