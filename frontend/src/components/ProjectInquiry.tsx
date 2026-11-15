// ========================================
// VOICEVISION — PROJECT INQUIRY PAGE
// ========================================

import React, { useState, useRef, useEffect, useLayoutEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { getReducedMotion } from '../animation-utils';

gsap.registerPlugin(ScrollTrigger);

interface FormData {
  // Section 1: Your Information
  fullName: string;
  email: string;
  phone: string;
  company: string;
  website: string;
  
  // Section 2: What Do You Need?
  needs: string[];
  
  // Section 3: Agent Configuration
  agentName: string;
  language: string;
  voicePreference: string;
  communicationStyle: string;
  
  // Section 4: Required Features
  features: string[];
  
  // Section 5: Project Details
  monthlyVolume: string;
  staffCount: string;
  additionalRequirements: string;
  projectDescription: string;
  
  // Section 6: Budget and Timeline
  budgetRange: string;
  timeline: string;
}

interface FormErrors {
  fullName?: string;
  email?: string;
  phone?: string;
  company?: string;
  needs?: string;
  agentName?: string;
  features?: string;
}

const NEEDS_OPTIONS = [
  'Personal AI Receptionist',
  'Business AI Voice Agent',
  'Customer Support Voice Agent',
  'Appointment Booking Agent',
  'Custom AI Voice Solution',
];

const LANGUAGE_OPTIONS = [
  { value: 'hindi', label: 'Hindi' },
  { value: 'english', label: 'English' },
  { value: 'auto', label: 'Automatic Hindi/English switching' },
];

const VOICE_OPTIONS = [
  { value: 'female', label: 'Female' },
  { value: 'male', label: 'Male' },
  { value: 'no-preference', label: 'No preference' },
];

const STYLE_OPTIONS = [
  { value: 'professional', label: 'Professional' },
  { value: 'friendly', label: 'Friendly' },
  { value: 'conversational', label: 'Conversational' },
];

const FEATURES_OPTIONS = [
  'Incoming Call Handling',
  'WhatsApp Owner Relay',
  'Business FAQ and Knowledge Base',
  'Appointment Booking',
  'Google Calendar Integration',
  'Gmail Integration',
  'Call Transfer to Human',
  'Spam Detection',
  'SMS Follow-ups',
  'Call Analytics and Transcripts',
];

const BUDGET_OPTIONS = [
  { value: 'under-1000', label: 'Under $1,000/month' },
  { value: '1000-5000', label: '$1,000 - $5,000/month' },
  { value: '5000-10000', label: '$5,000 - $10,000/month' },
  { value: '10000-25000', label: '$10,000 - $25,000/month' },
  { value: '25000+', label: '$25,000+/month' },
  { value: 'custom', label: 'Custom / Enterprise' },
];

const TIMELINE_OPTIONS = [
  { value: 'asap', label: 'ASAP' },
  { value: '1-month', label: 'Within 1 month' },
  { value: '2-3-months', label: '2-3 months' },
  { value: '3-6-months', label: '3-6 months' },
  { value: 'flexible', label: 'Flexible / Planning phase' },
];

const VOLUME_OPTIONS = [
  { value: 'under-100', label: 'Under 100 calls/month' },
  { value: '100-500', label: '100-500 calls/month' },
  { value: '500-2000', label: '500-2,000 calls/month' },
  { value: '2000-5000', label: '2,000-5,000 calls/month' },
  { value: '5000+', label: '5,000+ calls/month' },
];

const STAFF_OPTIONS = [
  { value: '1', label: 'Just me' },
  { value: '2-5', label: '2-5 people' },
  { value: '6-20', label: '6-20 people' },
  { value: '21-50', label: '21-50 people' },
  { value: '50+', label: '50+ people' },
];

const INITIAL_FORM_DATA: FormData = {
  fullName: '',
  email: '',
  phone: '',
  company: '',
  website: '',
  needs: [],
  agentName: '',
  language: 'auto',
  voicePreference: 'no-preference',
  communicationStyle: 'professional',
  features: [],
  monthlyVolume: '',
  staffCount: '',
  additionalRequirements: '',
  projectDescription: '',
  budgetRange: '',
  timeline: '',
};

const INITIAL_ERRORS: FormErrors = {};

export const ProjectInquiry = () => {
  const navigate = useNavigate();
  const reducedMotion = false; // getReducedMotion() - simplified for now
  const formRef = useRef<HTMLFormElement>(null);
  const sectionRefs = useRef<(HTMLDivElement | null)[]>([]);
  
  const [currentStep, setCurrentStep] = useState(0);
  const [formData, setFormData] = useState<FormData>(INITIAL_FORM_DATA);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitStatus, setSubmitStatus] = useState<'idle' | 'submitting' | 'success' | 'error'>('idle');
  const [submitMessage, setSubmitMessage] = useState('');

  const totalSteps = 6;

  // Navigation handlers
  const nextStep = () => {
    if (validateStep(currentStep)) {
      if (currentStep < totalSteps - 1) {
        setCurrentStep(prev => prev + 1);
        scrollToSection(currentStep + 1);
      } else {
        handleSubmit();
      }
    }
  };

  const prevStep = () => {
    if (currentStep > 0) {
      setCurrentStep(prev => prev - 1);
      scrollToSection(currentStep - 1);
    }
  };

  const scrollToSection = (step: number) => {
    setTimeout(() => {
      const ref = sectionRefs.current[step];
      if (ref) {
        ref.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }, 100);
  };

  const validateStep = (step: number): boolean => {
    const newErrors: Record<string, string> = {};
    
    switch (step) {
      case 0: // Your Information
        if (!formData.fullName.trim()) newErrors.fullName = 'Full name is required';
        if (!formData.email.trim()) {
          newErrors.email = 'Email is required';
        } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(formData.email)) {
          newErrors.email = 'Please enter a valid email address';
        }
        if (!formData.phone.trim()) newErrors.phone = 'Phone number is required';
        else if (!/^[\d\s\-\+\(\)]{10,}$/.test(formData.phone)) {
          newErrors.phone = 'Please enter a valid phone number';
        }
        if (!formData.company.trim()) newErrors.company = 'Company name is required';
        break;
        
      case 1: // What Do You Need?
        if (formData.needs.length === 0) {
          newErrors.needs = 'Please select at least one option';
        }
        break;
        
      case 2: // Agent Configuration
        if (!formData.agentName.trim()) newErrors.agentName = 'Agent name is required';
        break;
        
      case 3: // Required Features
        if (formData.features.length === 0) {
          newErrors.features = 'Please select at least one feature';
        }
        break;
    }
    
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleChange = (field: keyof FormData, value: string | string[]) => {
    setFormData(prev => ({ ...prev, [field]: value }));
    if (errors[field as string]) {
      setErrors(prev => ({ ...prev, [field]: undefined }));
    }
  };

  const toggleArrayField = (field: 'needs' | 'features', value: string) => {
    setFormData(prev => {
      const current = prev[field] as string[];
      const newValue = current.includes(value)
        ? current.filter(v => v !== value)
        : [...current, value];
      return { ...prev, [field]: newValue };
    });
    if (errors[field]) {
      setErrors(prev => ({ ...prev, [field]: undefined }));
    }
  };

  const handleSubmit = async () => {
    if (!validateStep(currentStep)) return;
    
    setIsSubmitting(true);
    setSubmitStatus('submitting');
    setSubmitMessage('Submitting your project inquiry...');

    try {
      // Prepare submission data
      const submissionData = {
        ...formData,
        submittedAt: new Date().toISOString(),
      };

      // TODO: Replace with actual API endpoint when available
      // const response = await fetch('/api/project-inquiry', {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify(submissionData),
      // });

      // Simulate API call
      await new Promise(resolve => setTimeout(resolve, 1500));
      
      // Check if backend endpoint exists
      // const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8000';
      // const response = await fetch(`${backendUrl}/api/project-inquiry`, {
      //   method: 'POST',
      //   headers: { 'Content-Type': 'application/json' },
      //   body: JSON.stringify(submissionData),
      // });

      // For now, simulate success since backend endpoint may not exist yet
      const success = true; // Replace with: response.ok
      
      if (success) {
        setSubmitStatus('success');
        setSubmitMessage('Thank you! Your project inquiry has been submitted. Taking you to your live agent...');

        // Give the success state a beat, then drop the user straight into the
        // live voice agent so they can talk to it immediately.
        setTimeout(() => {
          navigate('/app/live');
        }, 1200);
      } else {
        throw new Error('Submission failed');
      }
    } catch (error) {
      setSubmitStatus('error');
      setSubmitMessage('Something went wrong. Please try again or email us directly at hello@voicevision.studio');
      console.error('Submission error:', error);
    } finally {
      setIsSubmitting(false);
    }
  };

  const goHome = () => {
    window.location.href = '/';
  };

  // Progress indicator
  const progress = ((currentStep + 1) / totalSteps) * 100;

  const stepLabels = [
    'Your Info',
    'Needs',
    'Agent Config',
    'Features',
    'Details',
    'Budget & Timeline',
  ];

  const stepDescriptions = [
    'Tell us about yourself and your company',
    'What type of AI voice agent do you need?',
    'Configure your agent\'s personality',
    'Select the features you need',
    'Tell us more about your project',
    'Budget and timeline expectations',
  ];

  const isFirstStep = currentStep === 0;
  const isLastStep = currentStep === totalSteps - 1;

  return (
    <div className="project-inquiry-page">
      {/* Navigation */}
      <nav className="project-nav" role="navigation" aria-label="Main navigation">
        <div className="nav-container">
          <a href="/" className="nav-logo" onClick={(e) => { e.preventDefault(); window.location.href = '/'; }}>
            <svg className="logo-mark" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" width="40" height="40">
              <circle cx="32" cy="32" r="28" stroke="currentColor" strokeWidth="2.5" strokeDasharray="176" strokeDashoffset="0">
                <animate attributeName="strokeDashoffset" from="176" to="0" dur="4s" repeatCount="indefinite" />
              </circle>
              <path d="M22 32 L30 40 L42 24" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" strokeDasharray="40" strokeDashoffset="40">
                <animate attributeName="strokeDashoffset" from="40" to="0" dur="2s" begin="1s" fill="freeze" />
              </path>
            </svg>
            <span className="logo-text">VOICE<span className="logo-accent">VISION</span></span>
          </a>
          
          <nav className="nav-links" aria-label="Main navigation">
            <a href="/" className="nav-link" onClick={(e) => { e.preventDefault(); window.location.href = '/'; }}>Home</a>
            <a href="#features" className="nav-link">Features</a>
            <a href="#pricing" className="nav-link">Pricing</a>
            <a href="#contact" className="nav-link">Contact</a>
            <a href="/app/live" className="nav-link" onClick={(e) => { e.preventDefault(); navigate('/app/live'); }}>Launch Agent</a>
          </nav>
          
          <button className="vv-btn vv-btn--ghost vv-btn--sm" onClick={() => window.location.href = '/'}>
            Back to Home
          </button>
        </div>
      </nav>

      {/* Progress Indicator */}
      <div className="progress-bar-container" aria-label="Form progress">
        <div className="progress-bar" role="progressbar" aria-valuenow={Math.round(progress)} aria-valuemin={0} aria-valuemax={100}>
          <div 
            className="progress-fill" 
            style={{ width: `${progress}%` }}
            aria-hidden="true"
          />
        </div>
        <div className="progress-steps" role="list" aria-label="Form steps">
          {stepLabels.map((label, index) => (
            <div 
              key={label} 
              className={`progress-step ${currentStep >= index ? 'active' : ''} ${currentStep === index ? 'current' : ''}`}
              role="listitem"
            >
              <span className="step-number">{index + 1}</span>
              <span className="step-label">{label}</span>
            </div>
          ))}
        </div>
      </div>

      <main className="project-inquiry-main" id="main-content">
        <div className="inquiry-container">
          {/* Progress Header */}
          <header className="inquiry-header">
            <h1 className="inquiry-title">Let&apos;s Build Your AI Voice Agent</h1>
            <p className="inquiry-subtitle">
              Tell us about your business and how you want your AI receptionist to handle conversations. 
              We&apos;ll help you create an intelligent voice experience tailored to your needs.
            </p>
          </header>

          {/* Form */}
          <form ref={formRef} className="inquiry-form" onSubmit={(e) => { e.preventDefault(); nextStep(); }} noValidate>
            {/* Step 1: Your Information */}
            <section ref={(el) => { sectionRefs.current[0] = el; }} className={`form-section ${currentStep === 0 ? 'active' : ''}`} aria-labelledby="step1-heading">
              <header className="section-header">
                <span className="section-number">01</span>
                <h2 id="step1-heading" className="section-title">Your Information</h2>
                <p className="section-description">Tell us about yourself and your company</p>
              </header>

              <div className="form-grid">
                <div className="form-field">
                  <label htmlFor="fullName" className="field-label">Full Name <span className="required" aria-hidden="true">*</span></label>
                  <input
                    type="text"
                    id="fullName"
                    name="fullName"
                    value={formData.fullName}
                    onChange={(e) => handleChange('fullName', e.target.value)}
                    className={`form-input ${errors.fullName ? 'error' : ''}`}
                    placeholder="John Doe"
                    required
                    autoComplete="name"
                    aria-invalid={errors.fullName ? 'true' : 'false'}
                    aria-describedby={errors.fullName ? 'fullName-error' : undefined}
                  />
                  {errors.fullName && <span id="fullName-error" className="field-error" role="alert">{errors.fullName}</span>}
                </div>

                <div className="form-field">
                  <label htmlFor="email" className="field-label">Work Email <span className="required" aria-hidden="true">*</span></label>
                  <input
                    type="email"
                    id="email"
                    name="email"
                    value={formData.email}
                    onChange={(e) => handleChange('email', e.target.value)}
                    className={`form-input ${errors.email ? 'error' : ''}`}
                    placeholder="john@company.com"
                    required
                    autoComplete="email"
                    aria-invalid={errors.email ? 'true' : 'false'}
                    aria-describedby={errors.email ? 'email-error' : undefined}
                  />
                  {errors.email && <span id="email-error" className="field-error" role="alert">{errors.email}</span>}
                </div>

                <div className="form-field">
                  <label htmlFor="phone" className="field-label">Phone Number <span className="required" aria-hidden="true">*</span></label>
                  <input
                    type="tel"
                    id="phone"
                    name="phone"
                    value={formData.phone}
                    onChange={(e) => handleChange('phone', e.target.value)}
                    className={`form-input ${errors.phone ? 'error' : ''}`}
                    placeholder="+1 (555) 123-4567"
                    required
                    autoComplete="tel"
                    aria-invalid={errors.phone ? 'true' : 'false'}
                    aria-describedby={errors.phone ? 'phone-error' : undefined}
                  />
                  {errors.phone && <span id="phone-error" className="field-error" role="alert">{errors.phone}</span>}
                </div>

                <div className="form-field">
                  <label htmlFor="company" className="field-label">Company / Business Name <span className="required" aria-hidden="true">*</span></label>
                  <input
                    type="text"
                    id="company"
                    name="company"
                    value={formData.company}
                    onChange={(e) => handleChange('company', e.target.value)}
                    className={`form-input ${errors.company ? 'error' : ''}`}
                    placeholder="Acme Inc."
                    required
                    autoComplete="organization"
                    aria-invalid={errors.company ? 'true' : 'false'}
                    aria-describedby={errors.company ? 'company-error' : undefined}
                  />
                  {errors.company && <span id="company-error" className="field-error" role="alert">{errors.company}</span>}
                </div>

                <div className="form-field">
                  <label htmlFor="website" className="field-label">Website <span className="optional">(optional)</span></label>
                  <input
                    type="url"
                    id="website"
                    name="website"
                    value={formData.website}
                    onChange={(e) => handleChange('website', e.target.value)}
                    className="form-input"
                    placeholder="https://company.com"
                    autoComplete="url"
                  />
                </div>
              </div>
            </section>

            {/* Step 2: What Do You Need? */}
            <section ref={(el) => { sectionRefs.current[1] = el; }} className={`form-section ${currentStep === 1 ? 'active' : ''}`} aria-labelledby="step2-heading">
              <header className="section-header">
                <span className="section-number">02</span>
                <h2 id="step2-heading" className="section-title">What Do You Need?</h2>
                <p className="section-description">Select the type of AI voice agent that fits your needs</p>
              </header>

              <div className="options-grid" role="group" aria-labelledby="step2-heading" aria-describedby="step2-desc">
                <p id="step2-desc" className="options-description">Select all that apply</p>
                {NEEDS_OPTIONS.map((option, index) => (
                  <label key={option} className={`option-card ${formData.needs.includes(option) ? 'selected' : ''}`}>
                    <input
                      type="checkbox"
                      value={option}
                      checked={formData.needs.includes(option)}
                      onChange={() => toggleArrayField('needs', option)}
                      className="option-input"
                      id={`need-${index}`}
                    />
                    <span className="option-content">
                      <span className="option-check" aria-hidden="true">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                          <polyline points="20 6 9 17 4 12" />
                        </svg>
                      </span>
                      <span className="option-label">{option}</span>
                    </span>
                  </label>
                ))}
                {errors.needs && <p className="field-error" role="alert">{errors.needs}</p>}
              </div>
            </section>

            {/* Step 3: Agent Configuration */}
            <section ref={(el) => { sectionRefs.current[2] = el; }} className={`form-section ${currentStep === 2 ? 'active' : ''}`} aria-labelledby="step3-heading">
              <header className="section-header">
                <span className="section-number">03</span>
                <h2 id="step3-heading" className="section-title">Agent Configuration</h2>
                <p className="section-description">Configure your agent&apos;s personality and behavior</p>
              </header>

              <div className="form-grid">
                <div className="form-field">
                  <label htmlFor="agentName" className="field-label">Agent Name <span className="required" aria-hidden="true">*</span></label>
                  <input
                    type="text"
                    id="agentName"
                    name="agentName"
                    value={formData.agentName}
                    onChange={(e) => handleChange('agentName', e.target.value)}
                    className={`form-input ${errors.agentName ? 'error' : ''}`}
                    placeholder="Alex, Maya, Jordan..."
                    required
                    aria-invalid={errors.agentName ? 'true' : 'false'}
                    aria-describedby={errors.agentName ? 'agentName-error' : undefined}
                  />
                  {errors.agentName && <span id="agentName-error" className="field-error" role="alert">{errors.agentName}</span>}
                </div>

                <div className="form-field">
                  <label htmlFor="language" className="field-label">Preferred Language</label>
                  <select
                    id="language"
                    name="language"
                    value={formData.language}
                    onChange={(e) => handleChange('language', e.target.value)}
                    className="form-select"
                  >
                    {LANGUAGE_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="voicePreference" className="field-label">Voice Preference</label>
                  <select
                    id="voicePreference"
                    name="voicePreference"
                    value={formData.voicePreference}
                    onChange={(e) => handleChange('voicePreference', e.target.value)}
                    className="form-select"
                  >
                    {VOICE_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="communicationStyle" className="field-label">Communication Style</label>
                  <select
                    id="communicationStyle"
                    name="communicationStyle"
                    value={formData.communicationStyle}
                    onChange={(e) => handleChange('communicationStyle', e.target.value)}
                    className="form-select"
                  >
                    {STYLE_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>
              </div>
            </section>

            {/* Step 4: Required Features */}
            <section ref={(el) => { sectionRefs.current[3] = el; }} className={`form-section ${currentStep === 3 ? 'active' : ''}`} aria-labelledby="step4-heading">
              <header className="section-header">
                <span className="section-number">04</span>
                <h2 id="step4-heading" className="section-title">Required Features</h2>
                <p className="section-description" id="step4-desc">Select all features your agent needs</p>
              </header>

              <div className="features-grid" role="group" aria-labelledby="step4-heading" aria-describedby="step4-desc">
                {FEATURES_OPTIONS.map((feature, index) => (
                  <label key={feature} className={`feature-card ${formData.features.includes(feature) ? 'selected' : ''}`}>
                    <input
                      type="checkbox"
                      value={feature}
                      checked={formData.features.includes(feature)}
                      onChange={() => toggleArrayField('features', feature)}
                      className="feature-input"
                      id={`feature-${index}`}
                    />
                    <span className="feature-content">
                      <span className="feature-check" aria-hidden="true">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                          <polyline points="20 6 9 17 4 12" />
                        </svg>
                      </span>
                      <span className="feature-label">{feature}</span>
                    </span>
                  </label>
                ))}
                {errors.features && <p className="field-error" role="alert">{errors.features}</p>}
              </div>
            </section>

            {/* Step 5: Project Details */}
            <section ref={(el) => { sectionRefs.current[4] = el; }} className={`form-section ${currentStep === 4 ? 'active' : ''}`} aria-labelledby="step5-heading">
              <header className="section-header">
                <span className="section-number">05</span>
                <h2 id="step5-heading" className="section-title">Project Details</h2>
                <p className="section-description">Tell us more about your project and requirements</p>
              </header>

              <div className="form-grid">
                <div className="form-field">
                  <label htmlFor="monthlyVolume" className="field-label">Expected Monthly Call Volume</label>
                  <select
                    id="monthlyVolume"
                    name="monthlyVolume"
                    value={formData.monthlyVolume}
                    onChange={(e) => handleChange('monthlyVolume', e.target.value)}
                    className="form-select"
                  >
                    <option value="">Select volume range</option>
                    {VOLUME_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="staffCount" className="field-label">Number of Staff Members</label>
                  <select
                    id="staffCount"
                    name="staffCount"
                    value={formData.staffCount}
                    onChange={(e) => handleChange('staffCount', e.target.value)}
                    className="form-select"
                  >
                    <option value="">Select team size</option>
                    {STAFF_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>

                <div className="form-field full-width">
                  <label htmlFor="additionalRequirements" className="field-label">Additional Requirements</label>
                  <textarea
                    id="additionalRequirements"
                    name="additionalRequirements"
                    value={formData.additionalRequirements}
                    onChange={(e) => handleChange('additionalRequirements', e.target.value)}
                    className="form-textarea"
                    rows={3}
                    placeholder="Any specific integrations, compliance requirements, or special features?"
                  />
                </div>

                <div className="form-field full-width">
                  <label htmlFor="projectDescription" className="field-label">Project Description</label>
                  <textarea
                    id="projectDescription"
                    name="projectDescription"
                    value={formData.projectDescription}
                    onChange={(e) => handleChange('projectDescription', e.target.value)}
                    className="form-textarea"
                    rows={4}
                    placeholder="Describe your project, goals, and how you envision the AI voice agent helping your business..."
                  />
                </div>
              </div>
            </section>

            {/* Step 6: Budget & Timeline */}
            <section ref={(el) => { sectionRefs.current[5] = el; }} className={`form-section ${currentStep === 5 ? 'active' : ''}`} aria-labelledby="step6-heading">
              <header className="section-header">
                <span className="section-number">06</span>
                <h2 id="step6-heading" className="section-title">Budget & Timeline</h2>
                <p className="section-description">Help us understand your investment and timeline expectations</p>
              </header>

              <div className="form-grid">
                <div className="form-field">
                  <label htmlFor="budgetRange" className="field-label">Budget Range</label>
                  <select
                    id="budgetRange"
                    name="budgetRange"
                    value={formData.budgetRange}
                    onChange={(e) => handleChange('budgetRange', e.target.value)}
                    className="form-select"
                  >
                    <option value="">Select budget range</option>
                    {BUDGET_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>

                <div className="form-field">
                  <label htmlFor="timeline" className="field-label">Expected Launch Timeline</label>
                  <select
                    id="timeline"
                    name="timeline"
                    value={formData.timeline}
                    onChange={(e) => handleChange('timeline', e.target.value)}
                    className="form-select"
                  >
                    <option value="">Select timeline</option>
                    {TIMELINE_OPTIONS.map(opt => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>

                <div className="form-field full-width">
                  <p className="privacy-notice">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                      <path d="M9 12l2 2 4-4" />
                    </svg>
                    <span>We respect your privacy. Your information will only be used to contact you about your project inquiry and will never be shared with third parties.</span>
                  </p>
                </div>
              </div>
            </section>
          </form>

          {/* Navigation Controls */}
          <div className="form-navigation">
            <button
              type="button"
              className="vv-btn vv-btn--ghost"
              onClick={prevStep}
              disabled={isFirstStep}
              aria-disabled={isFirstStep}
              aria-label="Previous step"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M19 12H5M12 19l-7-7 7-7" />
              </svg>
              <span>Previous</span>
            </button>

            <div className="nav-spacer" />

            {isLastStep ? (
              <button
                type="button"
                className="vv-btn vv-btn--primary vv-btn--xl"
                onClick={handleSubmit}
                disabled={isSubmitting}
                aria-busy={isSubmitting}
              >
                {isSubmitting ? (
                  <>
                    <span className="btn-spinner" aria-hidden="true" />
                    <span className="btn-text">Submitting...</span>
                  </>
                ) : (
                  <>
                    <span className="btn-text">Submit Project Inquiry</span>
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <path d="M5 12h14M12 5l7 7-7 7" />
                    </svg>
                  </>
                )}
              </button>
            ) : (
              <button
                type="button"
                className="vv-btn vv-btn--primary"
                onClick={nextStep}
                disabled={isSubmitting}
                aria-busy={isSubmitting}
              >
                <span className="btn-text">Continue</span>
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <path d="M5 12h14M12 5l7 7-7 7" />
                </svg>
              </button>
            )}

            <button
              type="button"
              className="vv-btn vv-btn--ghost"
              onClick={() => navigate('/')}
              aria-label="Back to Home"
            >
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M18 15l-6-6-6 6" />
              </svg>
              <span>Back to Home</span>
            </button>
          </div>

          {/* Success/Error Message */}
          {submitStatus === 'success' && (
            <div className="submit-message success" role="alert">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                <polyline points="22 4 12 14.01 9 11.01" />
              </svg>
              <h3>Inquiry Submitted Successfully!</h3>
              <p>{submitMessage}</p>
              <div className="submit-message-actions">
                <button className="vv-btn vv-btn--primary" onClick={() => navigate('/app/live')}>
                  Launch Live Agent
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M5 12h14M12 5l7 7-7 7" />
                  </svg>
                </button>
                <button className="vv-btn vv-btn--ghost" onClick={() => navigate('/')}>
                  Return to Home
                </button>
              </div>
            </div>
          )}

          {submitStatus === 'error' && (
            <div className="submit-message error" role="alert">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="12" cy="12" r="10" />
                <line x1="15" y1="9" x2="9" y2="15" />
                <line x1="9" y1="9" x2="15" y2="15" />
              </svg>
              <h3>Submission Failed</h3>
              <p>{submitMessage}</p>
              <button className="vv-btn vv-btn--ghost" onClick={() => setSubmitStatus('idle')}>
                Try Again
              </button>
            </div>
          )}

          {/* Footer Note */}
          <footer className="inquiry-footer">
            <p>Questions? <a href="mailto:hello@voicevision.studio">Email us</a> or <a href="tel:+15551234567">call us</a></p>
          </footer>
        </div>
      </main>
    </div>
  );
};

export default ProjectInquiry;