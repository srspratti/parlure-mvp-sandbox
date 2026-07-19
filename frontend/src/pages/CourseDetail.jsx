import React, { useEffect, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { toast } from 'sonner';
import { ArrowRight, PlayCircle, Sparkles, CheckCircle2, Users, Clock, GraduationCap, FileArchive, Award } from 'lucide-react';
import { API_BASE } from '@/lib/api';

export default function CourseDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const [course, setCourse] = useState(null);
  const [enrollment, setEnrollment] = useState(null);
  const [enrolling, setEnrolling] = useState(false);

  useEffect(() => {
    api.get(`/courses/${id}`).then(r => setCourse(r.data)).catch(() => {});
    api.get('/enrollments/my').then(r => {
      const my = r.data.find(e => e.course_id === id);
      setEnrollment(my || null);
    }).catch(() => {});
  }, [id]);

  const enroll = async () => {
    setEnrolling(true);
    try {
      const r = await api.post(`/courses/${id}/enroll`);
      setEnrollment(r.data);
      toast.success('Inscription confirmée !');
    } catch (e) {
      toast.error('Impossible de s\'inscrire');
    } finally {
      setEnrolling(false);
    }
  };

  if (!course) return (
    <div className="min-h-screen bg-bone"><Nav /><div className="max-w-[1360px] mx-auto p-10 text-ink-2">Chargement…</div></div>
  );

  const downloadCert = async (e, courseId) => {
    e.preventDefault();
    try {
      const resp = await fetch(`${API_BASE}/certificate/${courseId}`, {
        headers: { Authorization: `Bearer ${localStorage.getItem('bonjour_token')}` },
      });
      if (!resp.ok) { toast.error('Certificat indisponible'); return; }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `certificat-bonjour.pdf`;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch { toast.error('Téléchargement échoué'); }
  };

  const lessons = course.lessons || [];
  const completed = new Set(enrollment?.completed_lessons || []);
  const startLesson = enrollment
    ? (lessons[enrollment.current_lesson_index || 0] || lessons[0])
    : lessons[0];

  return (
    <div className="min-h-screen bg-bone">
      <Nav />

      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-10">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-10">
          {/* Header block */}
          <div className="md:col-span-8">
            <Link to="/courses" className="text-sm text-ink-2 hover:text-ink" data-testid="back-to-courses">← Catalogue</Link>
            <div className="mt-4 flex items-center gap-2">
              <Badge className="bg-white text-ink border border-[#E2D9D0] hover:bg-white">{course.level}</Badge>
              <Badge className="bg-white text-ink border border-[#E2D9D0] hover:bg-white">
                {course.dialect === 'quebec' ? 'Québécois' : course.dialect === 'european' ? 'Européen' : 'Français standard'}
              </Badge>
              {course.is_ai_generated && <Badge className="bg-bordeaux text-white border-0"><Sparkles className="h-3 w-3 mr-1" /> IA</Badge>}
            </div>
            <h1 className="font-display text-4xl md:text-5xl text-ink mt-4 tracking-tight leading-tight">{course.title}</h1>
            <p className="text-ink-2 mt-4 leading-relaxed text-lg max-w-2xl">{course.description}</p>
            <div className="mt-6 flex flex-wrap items-center gap-6 text-sm text-ink-2">
              <div className="flex items-center gap-1.5"><GraduationCap className="h-4 w-4" /> {course.teacher_name || 'Enseignant Bonjour'}</div>
              <div className="flex items-center gap-1.5"><Users className="h-4 w-4" /> {course.enrolled_count} inscrits</div>
              <div className="flex items-center gap-1.5"><Clock className="h-4 w-4" /> {lessons.length} leçons</div>
            </div>
          </div>

          {/* CTA card */}
          <aside className="md:col-span-4">
            <div className="rounded-2xl border border-[#E2D9D0] bg-white p-6 sticky top-24" data-testid="course-cta-card">
              {course.is_scorm && course.scorm_url ? (
                <>
                  <div className="text-xs uppercase tracking-widest font-semibold text-bordeaux flex items-center gap-1.5">
                    <FileArchive className="h-3.5 w-3.5" /> Contenu SCORM 1.2
                  </div>
                  <h3 className="font-display text-2xl mt-2">Package interactif</h3>
                  <p className="text-sm text-ink-2 mt-2">Ce cours utilise un package SCORM avec suivi de progression intégré.</p>
                  {!enrollment ? (
                    <Button onClick={enroll} disabled={enrolling} className="mt-6 w-full rounded-full h-12 bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="enroll-btn">
                      {enrolling ? "Inscription…" : "S'inscrire au cours"} <ArrowRight className="h-4 w-4 ml-2" />
                    </Button>
                  ) : (
                    <>
                      <Progress value={enrollment.progress_pct} className="mt-4 h-2" />
                      <div className="mt-1 text-xs text-ink-2">{Math.round(enrollment.progress_pct)}% terminé</div>
                      <Button
                        onClick={() => nav(`/courses/${id}/scorm`)}
                        className="mt-6 w-full rounded-full h-12 bg-bordeaux hover:bg-bordeaux-dark text-white"
                        data-testid="launch-scorm-btn"
                      >
                        <PlayCircle className="h-4 w-4 mr-2" /> Lancer le SCORM
                      </Button>
                      {enrollment.progress_pct >= 100 && (
                        <a
                          href={`${API_BASE}/certificate/${id}`}
                          onClick={(e) => downloadCert(e, id)}
                          className="mt-3 inline-flex items-center justify-center gap-1.5 w-full rounded-full h-11 border border-bordeaux/30 text-bordeaux hover:bg-bordeaux/5 text-sm font-semibold"
                          data-testid="download-certificate-btn"
                        >
                          <Award className="h-4 w-4" /> Télécharger le certificat
                        </a>
                      )}
                    </>
                  )}
                </>
              ) : enrollment ? (
                <>
                  <div className="text-xs uppercase tracking-widest font-semibold text-bordeaux">Votre progression</div>
                  <div className="mt-2 flex items-baseline gap-2">
                    <div className="font-display text-4xl">{Math.round(enrollment.progress_pct)}%</div>
                    <div className="text-sm text-ink-2">complété</div>
                  </div>
                  <Progress value={enrollment.progress_pct} className="mt-3 h-2" />
                  <Button
                    onClick={() => nav(`/courses/${id}/lessons/${startLesson.id}`)}
                    className="mt-6 w-full rounded-full h-12 bg-bordeaux hover:bg-bordeaux-dark text-white"
                    data-testid="continue-lesson-btn"
                  >
                    <PlayCircle className="h-4 w-4 mr-2" />
                    Continuer la leçon
                  </Button>
                  {enrollment.progress_pct >= 100 && (
                    <a
                      href={`${API_BASE}/certificate/${id}?_t=${localStorage.getItem('bonjour_token')}`}
                      onClick={(e) => downloadCert(e, id)}
                      className="mt-3 inline-flex items-center justify-center gap-1.5 w-full rounded-full h-11 border border-bordeaux/30 text-bordeaux hover:bg-bordeaux/5 text-sm font-semibold"
                      data-testid="download-certificate-btn"
                    >
                      <Award className="h-4 w-4" /> Télécharger le certificat
                    </a>
                  )}
                </>
              ) : (
                <>
                  <div className="text-xs uppercase tracking-widest font-semibold text-bordeaux">Prêt à commencer ?</div>
                  <h3 className="font-display text-2xl mt-2">Inscrivez-vous, c'est gratuit</h3>
                  <p className="text-sm text-ink-2 mt-2">Accès complet aux leçons, exercices et cartes à réviser.</p>
                  <Button onClick={enroll} disabled={enrolling} className="mt-6 w-full rounded-full h-12 bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="enroll-btn">
                    {enrolling ? 'Inscription…' : "S'inscrire au cours"} <ArrowRight className="h-4 w-4 ml-2" />
                  </Button>
                </>
              )}
            </div>
          </aside>
        </div>

        {/* Lesson list */}
        <section className="mt-14">
          <h2 className="font-display text-3xl tracking-tight">Programme</h2>
          {course.is_scorm ? (
            <div className="mt-6 rounded-2xl border border-dashed border-[#E2D9D0] p-10 text-center bg-white">
              <FileArchive className="h-10 w-10 mx-auto text-bordeaux" />
              <p className="mt-3 text-ink-2">Ce cours est délivré comme un package SCORM 1.2. Utilisez le bouton « Lancer le SCORM » pour l'ouvrir.</p>
            </div>
          ) : lessons.length === 0 ? (
            <div className="mt-6 rounded-2xl border border-dashed border-[#E2D9D0] p-10 text-center bg-white">
              <p className="text-ink-2">L'enseignant n'a pas encore ajouté de leçons. Revenez bientôt.</p>
            </div>
          ) : (
            <ol className="mt-6 space-y-3" data-testid="lessons-list">
              {lessons.map((l, i) => {
                const isDone = completed.has(l.id);
                return (
                  <li key={l.id}>
                    <button
                      onClick={() => enrollment && nav(`/courses/${id}/lessons/${l.id}`)}
                      disabled={!enrollment}
                      className={`w-full text-left rounded-2xl border ${isDone ? 'bg-bordeaux/5 border-bordeaux/20' : 'bg-white border-[#E2D9D0]'} p-5 flex items-start gap-5 ${enrollment ? 'hover-lift cursor-pointer' : 'opacity-70 cursor-not-allowed'}`}
                      data-testid={`lesson-item-${l.id}`}
                    >
                      <div className={`h-10 w-10 rounded-full grid place-items-center shrink-0 font-display text-lg ${isDone ? 'bg-bordeaux text-white' : 'bg-bone-2 text-ink'}`}>
                        {isDone ? <CheckCircle2 className="h-5 w-5" /> : i + 1}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="font-display text-xl text-ink leading-tight">{l.title}</div>
                        <div className="text-sm text-ink-2 mt-1 line-clamp-2">{l.summary}</div>
                      </div>
                      <div className="text-xs text-ink-2/70 uppercase tracking-widest shrink-0 mt-1">
                        {l.duration_min || 15} min
                      </div>
                    </button>
                  </li>
                );
              })}
            </ol>
          )}
        </section>
      </div>
    </div>
  );
}
