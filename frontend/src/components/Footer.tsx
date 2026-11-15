// ========================================
// VOICEVISION — FOOTER
// ========================================

import React, { useRef, useEffect } from 'react';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { animateReveal, getReducedMotion, createCursorFollower } from '../animation-utils';

const navLinks = {
  Work: ['All Projects', 'Case Studies', 'Experiments', 'Process'],
  Studio: ['About', 'Team', 'Careers', 'Journal'],
  Connect: ['Email', 'Twitter', 'LinkedIn', 'Instagram'],
  Legal: ['Privacy', 'Terms', 'Cookie Policy', 'Accessibility'],
};

const socialLinks = [
  { name: 'Twitter', href: 'https://twitter.com', icon: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M23 3a10.9 10.9 0 0 1-3.14 1.53 4.48 4.48 0 0 0-7.86 3v1A10.66 10.66 0 0 1 3 4s-4 9 5 13a11.64 11.64 0 0 1-7 2c9 5 20 0 20-11.5a4.5 4.5 0 0 0-.08-.83A7.72 7.72 0 0 0 23 3z"/></svg>
  )},
  { name: 'LinkedIn', href: 'https://linkedin.com', icon: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z"/><rect x="2" y="9" width="4" height="12"/><circle cx="4" cy="4" r="2"/></svg>
  )},
  { name: 'Instagram', href: 'https://instagram.com', icon: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="2" y="2" width="20" height="20" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" y1="6.5" x2="17.51" y2="6.5"/></svg>
  )},
  { name: 'GitHub', href: 'https://github.com', icon: (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor"><path d="M12 0C5.374 0 0 5.373 0 12c0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.579v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23A11.509 11.509 0 0112 5.803c1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576C20.566 21.797 24 17.3 24 12c0-6.627-5.373-12-12-12z"/></svg>
  )},
];

interface FooterProps {
  className?: string;
}

export const Footer = ({ className = '' }: FooterProps) => {
  const footerRef = useRef<HTMLFooterElement>(null);
  const reducedMotion = getReducedMotion();

  useEffect(() => {
    if (reducedMotion || !footerRef.current) return;

    const ctx = gsap.context(() => {
      // Reveal animations
      animateReveal('.footer-brand', { stagger: 0.1, scrollTrigger: { trigger: footerRef.current, start: 'top 90%' } });
      animateReveal('.footer-nav', { stagger: 0.1, delay: 0.2, scrollTrigger: { trigger: footerRef.current, start: 'top 90%' } });
      animateReveal('.footer-social', { delay: 0.4, scrollTrigger: { trigger: footerRef.current, start: 'top 90%' } });
      animateReveal('.footer-bottom', { delay: 0.6, scrollTrigger: { trigger: footerRef.current, start: 'top 90%' } });
    });

    return () => ctx.revert();
  }, [reducedMotion]);

  // Back to top
  const scrollToTop = () => {
    gsap.to(window, { scrollTo: 0, duration: 1.2, ease: 'power3.inOut' });
  };

  return (
    <footer ref={footerRef} className={`vv-footer ${className}`} role="contentinfo">
      <div className="footer-bg">
        <div className="footer-gradient" />
        <div className="footer-grain" aria-hidden="true" />
      </div>

      <div className="footer-content">
        {/* Brand */}
        <div className="footer-brand">
          <div className="footer-logo">
            <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="logo-mark" aria-hidden="true">
              <circle cx="32" cy="32" r="28" stroke="currentColor" strokeWidth="2.5" strokeDasharray="176" strokeDashoffset="0">
                <animate attributeName="strokeDashoffset" from="176" to="0" dur="4s" repeatCount="indefinite" />
              </circle>
              <path d="M22 32 L30 40 L42 24" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" strokeDasharray="40" strokeDashoffset="40">
                <animate attributeName="strokeDashoffset" from="40" to="0" dur="2s" begin="1s" fill="freeze" />
              </path>
            </svg>
            <span className="logo-text">VOICE<span className="logo-accent">VISION</span></span>
          </div>
          <p className="footer-tagline">We craft 3D experiences, motion identities & digital playgrounds that feel alive.</p>
          <p className="footer-copyright">© {new Date().getFullYear()} VoiceVision Studio. All rights reserved.</p>
        </div>

        {/* Navigation */}
        <nav className="footer-nav" aria-label="Footer navigation">
          {Object.entries(navLinks).map(([category, links]) => (
            <div key={category} className="nav-column">
              <h4 className="nav-title">{category}</h4>
              <ul className="nav-list" role="list">
                {links.map((link) => (
                  <li key={link}>
                    <a href={`#${link.toLowerCase().replace(' ', '-')}`} className="nav-link">
                      {link}
                      <span className="link-underline" aria-hidden="true" />
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>

        {/* Social */}
        <div className="footer-social">
          <h4 className="social-title">Follow the Journey</h4>
          <div className="social-links" role="list">
            {socialLinks.map((social) => (
              <a 
                key={social.name} 
                href={social.href} 
                className="social-link" 
                aria-label={social.name}
                target="_blank" 
                rel="noopener noreferrer"
                role="listitem"
              >
                <span className="social-icon">{social.icon}</span>
                <span className="social-ripple" aria-hidden="true" />
              </a>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom bar */}
      <div className="footer-bottom">
        <div className="footer-divider" aria-hidden="true" />
        <div className="footer-bottom-content">
          <p className="footer-credit">Made with <span className="heart" aria-label="love">♥</span> by VoiceVision</p>
          
          <button 
            className="back-to-top vv-btn vv-btn--ghost vv-btn--sm" 
            onClick={scrollToTop}
            aria-label="Back to top"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className="doodle-arrow" aria-hidden="true">
              <path d="M18 15l-6-6-6 6" strokeDasharray="30" strokeDashoffset="30">
                <animate attributeName="strokeDashoffset" from="30" to="0" dur="1.5s" repeatCount="indefinite" />
              </path>
            </svg>
            <span className="btn-text">Top</span>
          </button>
        </div>
      </div>
    </footer>
  );
};

export default Footer;