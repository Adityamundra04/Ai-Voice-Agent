// ========================================
// VOICEVISION — SERVICES (Bento Grid)
// ========================================

import React, { useRef, useEffect, useState, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { gsap } from 'gsap';
import { animateReveal, getReducedMotion } from '../animation-utils';
import DetailDialog from './DetailDialog';
import { DetailFeatures, DetailSteps, DetailListCard, DetailNote, DetailCta } from './DetailContent';

interface DetailStep {
  title: string;
  description: string;
}

interface Service {
  id: string;
  /** Short uppercase label shown above the title in the detail dialog. */
  category: string;
  title: string;
  /** One-line promise shown under the title in the detail dialog. */
  tagline: string;
  description: string;
  icon: React.ReactNode;
  color: string;
  gradient: string;
  size: 'large' | 'small';
  features: string[];
  howItWorks: DetailStep[];
  useCase: string;
  benefits: string[];
  ctaLabel: string;
  /** Accuracy note where a capability depends on an integration or setup. */
  note?: { title: string; body: string };
}

const services: Service[] = [
  {
    id: 'call-handling',
    category: 'Core Capability',
    title: 'AI Call Handling',
    tagline: 'Never miss a customer call again.',
    description:
      'Your AI receptionist, always ready to answer customer calls. Automatically handle incoming calls, greet customers, understand enquiries and provide relevant responses.',
    color: '#FF5C39',
    gradient: 'linear-gradient(135deg, #FF5C39, #FFD84D)',
    size: 'large',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <path
          d="M20 14c-3 0-5 2-5 5 0 17 13 30 30 30 3 0 5-2 5-5v-4l-9-4-4 4c-7-3-10-6-13-13l4-4-4-9h-4z"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
          className="icon-stroke"
        />
        <path
          d="M44 14c3 3 5 6 5 10s-2 7-5 10"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <path
          d="M51 9c4 4 6 9 6 15s-2 11-6 15"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <circle cx="19" cy="24" r="3" fill="currentColor" />
        <circle cx="19" cy="40" r="3" fill="currentColor" />
      </svg>
    ),
    features: [
      'Automated incoming call answering',
      'Customer greeting and identification',
      'Frequently asked question handling',
      'Customer enquiry management',
      'Configurable business-hour availability',
      'Multiple simultaneous calls, subject to system capacity',
    ],
    howItWorks: [
      {
        title: 'A caller reaches your number',
        description:
          'When a call comes in, the AI picks up and greets the caller using the greeting configured for your business.',
      },
      {
        title: 'It understands the enquiry',
        description:
          'Speech is converted to text, so the agent understands what the caller needs and can answer from your business information.',
      },
      {
        title: 'It resolves or captures',
        description:
          'Common questions are answered immediately. Anything more specific is collected as an enquiry for your team.',
      },
    ],
    useCase:
      'A neighbourhood clinic switches on out-of-hours availability. A patient rings after closing time about a routine appointment — the AI greets them, confirms the opening hours from the clinic’s knowledge base and captures their name and number so the front desk can call back the next morning.',
    benefits: [
      'Fewer missed calls',
      'A consistent greeting on every call',
      'Staff freed from repetitive enquiries',
      'Every enquiry captured as a contactable record',
    ],
    ctaLabel: 'Get Started',
    note: {
      title: 'About concurrent calls',
      body: 'Handling more than one call at a time depends on the telephony and server capacity provisioned for your account.',
    },
  },
  {
    id: 'multilingual',
    category: 'Language Support',
    title: 'Multilingual AI Conversations',
    tagline: 'Speak to customers in the language they prefer.',
    description:
      'Communicate naturally with customers in their preferred language through intelligent, context-aware voice conversations.',
    color: '#2B6BFF',
    gradient: 'linear-gradient(135deg, #2B6BFF, #B08CFF)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <path
          d="M10 14h30v22H24l-8 8v-8h-6z"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
          className="icon-stroke"
        />
        <path
          d="M26 26h30v20H42l-7 7v-7h-9"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
          className="icon-stroke"
        />
        <path
          d="M18 22h14M18 28h8"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <circle cx="40" cy="36" r="3" fill="currentColor" />
      </svg>
    ),
    features: [
      'Hindi language support',
      'English language support',
      'Speech recognition',
      'Natural AI-generated responses',
      'Context-aware conversations',
      'Language preference handling',
    ],
    howItWorks: [
      {
        title: 'The caller speaks naturally',
        description:
          'The agent listens in the language the caller chooses, converting speech to text in real time.',
      },
      {
        title: 'The conversation keeps context',
        description:
          'Each reply is generated with the earlier turns in mind, so the agent never asks the customer to repeat themselves.',
      },
      {
        title: 'The reply is spoken back',
        description:
          'The answer is converted to natural speech in the same language, keeping the call flowing.',
      },
    ],
    useCase:
      'A support desk in Jaipur serves customers who switch between Hindi and English mid-sentence. The agent handles both without dropping the conversation or forcing the caller to repeat what they have already said.',
    benefits: [
      'Serve customers in their own language',
      'No need for callers to repeat context',
      'A consistent tone in both languages',
      'Fewer calls abandoned over a language barrier',
    ],
    ctaLabel: 'Get Started',
    note: {
      title: 'Language coverage',
      body: 'Hindi and English are the currently supported conversation languages. Additional languages depend on the speech and language models available to your deployment.',
    },
  },
  {
    id: 'business-knowledge',
    category: 'Business Context',
    title: 'Business Knowledge Integration',
    tagline: 'Your AI assistant knows your business.',
    description:
      'Give your AI assistant knowledge about your business so it can answer customer questions using your business information.',
    color: '#9355E8',
    gradient: 'linear-gradient(135deg, #B08CFF, #2B6BFF)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <ellipse
          cx="28"
          cy="16"
          rx="14"
          ry="6"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M14 16v14c0 3.3 6.3 6 14 6s14-2.7 14-6V16"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M14 28v14c0 3.3 6.3 6 14 6 2.2 0 4.3-.2 6-.6"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M46 28v8M42 32h8"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
      </svg>
    ),
    features: [
      'Business-specific knowledge base',
      'Product and service information',
      'Pricing and FAQs',
      'Business hours and location',
      'Policies and common enquiries',
      'Customized business responses',
    ],
    howItWorks: [
      {
        title: 'You add what matters',
        description:
          'Load the products, services, prices, FAQs, location, hours and policies your team answers calls about every day.',
      },
      {
        title: 'The agent grounds every answer',
        description:
          'Responses are drawn from that knowledge, so customers get consistent, accurate information instead of guesses.',
      },
      {
        title: 'You keep it current',
        description:
          'As prices or hours change, the knowledge is updated so the agent stays in step with the business.',
      },
    ],
    useCase:
      'A furniture retailer lists three sofas, each with a different price and lead time. A customer asks which one is in stock and how long delivery takes — the agent answers both from the store’s own product information.',
    benefits: [
      'Consistent answers every time',
      'Customers get accurate prices and details',
      'Less time spent repeating the same information',
      'New staff start with the same answers as the AI',
    ],
    ctaLabel: 'Get Started',
  },
  {
    id: 'appointments-leads',
    category: 'Conversation to Customer',
    title: 'Appointment & Lead Management',
    tagline: 'Turn every conversation into a next step.',
    description:
      'Turn customer conversations into valuable business opportunities by collecting enquiries, managing appointment requests and capturing potential leads.',
    color: '#B08CFF',
    gradient: 'linear-gradient(135deg, #B08CFF, #FF5C39)',
    size: 'large',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <rect
          x="10"
          y="16"
          width="34"
          height="34"
          rx="6"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M10 26h34M20 11v10M34 11v10"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <path
          d="M18 35l4 4 8-8"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="icon-stroke"
        />
        <circle
          cx="47"
          cy="43"
          r="9"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M47 39v4l3 2"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="icon-stroke"
        />
      </svg>
    ),
    features: [
      'Appointment requests',
      'Booking management through integrations',
      'Customer information collection',
      'Automatic lead capture',
      'Customer requirement identification',
      'Follow-up notifications through integrations',
    ],
    howItWorks: [
      {
        title: 'The agent qualifies the enquiry',
        description:
          'It identifies what the customer needs and collects the details required to help them — name, contact number, preferred time and requirement.',
      },
      {
        title: 'The request is captured',
        description:
          'The appointment request and lead details are recorded against the conversation, so nothing relies on someone remembering a phone call.',
      },
      {
        title: 'The booking is confirmed',
        description:
          'Once a booking integration is connected, the appointment is written straight into the calendar you already use.',
      },
    ],
    useCase:
      'A beauty salon takes no bookings while the receptionist is with a client. A caller asks for an appointment — the AI captures the service, date and contact number, confirms the request, and the booking appears in the salon’s calendar once the integration is connected.',
    benefits: [
      'Enquiries captured even when the team is busy',
      'A clear record of every lead',
      'Less time spent on manual data entry',
      'Better follow-up on warm enquiries',
    ],
    ctaLabel: 'Get Started',
    note: {
      title: 'Booking and notifications',
      body: 'Writing bookings into a calendar and sending follow-up notifications both require a connected booking or messaging integration. Without one, the agent still captures the request and the details for your team.',
    },
  },
  {
    id: 'call-routing',
    category: 'Right Person, Right Team',
    title: 'Smart Call Routing',
    tagline: 'Send every caller to the right place.',
    description:
      'Connect customers to the right department or human employee when additional assistance is required.',
    color: '#E8C035',
    gradient: 'linear-gradient(135deg, #FFD84D, #C6FF3D)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <circle
          cx="32"
          cy="32"
          r="8"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <circle
          cx="12"
          cy="14"
          r="5"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <circle
          cx="52"
          cy="14"
          r="5"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <circle
          cx="32"
          cy="54"
          r="5"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M16 17l9 9M48 17l-9 9M32 40v9"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <circle cx="32" cy="32" r="3" fill="currentColor" />
      </svg>
    ),
    features: [
      'Intelligent call routing',
      'Department-based call transfers',
      'Human-agent escalation',
      'Conversation context preservation',
      'Multiple phone number management',
      'Configurable call-handling workflows',
    ],
    howItWorks: [
      {
        title: 'The agent identifies the need',
        description:
          'It works out which department the caller needs from the conversation and the rules you configure.',
      },
      {
        title: 'The call is routed',
        description:
          'Incoming calls for different numbers can be handled by different configurations and sent to the matching team.',
      },
      {
        title: 'A human takes over with context',
        description:
          'If the caller needs a person, the conversation so far is passed along so nobody repeats the story.',
      },
    ],
    useCase:
      'A property company runs sales, support and tenancy teams. A caller asking about a viewing is routed to sales with the conversation summary attached, while a tenant reporting a repair goes straight to support.',
    benefits: [
      'Callers reach the right team the first time',
      'Callers don’t repeat their details to a second person',
      'Each number can have its own handling rules',
      'Less time spent transferring between departments',
    ],
    ctaLabel: 'Get Started',
    note: {
      title: 'Live call transfers',
      body: 'Transferring a live call to a human agent requires a telephony provider that supports call transfer. Where it isn’t available, the agent collects the details and flags the call for a person to return.',
    },
  },
  {
    id: 'analytics',
    category: 'Visibility & Control',
    title: 'Call Analytics & Reporting',
    tagline: 'See what your customers are actually calling about.',
    description:
      'Understand customer interactions and monitor business communication through centralized call records and reporting.',
    color: '#1A4FD6',
    gradient: 'linear-gradient(135deg, #2B6BFF, #C6FF3D)',
    size: 'small',
    icon: (
      <svg viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" className="service-icon">
        <rect
          x="11"
          y="13"
          width="42"
          height="38"
          rx="6"
          stroke="currentColor"
          strokeWidth="2"
          className="icon-stroke"
        />
        <path
          d="M21 42v-8M31 42V26M41 42v-13"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <path
          d="M17 22h8"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          className="icon-stroke"
        />
        <circle cx="47" cy="21" r="4" fill="currentColor" />
      </svg>
    ),
    features: [
      'Call history',
      'Conversation transcripts',
      'AI-generated call summaries',
      'Call duration statistics',
      'Customer enquiry insights',
      'Lead tracking',
      'Business communication reports',
    ],
    howItWorks: [
      {
        title: 'Every conversation is recorded',
        description:
          'Calls handled by the agent are stored with their transcript, duration and outcome so there is a single record of what happened.',
      },
      {
        title: 'Each call is summarised',
        description:
          'The AI condenses the conversation into a short summary — what the customer wanted and what happened next.',
      },
      {
        title: 'Patterns become visible',
        description:
          'Enquiry types, lead volume and call duration roll up into reports you can use to spot what customers need most.',
      },
    ],
    useCase:
      'A support manager reviews a week of calls and finds 40% of enquiries are the same pricing question. They add it to the knowledge base and repeat calls drop sharply the following week.',
    benefits: [
      'A searchable history of every AI-handled call',
      'Quick summaries instead of full transcripts',
      'Spot which questions are costing you time',
      'Evidence for planning staffing and coverage',
    ],
    ctaLabel: 'Get Started',
    note: {
      title: 'Reporting reflects collected data',
      body: 'Analytics are calculated from the calls actually recorded in your account. If call recording or storage is disabled for a number, its conversations won’t appear in the reports.',
    },
  },
];

