import React from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import Nav from '@/components/app/Nav';
import { Button } from '@/components/ui/button';
import {
  ArrowRight, Sparkles, MessageCircle, Video, Brain, Zap, Trophy, GraduationCap,
  Globe, PenLine, Users, PlayCircle, BookOpen, Flame,
} from 'lucide-react';

const IMAGES = {
  hero: 'https://images.pexels.com/photos/9159002/pexels-photo-9159002.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940',
  paris: 'https://images.pexels.com/photos/17560312/pexels-photo-17560312.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940',
  quebec: 'https://images.pexels.com/photos/7316153/pexels-photo-7316153.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940',
  call: 'https://images.unsplash.com/photo-1586985564150-11ee04838034?crop=entropy&cs=srgb&fm=jpg&ixid=M3w4NjA2MDV8MHwxfHNlYXJjaHwzfHxvbmxpbmUlMjB0dXRvciUyMHZpZGVvJTIwY2FsbHxlbnwwfHx8fDE3ODQ0NTkyODF8MA&ixlib=rb-4.1.0&q=85',
};

const PHRASES = [
  'Bonjour', 'Comment ça va ?', 'Enchanté', 'À bientôt',
  'Un café, s’il vous plaît', 'C’est le fun', 'Tabarnouche',
  'Bonne journée', 'Je t’écoute', 'Allons-y',
];

