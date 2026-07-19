import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { motion } from 'framer-motion';
import { PenLine, Sparkles, Users, BookOpen, ArrowRight, Pencil, FileArchive } from 'lucide-react';

export default function TeacherDashboard() {
  const { user } = useAuth();
  const [courses, setCourses] = useState([]);
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get('/teacher/courses'),
      api.get('/private-classes/my'),
    ]).then(([c, p]) => {
      setCourses(c.data);
      setRequests(p.data.filter(x => x.status === 'requested'));
    }).finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-10">
        <motion.div initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
          <div className="accent-eyebrow">Espace enseignant</div>
          <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight">
            Bonjour, <span className="italic text-bordeaux">{user?.name?.split(' ')[0]}</span>.
          </h1>
          <p className="text-ink-2 mt-2">Publiez vos cours, laissez l'IA faire le brouillon, gardez la main sur la pédagogie.</p>
        </motion.div>

        <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-4" data-testid="teacher-stats">
          <StatBlock icon={<BookOpen className="h-5 w-5" />} label="Cours publiés" value={courses.filter(c => c.published).length} />
          <StatBlock icon={<Users className="h-5 w-5" />} label="Inscrits totaux" value={courses.reduce((a, c) => a + (c.enrolled_count || 0), 0)} />
          <StatBlock icon={<Sparkles className="h-5 w-5" />} label="Demandes en attente" value={requests.length} highlight={requests.length > 0} />
        </div>

        <div className="mt-10 grid grid-cols-1 md:grid-cols-3 gap-6">
          <Link
            to="/teacher/course-builder"
            className="hover-lift md:col-span-2 rounded-3xl border border-[#E2D9D0] bg-white p-8 flex items-center gap-6"
            data-testid="create-course-cta"
          >
            <div className="h-14 w-14 rounded-2xl bg-bordeaux text-white grid place-items-center">
              <PenLine className="h-6 w-6" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="font-display text-2xl">Créer un nouveau cours</div>
              <p className="text-ink-2 mt-1">Décrivez les objectifs, laissez l'IA générer le contenu, ajustez avant publication.</p>
            </div>
            <ArrowRight className="h-6 w-6 text-ink-2 shrink-0" />
          </Link>
          <Link
            to="/private-classes"
            className="hover-lift rounded-3xl border border-[#E2D9D0] bg-white p-8"
            data-testid="review-requests-cta"
          >
            <div className="h-11 w-11 rounded-xl bg-bordeaux/10 text-bordeaux grid place-items-center">
              <Users className="h-5 w-5" />
            </div>
            <div className="font-display text-2xl mt-4">Demandes privées</div>
            <p className="text-ink-2 mt-1 text-sm">{requests.length ? `${requests.length} en attente` : 'Aucune pour le moment'}</p>
          </Link>
        </div>

        <section className="mt-14">
          <h2 className="font-display text-3xl tracking-tight">Vos cours</h2>
          {loading ? (
            <div className="mt-6 text-ink-2">Chargement…</div>
          ) : courses.length === 0 ? (
            <div className="mt-6 rounded-2xl border border-dashed border-[#E2D9D0] p-10 text-center bg-white">
              <BookOpen className="h-10 w-10 mx-auto text-bordeaux" />
              <h3 className="font-display text-2xl mt-4">Aucun cours pour l'instant</h3>
              <p className="text-ink-2 mt-2">Cliquez sur « Créer un nouveau cours » pour commencer.</p>
            </div>
          ) : (
            <div className="mt-6 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5" data-testid="teacher-courses-grid">
              {courses.map(c => (
                <div key={c.id} className="hover-lift rounded-2xl border border-[#E2D9D0] bg-white p-6 flex flex-col" data-testid={`teacher-course-${c.id}`}>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge className="bg-white text-ink border border-[#E2D9D0] hover:bg-white">{c.level}</Badge>
                    {c.is_ai_generated && <Badge className="bg-bordeaux text-white border-0"><Sparkles className="h-3 w-3 mr-1" /> IA</Badge>}
                    {c.is_scorm && <Badge className="bg-slate text-bone border-0"><FileArchive className="h-3 w-3 mr-1" /> SCORM</Badge>}
                    {!c.published && <Badge className="bg-amber-100 text-amber-800 border-amber-200 border">Brouillon</Badge>}
                  </div>
                  <h3 className="font-display text-xl mt-3 leading-tight">{c.title}</h3>
                  <p className="text-sm text-ink-2 mt-2 line-clamp-2 flex-1">{c.description}</p>
                  <div className="mt-4 flex items-center gap-4 text-xs text-ink-2">
                    <div>{(c.lessons || []).length} leçons</div>
                    <div>{c.enrolled_count} inscrits</div>
                  </div>
                  <div className="mt-4 pt-4 border-t border-[#E2D9D0] flex items-center gap-2">
                    <Link to={`/courses/${c.id}`} className="text-sm text-ink-2 hover:text-bordeaux" data-testid={`teacher-course-view-${c.id}`}>
                      Voir
                    </Link>
                    <Link
                      to={`/teacher/courses/${c.id}/edit`}
                      className="ml-auto inline-flex items-center gap-1.5 text-sm font-semibold text-bordeaux hover:text-bordeaux-dark"
                      data-testid={`teacher-course-edit-${c.id}`}
                    >
                      <Pencil className="h-3.5 w-3.5" /> Éditer
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

function StatBlock({ icon, label, value, highlight }) {
  return (
    <div className={`rounded-2xl border p-5 ${highlight ? 'border-bordeaux bg-bordeaux/5' : 'border-[#E2D9D0] bg-white'}`}>
      <div className={`h-8 w-8 rounded-lg grid place-items-center ${highlight ? 'bg-bordeaux text-white' : 'bg-bordeaux/10 text-bordeaux'}`}>{icon}</div>
      <div className="mt-3 font-display text-3xl text-ink leading-none">{value}</div>
      <div className="mt-1 text-xs uppercase tracking-widest text-ink-2/70 font-semibold">{label}</div>
    </div>
  );
}
