// ========================================
// VOICEVISION — SCROLL STORY (Morphing 3D)
// ========================================

import React, { useRef, useEffect, useState, Suspense, lazy } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { Html } from '@react-three/drei';
import * as THREE from 'three';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { getReducedMotion } from '../animation-utils';

// Lazy load the second canvas
const ScrollStoryCanvas = lazy(() => import('./ScrollStoryCanvas').then(m => ({ default: m.ScrollStoryCanvas })));

// Story beats
const storyBeats = [
  {
    id: '1',
    title: 'Discover',
    text: 'Every project begins with curiosity. We dive deep into your world — audience, ambition, the "why" behind the work.',
    target: { shape: 'sphere', scale: 1, rotation: [0, 0, 0] },
  },
  {
    id: '2',
    title: 'Design',
    titleHighlight: 'Design',
    text: 'Strategy meets craft. We shape ideas into systems — visual languages that flex, motion that means something, 3D that feels tangible.',
    target: { shape: 'torusKnot', scale: 1.2, rotation: [Math.PI / 4, Math.PI / 3, 0] },
  },
  {
    id: '3',
    title: 'Deliver',
    titleHighlight: 'Deliver',
    text: 'Pixel-perfect, performant, documented. Clean code, optimized assets, design tokens — ready for your team to own and evolve.',
    target: { shape: 'box', scale: 1, rotation: [0, Math.PI / 6, 0] },
  },
];

interface ScrollStoryProps {
  className?: string;
}

export const ScrollStory = ({ className = '' }: ScrollStoryProps) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const textRefs = useRef<(HTMLDivElement | null)[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const reducedMotion = getReducedMotion();

  useEffect(() => {
    if (reducedMotion || !containerRef.current) return;

    const container = containerRef.current;
    const ctx = gsap.context(() => {
      // Pin the container
      ScrollTrigger.create({
        trigger: container,
        start: 'top top',
        end: '+=300%',
        pin: true,
        scrub: 1,
        anticipatePin: 1,
        onUpdate: (st) => {
          const progress = st.progress;
          const index = Math.min(Math.floor(progress * storyBeats.length), storyBeats.length - 1);
          setActiveIndex(index);
        },
      });

      // Text beat animations
      storyBeats.forEach((beat, i) => {
        const textEl = textRefs.current[i];
        if (!textEl) return;

        gsap.fromTo(
          textEl,
          { opacity: 0, y: 40, filter: 'blur(8px)' },
          {
            opacity: 1,
            y: 0,
            filter: 'blur(0px)',
            duration: 0.8,
            ease: 'power3.out',
            scrollTrigger: {
              trigger: container,
              start: `top top+=${i * (100 / storyBeats.length)}%`,
              end: `top top+=${(i + 1) * (100 / storyBeats.length)}%`,
              scrub: 0.5,
            },
          }
        );
      });
    });

    return () => ctx.revert();
  }, [reducedMotion]);

  return (
    <section className={`vv-scroll-story ${className}`} aria-labelledby="story-heading">
      <div ref={containerRef} className="story-container">
        {/* Left: 3D Canvas */}
        <div className="story-canvas-wrap">
          <Suspense fallback={<div className="story-canvas-placeholder" aria-hidden="true" />}>
            <ScrollStoryCanvas 
              activeIndex={activeIndex} 
              beats={storyBeats}
              reducedMotion={reducedMotion}
            />
          </Suspense>
          <div className="story-canvas-overlay" />
        </div>

        {/* Right: Text Beats */}
        <div className="story-content">
          <header className="story-header">
            <h2 id="story-heading" className="section-title">
              <span className="title-word">Our</span>
              <span className="title-word title-word--gradient">Process</span>
            </h2>
          </header>

          <div className="story-beats">
            {storyBeats.map((beat, i) => (
              <div
                key={beat.id}
                ref={(el) => { textRefs.current[i] = el; }}
                className={`story-beat ${i === activeIndex ? 'active' : ''}`}
                style={{ '--beat-color': beat.target.shape === 'sphere' ? '#FF5C39' : beat.target.shape === 'torusKnot' ? '#2B6BFF' : '#C6FF3D' }}
              >
                <div className="beat-number">
                  <span>{String(i + 1).padStart(2, '0')}</span>
                </div>
                <div className="beat-text">
                  <h3 className="beat-title">
                    {beat.titleHighlight ? (
                      <>
                        {beat.title.replace(beat.titleHighlight, '')}
                        <span className="title-highlight">{beat.titleHighlight}</span>
                      </>
                    ) : (
                      beat.title
                    )}
                  </h3>
                  <p className="beat-desc">{beat.text}</p>
                </div>
                <div className="beat-progress" style={{ width: `${((i + 1) / storyBeats.length) * 100}%` }} />
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
};

export default ScrollStory;