export default function Landing() {
  return (
    <div className="min-h-screen bg-bone">
      <Nav />

      {/* Hero */}
      <section className="relative overflow-hidden" data-testid="landing-hero">
        <div className="max-w-[1360px] mx-auto px-6 md:px-10 pt-16 md:pt-24 pb-20 md:pb-28 grid grid-cols-1 md:grid-cols-12 gap-10 items-center">
          <div className="md:col-span-7">
            <motion.div
              initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}
              className="accent-eyebrow"
            >
              Learn French. Live it.
            </motion.div>
            <motion.h1
              initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, delay: 0.05 }}
              className="font-display text-5xl md:text-6xl lg:text-7xl text-ink leading-[1.02] tracking-tight mt-4"
            >
              A patient French tutor.
              <br />
              <span className="italic text-bordeaux">A generous city.</span>
              <br />
              A curriculum that adapts.
            </motion.h1>
            <motion.p
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8, delay: 0.15 }}
              className="mt-6 text-lg text-ink-2 max-w-xl leading-relaxed"
            >
              Bonjour is a modern French learning platform for adults. Live speaking rooms,
              private classes on demand, AI-generated courses when your teacher is busy —
              and spaced repetition that actually sticks. In <span className="font-semibold">Québécois</span> or <span className="font-semibold">Parisian</span>. You choose.
            </motion.p>
            <motion.div
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8, delay: 0.25 }}
              className="mt-8 flex items-center gap-4 flex-wrap"
            >
              <Link to="/signup">
                <Button size="lg" className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white px-7 h-12 text-base" data-testid="hero-signup-btn">
                  Start learning free <ArrowRight className="h-4 w-4 ml-2" />
                </Button>
              </Link>
              <Link to="/login" className="inline-flex items-center gap-2 text-ink hover:text-bordeaux transition-colors font-medium" data-testid="hero-login-link">
                <PlayCircle className="h-5 w-5" /> Watch a lesson
              </Link>
            </motion.div>
            <div className="mt-10 flex items-center gap-6 text-sm text-ink-2">
              <div className="flex -space-x-2">
                {[1,2,3,4].map(i => (
                  <div key={i} className={`h-8 w-8 rounded-full border-2 border-bone bg-gradient-to-br ${
                    ['from-bordeaux to-warm','from-slate to-bordeaux','from-warm to-bordeaux','from-bordeaux-light to-slate'][i-1]
                  }`} />
                ))}
              </div>
              <div>
                <span className="font-semibold text-ink">3,200+ learners</span> practicing this week
              </div>
            </div>
          </div>

          <div className="md:col-span-5 relative">
            <motion.div
              initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.8, delay: 0.2 }}
              className="relative rounded-[28px] overflow-hidden border border-[#E2D9D0] shadow-[0_30px_80px_-20px_rgba(139,30,65,0.18)]"
            >
              <img src={IMAGES.hero} alt="Learner" className="w-full h-[520px] object-cover" />
              <div className="absolute inset-0 grain opacity-30" />
              <div className="absolute bottom-4 left-4 right-4 rounded-2xl bg-bone/90 backdrop-blur-md p-4 border border-[#E2D9D0]">
                <div className="flex items-center gap-3">
                  <div className="h-10 w-10 rounded-full bg-bordeaux text-white grid place-items-center font-display">A</div>
                  <div>
                    <div className="text-sm font-semibold text-ink">Amélie · Speaking coach</div>
                    <div className="text-xs text-ink-2">« Prêt pour ta première conversation ? »</div>
                  </div>
                  <div className="ml-auto flex items-center gap-1.5 text-xs font-medium text-emerald-700 bg-emerald-50 px-2.5 py-1 rounded-full">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" /> En direct
                  </div>
                </div>
              </div>
            </motion.div>
            <div className="absolute -bottom-6 -left-6 rounded-2xl bg-white border border-[#E2D9D0] p-4 shadow-lg hidden md:block animate-float-slow">
              <div className="flex items-center gap-2">
                <Flame className="h-5 w-5 text-warm" />
                <div className="text-sm font-semibold">Streak · 14 jours</div>
              </div>
            </div>
          </div>
        </div>

        {/* Marquee */}
        <div className="border-y border-[#E2D9D0] bg-bone-2/60 overflow-hidden">
          <div className="marquee-track flex whitespace-nowrap py-4">
            {[...PHRASES, ...PHRASES].map((p, i) => (
              <div key={i} className="mx-8 font-display italic text-xl text-ink-2/70">{p}</div>
            ))}
          </div>
        </div>
      </section>

      {/* Features bento */}
      <section className="max-w-[1360px] mx-auto px-6 md:px-10 py-24" data-testid="landing-features">
        <div className="mb-14 grid grid-cols-1 md:grid-cols-12 gap-6 items-end">
          <div className="md:col-span-8">
            <div className="accent-eyebrow">Every way you learn</div>
            <h2 className="font-display text-4xl md:text-5xl text-ink mt-3 leading-tight tracking-tight">
              Reading. Writing. Listening.<br />
              <span className="italic text-bordeaux">Speaking, above all.</span>
            </h2>
          </div>
          <p className="md:col-span-4 text-ink-2 leading-relaxed">
            Every element on Bonjour is tuned for adult learners who want progress, not gimmicks.
            No cartoons. No lives. No shame.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
          <FeatureCard
            className="md:col-span-7 min-h-[320px]"
            icon={<Video className="h-6 w-6" />}
            title="5, 10, 15-minute speaking rooms"
            desc="Open a room and get matched with another learner or a fluent speaker. Real conversation, in real time — no scheduling ping pong."
            image={IMAGES.call}
            testId="feature-speaking"
          />
          <FeatureCard
            className="md:col-span-5 min-h-[320px]"
            icon={<GraduationCap className="h-6 w-6" />}
            title="Teacher-built or AI-completed"
            desc="Teachers can publish a full course, or just a syllabus of topics. Our AI fills in the rest — with your voice preserved."
            testId="feature-ai-course"
          />
          <FeatureCard
            className="md:col-span-4 min-h-[320px]"
            icon={<Brain className="h-6 w-6" />}
            title="Spaced repetition, SM-2"
            desc="Every word you learn is scheduled to reappear right before you'd forget it. Backed by decades of research."
            testId="feature-sr"
          />
          <FeatureCard
            className="md:col-span-4 min-h-[320px]"
            icon={<MessageCircle className="h-6 w-6" />}
            title="Amélie — AI conversation partner"
            desc="When no human is online, chat with Amélie. She corrects gently, translates on demand, and never gets tired."
            testId="feature-ai-partner"
          />
          <FeatureCard
            className="md:col-span-4 min-h-[320px]"
            icon={<Globe className="h-6 w-6" />}
            title="Québec & European French"
            desc="Set your dialect once. Every lesson, every flashcard, every phrase — tuned to your world."
            image={IMAGES.quebec}
            testId="feature-dialect"
          />
        </div>
      </section>

      {/* Two-column narrative */}
      <section className="relative bg-white border-y border-[#E2D9D0]" data-testid="landing-narrative">
        <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-24 grid grid-cols-1 md:grid-cols-12 gap-10 items-center">
          <div className="md:col-span-5">
            <div className="rounded-[28px] overflow-hidden border border-[#E2D9D0]">
              <img src={IMAGES.paris} alt="Paris" className="w-full h-[500px] object-cover" />
            </div>
          </div>
          <div className="md:col-span-6 md:col-start-7">
            <div className="accent-eyebrow">Designed for adults, not toddlers</div>
            <h2 className="font-display text-4xl md:text-5xl text-ink mt-3 leading-tight tracking-tight">
              A curriculum <span className="italic text-bordeaux">as serious as you are.</span>
            </h2>
            <div className="mt-8 space-y-6">
              <NarrativeItem
                icon={<PenLine className="h-5 w-5" />}
                title="From a syllabus to a full course in minutes"
                desc="Teachers upload topics, dates, and goals. Bonjour AI expands into full lessons with vocabulary, exercises, and cultural notes — reviewable before publishing."
              />
              <NarrativeItem
                icon={<Zap className="h-5 w-5" />}
                title="SCORM 1.2 compatible"
                desc="Institutions can drop existing SCORM packages into Bonjour and integrate them with the rest of the learning experience."
              />
              <NarrativeItem
                icon={<Trophy className="h-5 w-5" />}
                title="Gamification that respects your time"
                desc="Meaningful streaks, level progression tied to CEFR, and badges earned through practice — never through purchases."
              />
            </div>
            <Link to="/signup" className="mt-10 inline-flex">
              <Button size="lg" className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white px-7 h-12" data-testid="narrative-cta">
                Create your account <ArrowRight className="h-4 w-4 ml-2" />
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Three personas */}
      <section className="max-w-[1360px] mx-auto px-6 md:px-10 py-24" data-testid="landing-personas">
        <div className="mb-14">
          <div className="accent-eyebrow">Who is Bonjour for</div>
          <h2 className="font-display text-4xl md:text-5xl text-ink mt-3 leading-tight tracking-tight">
            Three roles. <span className="italic text-bordeaux">One shared language.</span>
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <PersonaCard
            icon={<BookOpen className="h-6 w-6" />}
            title="Learners"
            desc="Progress at your rhythm. Book private classes, join speaking rooms, or study alone with AI-guided courses and flashcards."
            testId="persona-learner"
          />
          <PersonaCard
            icon={<GraduationCap className="h-6 w-6" />}
            title="Teachers"
            desc="Publish full courses or a syllabus. Accept private class requests. Focus on teaching — let AI handle the busywork."
            testId="persona-teacher"
          />
          <PersonaCard
            icon={<Users className="h-6 w-6" />}
            title="Community"
            desc="Native French speakers earn XP by helping learners practice. Five minutes here, ten minutes there — build fluency together."
            testId="persona-community"
          />
        </div>
      </section>

      {/* Final CTA */}
      <section className="relative overflow-hidden bg-slate text-bone py-24" data-testid="landing-final-cta">
        <div className="absolute inset-0 grain opacity-10" />
        <div className="max-w-[1360px] mx-auto px-6 md:px-10 relative z-10">
          <div className="max-w-3xl">
            <div className="accent-eyebrow text-warm">Ready to begin?</div>
            <h2 className="font-display text-5xl md:text-6xl mt-3 leading-tight tracking-tight">
              Your first word of French<br />
              <span className="italic">is just a click away.</span>
            </h2>
            <p className="mt-6 text-bone/70 text-lg max-w-xl leading-relaxed">
              No credit card. No lives to lose. Just a warm, patient curriculum built for the way adults actually learn.
            </p>
            <div className="mt-8 flex gap-4 flex-wrap">
              <Link to="/signup">
                <Button size="lg" className="rounded-full bg-bordeaux hover:bg-bordeaux-light text-white px-7 h-12" data-testid="final-cta-signup">
                  Start free <Sparkles className="h-4 w-4 ml-2" />
                </Button>
              </Link>
              <Link to="/login">
                <Button size="lg" variant="ghost" className="rounded-full text-bone hover:bg-white/10 px-7 h-12" data-testid="final-cta-login">
                  I have an account
                </Button>
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="max-w-[1360px] mx-auto px-6 md:px-10 py-10 flex flex-wrap items-center justify-between gap-4 text-sm text-ink-2 border-t border-[#E2D9D0]">
        <div className="flex items-center gap-2">
          <div className="h-6 w-6 rounded-full bg-bordeaux grid place-items-center text-white font-display text-sm leading-none">B</div>
          <span className="font-display">Bonjour<span className="text-bordeaux">.</span></span>
          <span>· 2026</span>
        </div>
        <div>Made with soin, avec ❤ pour les apprenants du monde.</div>
      </footer>
    </div>
  );
}

