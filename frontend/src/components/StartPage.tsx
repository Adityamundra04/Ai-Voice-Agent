// ========================================
// VOICEVISION — START PAGE (Main Orchestrator)
// ========================================

import React, { useState, useEffect, useRef, Suspense } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { getReducedMotion } from '../animation-utils';
import { Preloader } from './Preloader';
import { Hero } from './Hero';
import { Showcase } from './Showcase';
import { Services } from './Services';
import { ScrollStory } from './ScrollStory';
import { Stats } from './Stats';
import { CTA } from './CTA';
import { Footer } from './Footer';

export const StartPage = () => {
  const [showPreloader, setShowPreloader] = useState(true);
  const [showContent, setShowContent] = useState(false);
  const mainRef = useRef<HTMLMainElement>(null);
  const reducedMotion = getReducedMotion();

  const handlePreloaderComplete = () => {
    setShowPreloader(false);
    setTimeout(() => {
      setShowContent(true);
      setTimeout(() => {
        ScrollTrigger.refresh();
      }, 100);
    }, 100);
  };

  // Handle scroll restoration
  useEffect(() => {
    if (typeof window !== 'undefined' && 'scrollRestoration' in history) {
      history.scrollRestoration = 'manual';
    }
    window.scrollTo(0, 0);
  }, []);

  return (
    <>
      {/* Preloader */}
      {showPreloader && (
        <Preloader onComplete={handlePreloaderComplete} />
      )}

      {/* Main Content */}
      {showContent && (
        <main 
          ref={mainRef} 
          className="vv-start-page" 
          id="main-content"
          style={{ 
            opacity: 1,
            visibility: 'visible',
            minHeight: '100vh',
          }}
        >
          {/* Hero */}
          <Hero onScrollStart={() => {}} />

          {/* Showcase */}
          <Showcase />

          {/* Services */}
          <Services />

          {/* Scroll Story */}
          <ScrollStory />

          {/* Stats & Testimonials */}
          <Stats />

          {/* CTA */}
          <CTA />

          {/* Footer */}
          <Footer />
        </main>
      )}

      {/* Skip to content link for accessibility */}
      <a href="#main-content" className="skip-link">Skip to main content</a>
    </>
  );
};

export default StartPage;