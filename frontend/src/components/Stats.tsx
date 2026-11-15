// ========================================
// VOICEVISION — STATS & TESTIMONIALS
// ========================================

import React, { useRef, useEffect } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { animateCounter, animateReveal, getReducedMotion } from '../animation-utils';

const stats = [
  { id: 'shipped', value: 47, suffix: '+', label: 'Projects Shipped', icon: '🚀' },
  { id: 'team', value: 12, suffix: '+', label: 'Team Members', icon: '👥' },
  { id: 'awards', value: 8, suffix: '', label: 'Awards Won', icon: '🏆' },
  { id: 'retention', value: 98, suffix: '%', label: 'Client Retention', icon: '❤️' },
];

const testimonials = [
  {
    id: 'chen',
    quote: '"VoiceVision didn\'t just build our website — they built our digital personality. The 3D hero alone increased engagement by 340%."',
    author: 'Sarah Chen',
    role: 'Founder, Lumina Health',
    avatar: 'https://picsum.photos/seed/sarah-chen/100/100.jpg',
  },
  {
    id: 'webb',
    quote: '"The motion system they delivered scales across every touchpoint. Our brand finally feels alive, not just designed."',
    author: 'Marcus Webb',
    role: 'Creative Director, Nexus',
    avatar: 'https://picsum.photos/seed/marcus-webb/100/100.jpg',
  },
  {
    id: 'sharma',
    quote: '"Best creative technology partner we&apos;ve ever worked with. They speak both design and code fluently."',
    author: 'Priya Sharma',
    role: 'VP Product, Verdant Labs',
    avatar: 'https://picsum.photos/seed/priya-sharma/100/100.jpg',
  },
];

interface StatsProps {
  className?: string;
}

export const Stats = ({ className = '' }: StatsProps) => {
  const sectionRef = useRef<HTMLSectionElement>(null);
  const statRefs = useRef<(HTMLDivElement | null)[]>([]);
  const testimonialRefs = useRef<(HTMLDivElement | null)[]>([]);
  const reducedMotion = getReducedMotion();

  useEffect(() => {
    if (reducedMotion || !sectionRef.current) return;

    const section = sectionRef.current;
    const ctx = gsap.context(() => {
      // Stats counter animation
      stats.forEach((stat, i) => {
        const el = statRefs.current[i];
        if (!el) return;
        
        const numberEl = el.querySelector('.stat-number');
        if (numberEl) {
          animateCounter(numberEl, stat.value, {
            duration: 1.8,
            ease: 'expo.out',
            suffix: stat.suffix,
            scrollTrigger: {
              trigger: el,
              start: 'top 85%',
            },
          });
        }

        // Reveal animation for stat card
        gsap.fromTo(
          el,
          { y: 40, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.9,
            ease: 'power3.out',
            delay: i * 0.1,
            scrollTrigger: {
              trigger: el,
              start: 'top 85%',
            },
          }
        );
      });

      // Testimonial cards
      testimonials.forEach((_, i) => {
        const el = testimonialRefs.current[i];
        if (!el) return;

        gsap.fromTo(
          el,
          { y: 50, opacity: 0, rotateX: -5 },
          {
            y: 0,
            opacity: 1,
            rotateX: 0,
            duration: 0.9,
            ease: 'power3.out',
            delay: i * 0.15,
            scrollTrigger: {
              trigger: el,
              start: 'top 85%',
            },
          }
        );
      });
    });

    return () => ctx.revert();
  }, [reducedMotion]);

  const setStatRef = (i: number) => (el: HTMLDivElement | null) => {
    statRefs.current[i] = el;
  };

  const setTestimonialRef = (i: number) => (el: HTMLDivElement | null) => {
    testimonialRefs.current[i] = el;
  };

  return (
    <section ref={sectionRef} className={`vv-stats ${className}`} aria-labelledby="stats-heading">
      <div className="stats-header">
        <h2 id="stats-heading" className="section-title">
          <span className="title-word">Impact</span>
          <span className="title-word title-word--gradient">In Numbers</span>
        </h2>
      </div>

      {/* Stats Grid */}
      <div className="stats-grid" role="list">
        {stats.map((stat, i) => (
          <div key={stat.id} ref={setStatRef(i)} className="stat-card" role="listitem">
            <span className="stat-icon" aria-hidden="true">{stat.icon}</span>
            <div className="stat-number-wrap">
              <span className="stat-number" data-target={stat.value}>0</span>
              <span className="stat-suffix" aria-hidden="true">{stat.suffix}</span>
            </div>
            <p className="stat-label">{stat.label}</p>
            <div className="stat-glow" style={{ background: `linear-gradient(135deg, ${stat.value > 50 ? 'var(--coral)' : stat.value > 20 ? 'var(--blue)' : 'var(--lime)'}, var(--lav))` }} />
          </div>
        ))}
      </div>

      {/* Testimonials */}
      <div className="testimonials-section">
        <h3 className="testimonials-title">Trusted by Creative Leaders</h3>
        
        <div className="testimonials-grid" role="list">
          {testimonials.map((testimonial, i) => (
            <article key={testimonial.id} ref={setTestimonialRef(i)} className="testimonial-card" role="listitem">
              <div className="testimonial-quote" aria-hidden="true">"</div>
              <blockquote className="testimonial-text">
                {testimonial.quote}
              </blockquote>
              <footer className="testimonial-author">
                <img 
                  src={testimonial.avatar} 
                  alt="" 
                  className="author-avatar"
                  loading="lazy"
                  width="48"
                  height="48"
                />
                <div className="author-info">
                  <cite className="author-name">{testimonial.author}</cite>
                  <p className="author-role">{testimonial.role}</p>
                </div>
              </footer>
              <div className="testimonial-glow" />
            </article>
          ))}
        </div>
      </div>
    </section>
  );
};

export default Stats;