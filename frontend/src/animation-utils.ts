// ========================================
// VOICEVISION — ANIMATION UTILITIES
// ========================================

import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';

// Register GSAP plugins
if (typeof window !== 'undefined') {
  gsap.registerPlugin(ScrollTrigger);
}

// ========================================
// Simple Text Splitter (no Club GSAP required)
// ========================================
function splitText(element: HTMLElement, type: 'lines' | 'words' | 'chars' = 'lines'): HTMLElement[] {
  const text = element.textContent || '';
  element.innerHTML = '';
  
  let parts: string[];
  if (type === 'lines') {
    parts = text.split('\n').filter(l => l.trim());
  } else if (type === 'words') {
    parts = text.split(' ').filter(w => w.trim());
  } else {
    parts = text.split('');
  }
  
  const elements: HTMLElement[] = [];
  parts.forEach((part, i) => {
    const span = document.createElement('span');
    span.className = `split-${type}`;
    span.style.display = type === 'chars' ? 'inline-block' : 'block';
    span.textContent = type === 'words' ? part + ' ' : part;
    span.style.opacity = '0';
    span.style.transform = 'translateY(60px)';
    span.style.filter = 'blur(12px)';
    span.style.transition = 'all 1s cubic-bezier(0.19, 1, 0.22, 1)';
    element.appendChild(span);
    elements.push(span);
  });
  
  return elements;
}

// ========================================
// Easing Presets
// ========================================
export const easings = {
  expoOut: 'expo.out',
  expoInOut: 'expo.inOut',
  power3Out: 'power3.out',
  power3InOut: 'power3.inOut',
  sineInOut: 'sine.inOut',
  elasticOut: 'elastic.out(1, 0.5)',
  circOut: 'circ.out',
  backOut: 'back.out(1.7)',
} as const;

// ========================================
// ScrollTrigger Defaults
// ========================================
export const scrollDefaults = {
  ease: easings.power3Out,
  duration: 0.9,
  stagger: 0.08,
  y: 40,
  opacity: 0,
  filter: 'blur(8px)',
};

// ========================================
// Animation Helpers
// ========================================

/**
 * Split text into lines/words/chars and animate in
 */
export function animateTextIn(
  selector: string | Element,
  options: {
    type?: 'lines' | 'words' | 'chars';
    delay?: number;
    duration?: number;
    ease?: string;
    stagger?: number;
    from?: gsap.TweenVars;
    to?: gsap.TweenVars;
    scrollTrigger?: any;
  } = {}
) {
  const {
    type = 'lines',
    delay = 0,
    duration = 0.9,
    ease = easings.power3Out,
    stagger = 0.08,
    from = { y: 40, opacity: 0, filter: 'blur(8px)' },
    to = { y: 0, opacity: 1, filter: 'blur(0px)' },
    scrollTrigger,
  } = options;

  const elements = typeof selector === 'string' ? document.querySelectorAll(selector) : [selector];
  const ctx = gsap.context(() => {
    elements.forEach((el) => {
      if (!(el instanceof HTMLElement)) return;
      const splitElements = splitText(el, type);
      
      gsap.fromTo(splitElements, from, {
        ...to,
        duration,
        ease,
        stagger,
        delay,
        scrollTrigger: scrollTrigger
          ? { trigger: el, start: 'top 85%', ...scrollTrigger }
          : undefined,
      });
    });
  });

  return ctx;
}

/**
 * Fade + lift + blur reveal for elements
 */
export function animateReveal(
  selector: string | Element,
  options: {
    delay?: number;
    duration?: number;
    ease?: string;
    stagger?: number;
    y?: number;
    scrollTrigger?: any;
  } = {}
) {
  const {
    delay = 0,
    duration = 0.9,
    ease = easings.power3Out,
    stagger = 0.08,
    y = 40,
    scrollTrigger,
  } = options;

  const elements = typeof selector === 'string' ? document.querySelectorAll(selector) : [selector];
  const ctx = gsap.context(() => {
    elements.forEach((el) => {
      if (!(el instanceof HTMLElement)) return;
      gsap.fromTo(
        el,
        { y, opacity: 0, filter: 'blur(8px)' },
        {
          y: 0,
          opacity: 1,
          filter: 'blur(0px)',
          duration,
          ease,
          delay,
          stagger,
          scrollTrigger: scrollTrigger
            ? { trigger: el, start: 'top 85%', ...scrollTrigger }
            : undefined,
        }
      );
    });
  });

  return ctx;
}

