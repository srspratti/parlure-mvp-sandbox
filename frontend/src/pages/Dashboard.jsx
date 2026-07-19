import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { motion } from 'framer-motion';
import {
  Flame, Trophy, Sparkles, BookOpen, Brain, Video, MessageCircle, Zap, ArrowRight, Star,
} from 'lucide-react';

export default function Dashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [enrollments, setEnrollments] = useState([]);
  const [dueCount, setDueCount] = useState(0);
  const [leaders, setLeaders] = useState([]);

  useEffect(() => {
    api.get('/me/stats').then(r => setStats(r.data)).catch(() => {});
    api.get('/enrollments/my').then(r => setEnrollments(r.data)).catch(() => {});
    api.get('/flashcards/due').then(r => setDueCount(r.data.length)).catch(() => {});
    api.get('/leaderboard?limit=5').then(r => setLeaders(r.data)).catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-10">
        <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
          <div className="accent-eyebrow">Bienvenue</div>
          <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight">
            Bonjour, <span className="italic text-bordeaux">{user?.name?.split(' ')[0]}</span>.
          </h1>
          <p className="text-ink-2 mt-2">Voici où vous en êtes aujourd'hui.</p>
        </motion.div>

        {/* Stats row */}
        <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-4" data-testid="dashboard-stats">
          <StatBlock icon={<Flame className="h-5 w-5" />} label="Série" value={stats?.streak ?? 0} suffix="jours" />
          <StatBlock icon={<Sparkles className="h-5 w-5" />} label="XP" value={stats?.xp ?? 0} />
          <StatBlock icon={<Trophy className="h-5 w-5" />} label="Niveau" value={stats?.level ?? 'A1'} />
          <StatBlock icon={<Brain className="h-5 w-5" />} label="À réviser" value={dueCount} suffix="cartes" highlight={dueCount > 0} />
        </div>

        {/* Main grid */}
        <div className="mt-10 grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left column – main actions */}
          <div className="lg:col-span-2 space-y-6">
            {/* Continue learning */}
            <Section title="Continuer l'apprentissage" data-testid="dashboard-continue">
              {enrollments.length === 0 ? (
                <EmptyState
                  icon={<BookOpen className="h-6 w-6" />}
                  title="Aucun cours en cours"
                  desc="Explorez le catalogue et inscrivez-vous à votre premier cours."
                  cta={<Link to="/courses"><Button className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="empty-courses-cta">Explorer les cours</Button></Link>}
                />
              ) : (
                <div className="space-y-3">
                  {enrollments.slice(0, 3).map(e => (
                    <Link
                      to={`/courses/${e.course_id}`} key={e.id}
                      className="hover-lift block rounded-2xl border border-[#E2D9D0] bg-white p-5"
                      data-testid={`enrolled-course-${e.course_id}`}
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="min-w-0">
                          <div className="text-xs text-bordeaux font-semibold uppercase tracking-wider">Cours</div>
                          <h3 className="font-display text-xl text-ink mt-1 truncate">{e.course_title}</h3>
                        </div>
                        <div className="text-right shrink-0">
                          <div className="text-2xl font-display text-bordeaux">{Math.round(e.progress_pct)}%</div>
                          <div className="text-xs text-ink-2">complété</div>
                        </div>
                      </div>
                      <Progress value={e.progress_pct} className="mt-3 h-1.5" />
                    </Link>
                  ))}
                </div>
              )}
            </Section>

            {/* Quick actions grid */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <QuickAction
                to="/flashcards" testId="quick-flashcards"
                icon={<Brain className="h-5 w-5" />}
                title="Cartes à réviser"
                desc={dueCount > 0 ? `${dueCount} carte(s) prête(s)` : 'Aucune carte due — bravo !'}
              />
              <QuickAction
                to="/practice" testId="quick-practice"
                icon={<Video className="h-5 w-5" />}
                title="Salle de conversation"
                desc="Parlez français 5-15 min avec un autre apprenant."
              />
              <QuickAction
                to="/ai-partner" testId="quick-ai"
                icon={<MessageCircle className="h-5 w-5" />}
                title="Amélie IA"
                desc="Aucun humain en ligne ? Chat avec l'IA."
              />
              <QuickAction
                to="/private-classes" testId="quick-private"
                icon={<Zap className="h-5 w-5" />}
                title="Cours privé"
                desc="Réservez un enseignant à la demande."
              />
            </div>
          </div>

          {/* Right column */}
          <div className="space-y-6">
            {/* Badges */}
            <Section title="Vos badges">
              {(stats?.badges ?? []).length === 0 ? (
                <div className="text-sm text-ink-2 rounded-2xl border border-dashed border-[#E2D9D0] p-6 text-center">
                  Continuez à apprendre pour débloquer votre premier badge.
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-3">
                  {stats.badges.map(b => (
                    <div key={b.id} className="rounded-xl border border-[#E2D9D0] bg-white p-4" data-testid={`badge-${b.id}`}>
                      <div className="h-9 w-9 rounded-lg bg-bordeaux/10 text-bordeaux grid place-items-center mb-2">
                        <Star className="h-5 w-5" />
                      </div>
                      <div className="font-display text-base text-ink leading-tight">{b.name}</div>
                      <div className="text-xs text-ink-2 mt-1 leading-snug">{b.description}</div>
                    </div>
                  ))}
                </div>
              )}
            </Section>

            {/* Leaderboard */}
            <Section title="Classement de la semaine">
              <div className="rounded-2xl border border-[#E2D9D0] bg-white overflow-hidden">
                {leaders.length === 0 && <div className="p-4 text-sm text-ink-2">Aucun classement encore.</div>}
                {leaders.map((u, i) => (
                  <div key={u.id} className={`flex items-center gap-3 px-4 py-3 ${i < leaders.length - 1 ? 'border-b border-[#E2D9D0]' : ''}`}>
                    <div className={`h-7 w-7 rounded-full grid place-items-center text-xs font-semibold ${
                      i === 0 ? 'bg-bordeaux text-white' : i === 1 ? 'bg-warm/20 text-warm' : 'bg-bone-2 text-ink-2'
                    }`}>
                      {i + 1}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="font-semibold text-sm text-ink truncate">{u.name}</div>
                      <div className="text-xs text-ink-2">{u.level}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-semibold text-bordeaux">{u.xp} XP</div>
                    </div>
                  </div>
                ))}
              </div>
            </Section>
          </div>
        </div>
      </div>
    </div>
  );
}

function StatBlock({ icon, label, value, suffix, highlight }) {
  return (
    <div className={`rounded-2xl border p-5 ${highlight ? 'border-bordeaux bg-bordeaux/5' : 'border-[#E2D9D0] bg-white'}`} data-testid={`stat-${label.toLowerCase()}`}>
      <div className={`h-8 w-8 rounded-lg grid place-items-center ${highlight ? 'bg-bordeaux text-white' : 'bg-bordeaux/10 text-bordeaux'}`}>{icon}</div>
      <div className="mt-3 font-display text-3xl text-ink leading-none">
        {value}
        {suffix && <span className="text-sm text-ink-2 ml-1 font-sans font-normal">{suffix}</span>}
      </div>
      <div className="mt-1 text-xs uppercase tracking-widest text-ink-2/70 font-semibold">{label}</div>
    </div>
  );
}

function Section({ title, children, ...rest }) {
  return (
    <section {...rest}>
      <h2 className="font-display text-2xl text-ink mb-4 tracking-tight">{title}</h2>
      {children}
    </section>
  );
}

function EmptyState({ icon, title, desc, cta }) {
  return (
    <div className="rounded-2xl border border-dashed border-[#E2D9D0] bg-white p-10 text-center">
      <div className="mx-auto h-12 w-12 rounded-xl bg-bordeaux/10 text-bordeaux grid place-items-center">{icon}</div>
      <h3 className="font-display text-xl mt-4 text-ink">{title}</h3>
      <p className="text-ink-2 mt-2 max-w-sm mx-auto">{desc}</p>
      <div className="mt-5">{cta}</div>
    </div>
  );
}

function QuickAction({ to, icon, title, desc, testId }) {
  return (
    <Link to={to} className="hover-lift rounded-2xl border border-[#E2D9D0] bg-white p-5 flex items-start gap-4" data-testid={testId}>
      <div className="h-10 w-10 rounded-lg bg-bordeaux/10 text-bordeaux grid place-items-center shrink-0">{icon}</div>
      <div className="min-w-0 flex-1">
        <div className="font-display text-lg text-ink leading-snug">{title}</div>
        <div className="text-sm text-ink-2 mt-0.5">{desc}</div>
      </div>
      <ArrowRight className="h-5 w-5 text-ink-2 shrink-0" />
    </Link>
  );
}
