// ========================================
// VOICEVISION — SHOWCASE (Horizontal Scroll)
// ========================================

import React, { useRef, useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { makeTilt3D, getReducedMotion } from '../animation-utils';
import DetailDialog from './DetailDialog';
import { DetailFeatures, DetailSteps, DetailListCard, DetailNote, DetailCta } from './DetailContent';

interface HowItWorksStep {
  title: string;
  description: string;
}

interface VoiceService {
  id: string;
  /* ---- card ---- */
  category: string;
  title: string;
  shortDescription: string;
  image: string;
  color: string;
  gradient: string;
  /* ---- detail ---- */
  detailTitle: string;
  subtitle: string;
  introduction: string;
  heroImage: string;
  scopeLabel: string;
  scopeValue: string;
  features: string[];
  howItWorks: HowItWorksStep[];
  perfectFor: string[];
  benefits: string[];
  ctaLabel: string;
  note?: { title: string; body: string };
}

const services: VoiceService[] = [
  {
    id: 'individual',
    category: 'Personal AI Assistant',
    title: 'Individual AI Agent',
    shortDescription:
      'Your personal AI voice assistant for calls, enquiries, appointments, and everyday communication.',
    image: '/showcase/individual-ai-agent.jpg',
    heroImage: '/showcase/individual-ai-agent-hero.jpg',
    color: '#FF5C39',
    gradient: 'linear-gradient(135deg, #FF5C39, #FFD84D)',
    detailTitle: 'Your Personal AI Voice Assistant',
    subtitle: 'Your personal assistant, always ready to help.',
    introduction:
      'An intelligent personal voice assistant designed for individuals and independent professionals. It helps manage incoming calls, answer common questions, organize appointments, and handle everyday communication.',
    scopeLabel: 'Designed for',
    scopeValue: 'A personal assistant on your own number',
    features: [
      'Personal AI voice assistant',
      'Incoming call answering',
      'Frequently asked question handling',
      'Appointment and reminder management',
      'Hindi and English communication',
      'Personalized greetings and responses',
      'Call history and conversation summaries',
      'Configurable assistant personality',
    ],
    howItWorks: [
      {
        title: 'A call comes in',
        description:
          'The assistant picks up and greets the caller in a voice and tone you configure, so it always sounds like you.',
      },
      {
        title: 'It listens and responds',
        description:
          'Speech is converted to text, answered by the AI, and spoken back in real time — in Hindi or English.',
      },
      {
        title: 'You get the summary',
        description:
          'Every conversation is transcribed and summarised, so nothing important is lost between calls.',
      },
    ],
    perfectFor: [
      'Freelancers',
      'Independent consultants',
      'Doctors and professionals',
      'Tutors and coaches',
      'Individuals who receive frequent calls',
    ],
    benefits: [
      'Reduce interruptions',
      'Handle calls more efficiently',
      'Stay accessible to important contacts',
      'Save time on repetitive communication',
    ],
    ctaLabel: 'Get Started',
  },
  {
    id: 'small-business',
    category: 'Small Business AI',
    title: 'Small Local Business',
    shortDescription:
      'An intelligent AI receptionist for small businesses with 1–3 phone numbers. Automate customer calls, enquiries, bookings, and lead collection.',
    image: '/showcase/small-local-business.jpg',
    heroImage: '/showcase/small-local-business-hero.jpg',
    color: '#2B6BFF',
    gradient: 'linear-gradient(135deg, #2B6BFF, #B08CFF)',
    detailTitle: 'AI Voice Agent for Small Businesses',
    subtitle: 'Never miss a customer call again.',
    introduction:
      'An intelligent AI receptionist designed for small local businesses managing 1–3 phone numbers. It answers customer calls, handles common enquiries, provides business information, manages appointment requests, and captures potential leads.',
    scopeLabel: 'Built for',
    scopeValue: '1–3 business phone numbers',
    features: [
      'Support for 1–3 business phone numbers',
      'Incoming customer call handling',
      'Hindi and English conversations',
      'Business-specific AI knowledge base',
      'Product and service enquiries',
      'Appointment and reservation management',
      'Customer lead capture',
      'Customer name and contact information collection',
      'Call transcripts and summaries',
      'Call history and analytics',
      'Human-agent transfer when required',
      'Business-specific greetings and configurations',
    ],
    howItWorks: [
      {
        title: 'Your customer calls',
        description:
          'The AI receptionist answers on any of your business numbers with a greeting you set for your shop.',
      },
      {
        title: 'It answers from your knowledge',
        description:
          'Product questions, services, timings and prices are answered from the knowledge base you configure.',
      },
      {
        title: 'It books or captures the lead',
        description:
          'Appointment and reservation requests are handled, and the caller’s details are captured for your team.',
      },
    ],
    perfectFor: [
      'Local retail shops',
      'Restaurants and cafes',
      'Clinics',
      'Salons and spas',
      'Small real estate agencies',
      'Local service providers',
    ],
    benefits: [
      'Reduce missed customer calls',
      'Save employee time',
      'Improve customer response',
      'Capture potential leads',
      'Automate repetitive enquiries',
      'Provide consistent customer communication',
    ],
    ctaLabel: 'Start for Your Business',
    note: {
      title: 'Managing 4–5 phone numbers?',
      body: 'That sits between our small-business and multi-location tiers. Talk to us about a custom setup for your business.',
    },
  },
  {
    id: 'big-local-business',
    category: 'Multi-Location AI',
    title: 'Big Local Business',
    shortDescription:
      'A centralized AI voice solution for growing businesses managing more than 5 phone numbers, multiple branches, and customer-service teams.',
    image: '/showcase/big-local-business.jpg',
    heroImage: '/showcase/big-local-business-hero.jpg',
    color: '#C6FF3D',
    gradient: 'linear-gradient(135deg, #C6FF3D, #2B6BFF)',
    detailTitle: 'AI Voice Agent for Growing Businesses',
    subtitle: 'Manage multiple numbers. One intelligent platform.',
    introduction:
      'An advanced centralized voice AI solution for growing local businesses managing more than 5 phone numbers, multiple branches, departments, or customer-service teams.',
    scopeLabel: 'Built for',
    scopeValue: '5+ business phone numbers',
    features: [
      'Support for multiple business phone numbers',
      'Centralized call management',
      'Branch-specific AI configurations',
      'Department-wise call routing',
      'Intelligent call transfers',
      'Shared customer interaction history',
      'Advanced lead management',
      'Business-specific knowledge bases',
      'Advanced call analytics and reporting',
      'Role-based dashboard access',
      'Human-agent escalation',
      'Configurable business workflows',
    ],
    howItWorks: [
      {
        title: 'Calls arrive on any branch',
        description:
          'Each location and department keeps its own number, while you manage all of them from one place.',
      },
      {
        title: 'Every call is routed well',
        description:
          'The agent applies the configuration for that branch and transfers to the right team when a human is needed.',
      },
      {
        title: 'Performance is visible centrally',
        description:
          'Transcripts, lead data and call analytics roll up across every location for a single view.',
      },
    ],
    perfectFor: [
      'Hospital groups',
      'Restaurant chains',
      'Multi-branch retail stores',
      'Educational institutions',
      'Real estate companies',
      'Regional service businesses',
    ],
    benefits: [
      'Manage multiple locations centrally',
      'Organize customer enquiries',
      'Reduce repetitive employee work',
      'Improve call distribution',
      'Track performance across branches',
      'Scale customer communication',
    ],
    ctaLabel: 'Scale Your Business',
  },
  {
    id: 'enterprise',
    category: 'Enterprise AI Solutions',
    title: 'Big Company',
    shortDescription:
      'Enterprise-grade AI voice automation for large organizations with advanced call management, integrations, security, and custom workflows.',
    image: '/showcase/big-company.jpg',
    heroImage: '/showcase/big-company-hero.jpg',
    color: '#B08CFF',
    gradient: 'linear-gradient(135deg, #B08CFF, #FF5C39)',
    detailTitle: 'Enterprise AI Voice Agent',
    subtitle: 'Intelligent voice automation at enterprise scale.',
    introduction:
      'A customizable AI voice platform designed for large organizations with high call volumes, complex customer-service requirements, multiple departments, and advanced integration needs.',
    scopeLabel: 'Built for',
    scopeValue: 'Enterprise volumes and custom requirements',
    features: [
      'High-volume concurrent call handling',
      'Multiple departments and business units',
      'Advanced call routing and IVR integration',
      'Custom AI agents for different departments',
      'Advanced multilingual support',
      'CRM and ERP integrations',
      'Custom API integrations',
      'Enterprise knowledge management',
      'Advanced analytics and reporting',
      'Security controls and audit logs',
      'Human-agent collaboration',
      'Configurable deployment and support options',
    ],
    howItWorks: [
      {
        title: 'Calls arrive at scale',
        description:
          'Your existing routing and IVR rules decide which agent or department handles each call.',
      },
      {
        title: 'Specialised agents respond',
        description:
          'Each department can have its own agent, knowledge base and tone, matched to what that team needs.',
      },
      {
        title: 'Your systems stay in sync',
        description:
          'Integrations pass call outcomes, transcripts and customer context into the tools your teams already use.',
      },
    ],
    perfectFor: [
      'Large corporations',
      'Financial organizations',
      'Telecom companies',
      'Large hospital networks',
      'E-commerce companies',
      'Large customer-support operations',
    ],
    benefits: [
      'Automate complex communication workflows',
      'Manage large customer interaction volumes',
      'Integrate with existing business systems',
      'Improve operational efficiency',
      'Gain centralized visibility',
      'Customize AI workflows for organizational requirements',
    ],
    ctaLabel: 'Contact Sales',
  },
];

interface ShowcaseProps {
  className?: string;
}

export const Showcase = ({ className = '' }: ShowcaseProps) => {
  const wrapperRef = useRef<HTMLDivElement>(null);
  const cardsRef = useRef<HTMLDivElement[]>([]);
  const reducedMotion = getReducedMotion();
  const navigate = useNavigate();

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = services.find((s) => s.id === selectedId) ?? null;

  const closeModal = useCallback(() => setSelectedId(null), []);
  const openModal = useCallback((id: string) => setSelectedId(id), []);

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
      scale: 1.03,
    });
    return cleanup;
  }, [reducedMotion]);

  const setCardRef = (index: number) => (el: HTMLDivElement | null) => {
    cardsRef.current[index] = el || undefined;
  };

  const goToProject = () => {
    closeModal();
    navigate('/start-project');
  };

  return (
    <section id="showcase" className={`vv-showcase ${className}`} aria-labelledby="showcase-heading">
      <div className="showcase-header">
        <h2 id="showcase-heading" className="section-title">
          <span className="title-word">Selected</span>
          <span className="title-word title-word--gradient">Work</span>
        </h2>
        <p className="section-desc">
          AI voice solutions for individuals, local businesses and enterprises — each one shaped around how you
          actually take calls.
        </p>
      </div>

      <div ref={wrapperRef} className="showcase-wrapper">
        <div className="showcase-track" role="list">
          {services.map((service, i) => (
            <article
              key={service.id}
              ref={setCardRef(i)}
              className="showcase-card vv-tilt"
              role="listitem"
              onClick={() => openModal(service.id)}
              style={{ '--card-color': service.color, '--card-gradient': service.gradient }}
            >
              <div className="card-media">
                <img
                  src={service.image}
                  alt={service.detailTitle}
                  loading={i === 0 ? 'eager' : 'lazy'}
                  width="1200"
                  height="900"
                />
                <div className="card-gradient-overlay" style={{ background: service.gradient }} />
              </div>
              <div className="card-content">
                <span className="card-category" style={{ color: service.color }}>
                  {service.category}
                </span>
                <h3 className="card-title">{service.title}</h3>
                <p className="card-description">{service.shortDescription}</p>
                <button
                  type="button"
                  className="card-link vv-btn vv-btn--ghost vv-btn--sm"
                  onClick={(e) => {
                    e.stopPropagation();
                    openModal(service.id);
                  }}
                  aria-label={`View ${service.title} details`}
                >
                  <span className="btn-text">View Case</span>
                  <svg
                    width="16"
                    height="16"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.5"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M5 12h14M12 5l7 7-7 7" />
                  </svg>
                </button>
              </div>
              <div className="card-glow" style={{ background: service.gradient }} />
            </article>
          ))}
        </div>
      </div>

      {/* Scroll hint */}
      <div className="showcase-scroll-hint" aria-hidden="true">
        <svg
          width="24"
          height="24"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M19 12H5M12 5l-7 7 7 7" />
        </svg>
        <span>Scroll to explore</span>
      </div>

      <DetailDialog
        open={selected !== null}
        onClose={closeModal}
        labelledBy="showcase-modal-title"
        closeLabel={selected ? `Close ${selected.title} details` : 'Close details'}
        color={selected?.color}
        gradient={selected?.gradient}
      >
        {selected && (
          <>
            <div className="detail-head">
              <span className="detail-badge" style={{ color: selected.color }}>
                {selected.category}
              </span>
              <h3 id="showcase-modal-title" className="detail-title">
                {selected.detailTitle}
              </h3>
              <p className="detail-subtitle">{selected.subtitle}</p>
            </div>

            <div className="detail-hero">
              <img src={selected.heroImage} alt={selected.detailTitle} width="1600" height="900" />
              <div className="detail-hero-veil" style={{ background: selected.gradient }} />
            </div>

            <div className="detail-content">
              <p className="detail-intro">{selected.introduction}</p>

              <div className="detail-scope">
                <span className="detail-scope-label">{selected.scopeLabel}</span>
                <span className="detail-scope-value">{selected.scopeValue}</span>
              </div>

              <section className="detail-section">
                <h4 className="detail-heading">Key features</h4>
                <DetailFeatures items={selected.features} />
              </section>

              <section className="detail-section">
                <h4 className="detail-heading">How it works</h4>
                <DetailSteps steps={selected.howItWorks} />
              </section>

              <div className="detail-columns">
                <DetailListCard title="Perfect for" items={selected.perfectFor} />
                <DetailListCard title="Business benefits" items={selected.benefits} />
              </div>

              {selected.note && <DetailNote title={selected.note.title} body={selected.note.body} />}

              <DetailCta label={selected.ctaLabel} onClick={goToProject} />
            </div>
          </>
        )}
      </DetailDialog>
    </section>
  );
};

export default Showcase;
