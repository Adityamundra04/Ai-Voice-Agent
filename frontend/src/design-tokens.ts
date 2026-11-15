// ========================================
// VOICEVISION — DESIGN TOKENS
// ========================================

export const tokens = {
  // Colors
  colors: {
    ink: '#0E0E12',
    paper: '#FFFCF7',
    lilac: '#F1EEFF',
    coral: '#FF5C39',
    blue: '#2B6BFF',
    lime: '#C6FF3D',
    lav: '#B08CFF',
    sun: '#FFD84D',
    // Semantic
    bg: '#FFFCF7',
    bgAlt: '#F6F4FF',
    text: '#0E0E12',
    textMuted: '#6B6B7A',
    border: 'rgba(14,14,18,0.08)',
    borderStrong: 'rgba(14,14,18,0.15)',
    shadow: 'rgba(14,14,18,0.08)',
    shadowStrong: 'rgba(14,14,18,0.12)',
  },

  // Typography
  typography: {
    fontDisplay: '"Clash Display", "Space Grotesk", system-ui, sans-serif',
    fontBody: '"Inter", system-ui, sans-serif',
    display: {
      fontFamily: '"Clash Display", "Space Grotesk", system-ui, sans-serif',
      fontWeight: 700,
      letterSpacing: '-0.04em',
      lineHeight: 1.05,
    },
    body: {
      fontFamily: '"Inter", system-ui, sans-serif',
      fontWeight: 400,
      lineHeight: 1.6,
    },
    bodyMedium: {
      fontFamily: '"Inter", system-ui, sans-serif',
      fontWeight: 500,
      lineHeight: 1.6,
    },
  },

  // Spacing
  spacing: {
    xs: '4px',
    sm: '8px',
    md: '16px',
    lg: '24px',
    xl: '32px',
    '2xl': '48px',
    '3xl': '64px',
    '4xl': '96px',
    '5xl': '128px',
  },

  // Border Radius
  radius: {
    sm: '8px',
    md: '16px',
    lg: '24px',
    xl: '32px',
    full: '9999px',
  },

  // Shadows
  shadows: {
    soft: '0 4px 24px rgba(14,14,18,0.06)',
    medium: '0 12px 40px rgba(14,14,18,0.08)',
    strong: '0 20px 60px rgba(14,14,18,0.08)',
    inner: 'inset 0 2px 8px rgba(14,14,18,0.04)',
  },

  // Transitions
  transitions: {
    fast: '150ms cubic-bezier(0.4, 0, 0.2, 1)',
    normal: '300ms cubic-bezier(0.4, 0, 0.2, 1)',
    slow: '500ms cubic-bezier(0.4, 0, 0.2, 1)',
    spring: '600ms cubic-bezier(0.34, 1.56, 0.64, 1)',
  },

  // Breakpoints
  breakpoints: {
    sm: '390px',
    md: '768px',
    lg: '1440px',
    xl: '1920px',
  },

  // Z-indices
  zIndex: {
    base: 1,
    canvas: 10,
    ui: 100,
    cursor: 9999,
    preloader: 10000,
  },

  // 3D Config
  three: {
    dpr: [1, 2] as [number, number],
    particleCount: 300,
    particleCountMobile: 100,
  },
} as const;

export type Tokens = typeof tokens;

// CSS Variables for Tailwind / Global CSS
export const cssVariables = `
  :root {
    --ink: ${tokens.colors.ink};
    --paper: ${tokens.colors.paper};
    --lilac: ${tokens.colors.lilac};
    --coral: ${tokens.colors.coral};
    --blue: ${tokens.colors.blue};
    --lime: ${tokens.colors.lime};
    --lav: ${tokens.colors.lav};
    --sun: ${tokens.colors.sun};
    --bg: ${tokens.colors.bg};
    --bg-alt: ${tokens.colors.bgAlt};
    --text: ${tokens.colors.text};
    --text-muted: ${tokens.colors.textMuted};
    --border: ${tokens.colors.border};
    --border-strong: ${tokens.colors.borderStrong};
    --shadow: ${tokens.colors.shadow};
    --shadow-strong: ${tokens.colors.shadowStrong};
    --font-display: ${tokens.typography.fontDisplay};
    --font-body: ${tokens.typography.fontBody};
    --radius-sm: ${tokens.radius.sm};
    --radius-md: ${tokens.radius.md};
    --radius-lg: ${tokens.radius.lg};
    --radius-xl: ${tokens.radius.xl};
    --radius-full: ${tokens.radius.full};
    --transition-fast: ${tokens.transitions.fast};
    --transition-normal: ${tokens.transitions.normal};
    --transition-slow: ${tokens.transitions.slow};
    --transition-spring: ${tokens.transitions.spring};
    --z-canvas: ${tokens.zIndex.canvas};
    --z-ui: ${tokens.zIndex.ui};
    --z-cursor: ${tokens.zIndex.cursor};
    --z-preloader: ${tokens.zIndex.preloader};
  }
`;