function FeatureCard({ className = '', icon, title, desc, image, testId }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true }} transition={{ duration: 0.5 }}
      className={`hover-lift relative rounded-[24px] border border-[#E2D9D0] bg-white p-8 overflow-hidden ${className}`}
      data-testid={testId}
    >
      {image && (
        <div className="absolute inset-0 -z-0 opacity-25">
          <img src={image} alt="" className="w-full h-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-t from-white via-white/70 to-transparent" />
        </div>
      )}
      <div className="relative z-10">
        <div className="h-11 w-11 rounded-xl bg-bordeaux/10 text-bordeaux grid place-items-center">{icon}</div>
        <h3 className="font-display text-2xl md:text-3xl mt-6 text-ink tracking-tight leading-tight">{title}</h3>
        <p className="mt-3 text-ink-2 leading-relaxed max-w-md">{desc}</p>
      </div>
    </motion.div>
  );
}

function NarrativeItem({ icon, title, desc }) {
  return (
    <div className="flex gap-4">
      <div className="h-10 w-10 rounded-lg bg-bordeaux/10 text-bordeaux grid place-items-center shrink-0">{icon}</div>
      <div>
        <h4 className="font-display text-xl text-ink">{title}</h4>
        <p className="text-ink-2 mt-1 leading-relaxed">{desc}</p>
      </div>
    </div>
  );
}

function PersonaCard({ icon, title, desc, testId }) {
  return (
    <div className="hover-lift rounded-[24px] border border-[#E2D9D0] bg-white p-8" data-testid={testId}>
      <div className="h-11 w-11 rounded-xl bg-bordeaux/10 text-bordeaux grid place-items-center">{icon}</div>
      <h3 className="font-display text-3xl mt-6 text-ink tracking-tight">{title}</h3>
      <p className="mt-3 text-ink-2 leading-relaxed">{desc}</p>
    </div>
  );
}