/**
 * Counter animation for stats
 */
export function animateCounter(
  selector: string | Element,
  endValue: number,
  options: {
    duration?: number;
    ease?: string;
    scrollTrigger?: any;
    decimals?: number;
    suffix?: string;
  } = {}
) {
  const { duration = 1.5, ease = easings.expoOut, scrollTrigger, decimals = 0, suffix = '' } = options;
  const elements = typeof selector === 'string' ? document.querySelectorAll(selector) : [selector];

  const ctx = gsap.context(() => {
    elements.forEach((el) => {
      if (!(el instanceof HTMLElement)) return;
      const obj = { value: 0 };
      gsap.to(obj, {
        value: endValue,
        duration,
        ease,
        scrollTrigger: scrollTrigger
          ? { trigger: el, start: 'top 85%', ...scrollTrigger }
          : undefined,
        onUpdate() {
          el.textContent = obj.value.toFixed(decimals) + suffix;
        },
      });
    });
  });

  return ctx;
}

/**
 * Magnetic button effect
 */
export function makeMagnetic(
  selector: string,
  options: {
    strength?: number;
    area?: number;
  } = {}
) {
  const { strength = 0.3, area = 100 } = options;
  const elements = document.querySelectorAll(selector);

  elements.forEach((el) => {
    if (!(el instanceof HTMLElement)) return;
    const handleMove = (e: MouseEvent) => {
      const rect = el.getBoundingClientRect();
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      const deltaX = (e.clientX - centerX) * strength;
      const deltaY = (e.clientY - centerY) * strength;

      gsap.to(el, {
        x: deltaX,
        y: deltaY,
        duration: 0.3,
        ease: easings.expoOut,
      });
    };

    const handleLeave = () => {
      gsap.to(el, {
        x: 0,
        y: 0,
        duration: 0.5,
        ease: easings.elasticOut,
      });
    };

    el.addEventListener('mousemove', handleMove);
    el.addEventListener('mouseleave', handleLeave);
  });
}

/**
 * 3D tilt on hover
 */
export function makeTilt3D(
  selector: string,
  options: {
    maxRotateX?: number;
    maxRotateY?: number;
    perspective?: number;
    scale?: number;
  } = {}
) {
  const { maxRotateX = 15, maxRotateY = 15, perspective = 1000, scale = 1.02 } = options;
  const elements = document.querySelectorAll(selector);

  elements.forEach((el) => {
    if (!(el instanceof HTMLElement)) return;
    const handleMove = (e: MouseEvent) => {
      const rect = el.getBoundingClientRect();
      const centerX = rect.left + rect.width / 2;
      const centerY = rect.top + rect.height / 2;
      const deltaX = (e.clientX - centerX) / (rect.width / 2);
      const deltaY = (e.clientY - centerY) / (rect.height / 2);

      const rotateY = deltaX * maxRotateY;
      const rotateX = -deltaY * maxRotateX;

      gsap.to(el, {
        rotateX,
        rotateY,
        scale,
        transformPerspective: perspective,
        duration: 0.3,
        ease: easings.expoOut,
      });
    };

    const handleLeave = () => {
      gsap.to(el, {
        rotateX: 0,
        rotateY: 0,
        scale: 1,
        duration: 0.5,
        ease: easings.elasticOut,
      });
    };

    el.addEventListener('mousemove', handleMove);
    el.addEventListener('mouseleave', handleLeave);
  });
}

/**
 * Cursor follower
 */