interface ServicesProps {
  className?: string;
}

export const Services = ({ className = '' }: ServicesProps) => {
  const gridRef = useRef<HTMLDivElement>(null);
  const reducedMotion = getReducedMotion();
  const navigate = useNavigate();

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = services.find((s) => s.id === selectedId) ?? null;

  const closeDialog = useCallback(() => setSelectedId(null), []);
  const openDialog = useCallback((id: string) => setSelectedId(id), []);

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

  const goToProject = () => {
    closeDialog();
    navigate('/start-project');
  };

  return (
    <section className={`vv-services ${className}`} aria-labelledby="services-heading">
      <div className="services-header">
        <h2 id="services-heading" className="section-title">
          <span className="title-word">What Our AI</span>{' '}
          <span className="title-word title-word--gradient">Can Do</span>
        </h2>
        <p className="section-desc">
          Intelligent voice automation designed to simplify communication, manage customer interactions and
          help businesses deliver better customer experiences.
        </p>
      </div>

      <div ref={gridRef} className="services-grid" role="list">
        {services.map((service) => (
          <article
            key={service.id}
            className={`service-tile service-tile--${service.size}`}
            role="listitem"
            style={{ '--tile-color': service.color, '--tile-gradient': service.gradient }}
          >
            <button
              type="button"
              className="tile-button"
              onClick={() => openDialog(service.id)}
              aria-label={`View details for ${service.title}`}
            >
              <div className="tile-icon-wrap" style={{ background: service.gradient }}>
                <div className="tile-icon" style={{ color: service.color }}>
                  {service.icon}
                </div>
              </div>
              <div className="tile-content">
                <h3 className="tile-title">{service.title}</h3>
                <p className="tile-desc">{service.description}</p>
                <ul className="tile-features">
                  {service.features.slice(0, 4).map((feature) => (
                    <li key={feature} className="tile-feature-chip">
                      {feature}
                    </li>
                  ))}
                </ul>
              </div>
              <span className="tile-cta">
                <span className="tile-cta-label">View details</span>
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
              </span>
            </button>
            <div className="tile-glow" style={{ background: service.gradient }} />
            <div className="tile-border" style={{ borderColor: service.color }} />
          </article>
        ))}
      </div>

      <DetailDialog
        open={selected !== null}
        onClose={closeDialog}
        labelledBy="service-detail-title"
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
              <h3 id="service-detail-title" className="detail-title">
                {selected.title}
              </h3>
              <p className="detail-subtitle">{selected.tagline}</p>
            </div>

            <div className="detail-content">
              <p className="detail-intro">{selected.description}</p>

              <section className="detail-section">
                <h4 className="detail-heading">How it works</h4>
                <DetailSteps steps={selected.howItWorks} />
              </section>

              <section className="detail-section">
                <h4 className="detail-heading">Key features</h4>
                <DetailFeatures items={selected.features} />
              </section>

              <section className="detail-section detail-section--card detail-usecase">
                <h4 className="detail-heading">Business use case</h4>
                <p className="detail-usecase-text">{selected.useCase}</p>
              </section>

              <div className="detail-columns">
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

export default Services;