export function createCursorFollower() {
  if (typeof window === 'undefined') return;

  const dot = document.createElement('div');
  dot.className = 'vv-cursor-dot';
  dot.style.cssText = `
    position: fixed;
    top: 0; left: 0;
    width: 12px; height: 12px;
    border-radius: 50%;
    background: var(--ink);
    pointer-events: none;
    z-index: 9999;
    transform: translate(-50%, -50%);
    transition: width 0.2s, height 0.2s, background 0.2s, border 0.2s;
    mix-blend-mode: difference;
  `;

  const ring = document.createElement('div');
  ring.className = 'vv-cursor-ring';
  ring.style.cssText = `
    position: fixed;
    top: 0; left: 0;
    width: 40px; height: 40px;
    border-radius: 50%;
    border: 2px solid var(--ink);
    pointer-events: none;
    z-index: 9998;
    transform: translate(-50%, -50%);
    transition: width 0.3s, height 0.3s, border-color 0.3s, opacity 0.3s;
    opacity: 0.6;
  `;

  document.body.appendChild(dot);
  document.body.appendChild(ring);

  let mouseX = 0, mouseY = 0;
  let dotX = 0, dotY = 0;
  let ringX = 0, ringY = 0;

  window.addEventListener('mousemove', (e) => {
    mouseX = e.clientX;
    mouseY = e.clientY;
  });

  const animate = () => {
    dotX += (mouseX - dotX) * 0.3;
    dotY += (mouseY - dotY) * 0.3;
    ringX += (mouseX - ringX) * 0.15;
    ringY += (mouseY - ringY) * 0.15;

    dot.style.left = `${dotX}px`;
    dot.style.top = `${dotY}px`;
    ring.style.left = `${ringX}px`;
    ring.style.top = `${ringY}px`;

    requestAnimationFrame(animate);
  };
  animate();

  // Hover detection
  const interactive = 'a, button, [role="button"], .vv-magnetic, .vv-tilt, .vv-card, input, textarea, select';
  document.addEventListener('mouseover', (e) => {
    const target = e.target as HTMLElement;
    if (target.matches(interactive) || target.closest(interactive)) {
      dot.style.width = '32px';
      dot.style.height = '32px';
      dot.style.background = 'var(--coral)';
      ring.style.width = '60px';
      ring.style.height = '60px';
      ring.style.borderColor = 'var(--coral)';
      ring.style.opacity = '0.4';
    }
  });

  document.addEventListener('mouseout', (e) => {
    const target = e.target as HTMLElement;
    if (target.matches(interactive) || target.closest(interactive)) {
      dot.style.width = '12px';
      dot.style.height = '12px';
      dot.style.background = 'var(--ink)';
      ring.style.width = '60px';
      ring.style.height = '60px';
      ring.style.borderColor = 'var(--ink)';
      ring.style.opacity = '0.6';
    }
  });

  // Reduced motion
  const mediaQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
  const handler = (e: MediaQueryListEvent) => callback(e.matches);
  mediaQuery.addEventListener('change', handler);
  if (mediaQuery.matches) {
    dot.style.display = 'none';
    ring.style.display = 'none';
  }

  return () => {
    dot.remove();
    ring.remove();
    mediaQuery.removeEventListener('change', handler);
  };
}

/**
 * Page transition curtain
 */
export function curtainWipe(
  direction: 'in' | 'out',
  options: {
    duration?: number;
    ease?: string;
    delay?: number;
    panels?: number;
    color?: string;
  } = {}
) {
  const { duration = 0.9, ease = 'expo.inOut', delay = 0, panels = 4, color = 'var(--ink)' } = options;

  return new Promise<void>((resolve) => {
    const container = document.createElement('div');
    container.style.cssText = `
      position: fixed;
      inset: 0;
      z-index: 9999;
      display: flex;
      pointer-events: none;
    `;

    const panelWidth = 100 / panels;
    for (let i = 0; i < panels; i++) {
      const panel = document.createElement('div');
      panel.style.cssText = `
        flex: 1;
        background: ${color};
        transform-origin: ${direction === 'in' ? 'top' : 'bottom'};
        transform: scaleY(${direction === 'in' ? 0 : 1});
        transition-delay: ${i * 0.05}s;
      `;
      container.appendChild(panel);
    }

    document.body.appendChild(container);

    requestAnimationFrame(() => {
      gsap.to(container.children, {
        scaleY: direction === 'in' ? 1 : 0,
        duration,
        ease,
        stagger: 0.05,
        delay,
        onComplete: () => {
          if (direction === 'out') container.remove();
          resolve();
        },
      });
    });
  });
}

/**
 * Respect reduced motion
 */
export function getReducedMotion(): boolean {
  if (typeof window === 'undefined') return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function createReducedMotionWatcher(callback: (reduced: boolean) => void) {
  if (typeof window === 'undefined') return () => {};
  const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
  const handler = (e: MediaQueryListEvent) => callback(e.matches);
  mq.addEventListener('change', handler);
  return () => mq.removeEventListener('change', handler);
}