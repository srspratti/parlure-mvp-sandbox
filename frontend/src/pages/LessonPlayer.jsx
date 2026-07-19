import React, { useEffect, useMemo, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';
import { ArrowLeft, CheckCircle2, XCircle, ChevronRight, Sparkles, BookOpen, Volume2 } from 'lucide-react';
import DOMPurify from 'dompurify';
import '@/components/app/rich-editor.css';

// Whitelist of tags/attrs the lesson editor (TipTap) can produce.
const SANITIZE_CONFIG = {
  ALLOWED_TAGS: ['p','br','strong','em','u','h1','h2','h3','h4','ul','ol','li','blockquote','a','code','pre','hr','span'],
  ALLOWED_ATTR: ['href','target','rel','class'],
  ALLOW_DATA_ATTR: false,
};

function sanitizeLessonHtml(html) {
  const clean = DOMPurify.sanitize(html || '', SANITIZE_CONFIG);
  // Force safe link targets
  return clean.replace(/<a /g, '<a rel="noopener noreferrer" target="_blank" ');
}

function isHtml(s) {
  return typeof s === 'string' && /<\/?(p|h[1-6]|ul|ol|li|strong|em|blockquote|div|br|a|span)\b/i.test(s);
}

export default function LessonPlayer() {
  const { id, lessonId } = useParams();
  const nav = useNavigate();
  const [course, setCourse] = useState(null);
  const [answers, setAnswers] = useState({}); // exId -> value
  const [feedback, setFeedback] = useState({}); // exId -> 'correct'|'wrong'
  const [savingReview, setSavingReview] = useState(false);

  useEffect(() => {
    api.get(`/courses/${id}`).then(r => setCourse(r.data));
  }, [id]);

  const lesson = useMemo(() => (course?.lessons || []).find(l => l.id === lessonId), [course, lessonId]);
  const idx = useMemo(() => (course?.lessons || []).findIndex(l => l.id === lessonId), [course, lessonId]);
  const nextLesson = course?.lessons?.[idx + 1];

  const checkExercise = (ex) => {
    const val = (answers[ex.id] || '').trim();
    if (!val) return;
    const correct = val.toLowerCase() === (ex.answer || '').toLowerCase();
    setFeedback(f => ({ ...f, [ex.id]: correct ? 'correct' : 'wrong' }));
    if (correct) toast.success('Correct !');
  };

  const complete = async () => {
    setSavingReview(true);
    try {
      // add all vocab as flashcards
      const vocab = lesson.vocabulary || [];
      await Promise.all(vocab.map(v => api.post('/flashcards', {
        front: v.fr, back: v.en, example: v.example, course_id: id,
      }).catch(() => null)));
      await api.post(`/courses/${id}/lessons/${lessonId}/complete`);
      toast.success('Leçon complétée ! +20 XP');
      if (nextLesson) nav(`/courses/${id}/lessons/${nextLesson.id}`);
      else nav(`/courses/${id}`);
    } catch (e) {
      toast.error('Erreur de sauvegarde');
    } finally {
      setSavingReview(false);
    }
  };

  const speak = (text) => {
    try {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = 'fr-FR';
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    } catch {}
  };

  if (!course) return <div className="min-h-screen bg-bone"><Nav /><div className="p-10 text-ink-2">Chargement…</div></div>;
  if (!lesson) return (
    <div className="min-h-screen bg-bone"><Nav />
      <div className="max-w-2xl mx-auto p-10 text-center">
        <h1 className="font-display text-3xl">Leçon introuvable</h1>
        <Link to={`/courses/${id}`}><Button className="mt-6 rounded-full bg-bordeaux text-white">Retour au cours</Button></Link>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-4xl mx-auto px-6 md:px-10 py-10">
        <Link to={`/courses/${id}`} className="inline-flex items-center gap-1.5 text-sm text-ink-2 hover:text-ink" data-testid="back-to-course">
          <ArrowLeft className="h-4 w-4" /> Retour au cours
        </Link>

        <div className="mt-6 accent-eyebrow">Leçon {idx + 1} sur {course.lessons.length}</div>
        <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight leading-tight">{lesson.title}</h1>
        {lesson.summary && <p className="text-lg text-ink-2 mt-3 leading-relaxed">{lesson.summary}</p>}

        {/* Content */}
        {lesson.content_md && (
          <article className="mt-10 rounded-2xl border border-[#E2D9D0] bg-white p-8 prose prose-slate max-w-none rich-editor" data-testid="lesson-content">
            {isHtml(lesson.content_md) ? (
              <div
                className="rich-editor-render !p-0"
                data-testid="lesson-html-content"
                dangerouslySetInnerHTML={{ __html: sanitizeLessonHtml(lesson.content_md) }}
              />
            ) : (
              <MarkdownLite text={lesson.content_md} />
            )}
          </article>
        )}

        {/* Vocabulary */}
        {(lesson.vocabulary || []).length > 0 && (
          <section className="mt-10">
            <h2 className="font-display text-2xl flex items-center gap-2 tracking-tight"><BookOpen className="h-5 w-5 text-bordeaux" /> Vocabulaire</h2>
            <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3" data-testid="vocab-grid">
              {lesson.vocabulary.map((v, i) => (
                <div key={i} className="rounded-2xl border border-[#E2D9D0] bg-white p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-display text-xl text-ink">{v.fr}</div>
                    <button onClick={() => speak(v.fr)} className="text-ink-2 hover:text-bordeaux" data-testid={`vocab-tts-${i}`}>
                      <Volume2 className="h-4 w-4" />
                    </button>
                  </div>
                  <div className="text-sm text-ink-2">{v.en}</div>
                  {v.example && <div className="text-xs text-ink-2/70 italic mt-2">« {v.example} »</div>}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Exercises */}
        {(lesson.exercises || []).length > 0 && (
          <section className="mt-10">
            <h2 className="font-display text-2xl flex items-center gap-2 tracking-tight"><Sparkles className="h-5 w-5 text-bordeaux" /> Exercices</h2>
            <div className="mt-4 space-y-4" data-testid="exercises-list">
              {lesson.exercises.map((ex, i) => (
                <ExerciseCard
                  key={ex.id || i}
                  ex={ex}
                  idx={i}
                  value={answers[ex.id]}
                  onChange={(v) => setAnswers(a => ({ ...a, [ex.id]: v }))}
                  onCheck={() => checkExercise(ex)}
                  fb={feedback[ex.id]}
                />
              ))}
            </div>
          </section>
        )}

        <div className="mt-12 flex items-center justify-between">
          <Link to={`/courses/${id}`}>
            <Button variant="ghost" className="text-ink hover:bg-bone-2">Fermer</Button>
          </Link>
          <Button onClick={complete} disabled={savingReview} className="rounded-full h-12 bg-bordeaux hover:bg-bordeaux-dark text-white px-6" data-testid="complete-lesson-btn">
            {nextLesson ? (<>Marquer terminé & continuer <ChevronRight className="h-4 w-4 ml-1" /></>) : (<>Terminer la leçon <CheckCircle2 className="h-4 w-4 ml-1" /></>)}
          </Button>
        </div>
      </div>
    </div>
  );
}

function ExerciseCard({ ex, idx, value, onChange, onCheck, fb }) {
  return (
    <div className={`rounded-2xl border p-5 ${fb === 'correct' ? 'border-emerald-500 bg-emerald-50' : fb === 'wrong' ? 'border-rose-400 bg-rose-50' : 'border-[#E2D9D0] bg-white'}`} data-testid={`exercise-${ex.id || idx}`}>
      <div className="text-xs uppercase tracking-widest font-semibold text-bordeaux">{ex.kind}</div>
      <div className="font-display text-xl mt-2 text-ink">{ex.prompt}</div>

      {ex.kind === 'mcq' && Array.isArray(ex.options) && (
        <RadioGroup value={value || ''} onValueChange={onChange} className="mt-4 grid gap-2">
          {ex.options.map((o, i) => (
            <label key={i} className="flex items-center gap-3 rounded-lg border border-[#E2D9D0] bg-white p-3 cursor-pointer hover:bg-bone-2">
              <RadioGroupItem value={o} id={`${ex.id}-${i}`} />
              <span>{o}</span>
            </label>
          ))}
        </RadioGroup>
      )}

      {(ex.kind === 'fill_blank' || ex.kind === 'translate') && (
        <Input
          value={value || ''}
          onChange={(e) => onChange(e.target.value)}
          className="mt-4 h-11 rounded-lg border-[#E2D9D0] bg-white focus-visible:ring-bordeaux"
          placeholder="Votre réponse…"
          data-testid={`exercise-input-${ex.id || idx}`}
        />
      )}

      <div className="mt-3 flex items-center gap-3">
        <Button onClick={onCheck} size="sm" className="rounded-full bg-slate hover:bg-ink text-white" data-testid={`exercise-check-${ex.id || idx}`}>Vérifier</Button>
        {fb === 'correct' && <div className="flex items-center gap-1 text-emerald-700 text-sm"><CheckCircle2 className="h-4 w-4" /> Correct</div>}
        {fb === 'wrong' && <div className="flex items-center gap-1 text-rose-600 text-sm"><XCircle className="h-4 w-4" /> Réponse : <span className="font-semibold">{ex.answer}</span></div>}
      </div>
      {fb && ex.explanation && <div className="mt-2 text-sm text-ink-2 italic">{ex.explanation}</div>}
    </div>
  );
}

/** Very light markdown renderer for headings/bullets/bold/italics/paragraphs. */
function MarkdownLite({ text }) {
  const blocks = text.split(/\n\n+/).map(b => b.trim());
  return (
    <>
      {blocks.map((b, i) => {
        if (b.startsWith('### ')) return <h3 key={i} className="font-display text-xl mt-6 mb-2 text-ink">{inline(b.slice(4))}</h3>;
        if (b.startsWith('## ')) return <h2 key={i} className="font-display text-2xl mt-6 mb-3 text-ink">{inline(b.slice(3))}</h2>;
        if (b.startsWith('# ')) return <h1 key={i} className="font-display text-3xl mt-6 mb-3 text-ink">{inline(b.slice(2))}</h1>;
        if (b.startsWith('- ') || b.startsWith('* ')) {
          const items = b.split('\n').map(l => l.replace(/^[-*]\s+/, ''));
          return <ul key={i} className="list-disc pl-5 my-3 space-y-1 text-ink-2">{items.map((it, j) => <li key={j}>{inline(it)}</li>)}</ul>;
        }
        return <p key={i} className="my-3 text-ink-2 leading-relaxed">{inline(b)}</p>;
      })}
    </>
  );
}
function inline(t) {
  // bold **x** and italics *x*
  const parts = [];
  let s = t;
  const push = (chunk) => parts.push(chunk);
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(s)) !== null) {
    if (m.index > last) push(s.slice(last, m.index));
    const tok = m[0];
    if (tok.startsWith('**')) push(<strong key={m.index} className="text-ink">{tok.slice(2, -2)}</strong>);
    else if (tok.startsWith('*')) push(<em key={m.index}>{tok.slice(1, -1)}</em>);
    else push(<code key={m.index} className="font-mono-lite text-xs bg-bone-2 rounded px-1.5 py-0.5">{tok.slice(1, -1)}</code>);
    last = m.index + tok.length;
  }
  if (last < s.length) push(s.slice(last));
  return parts;
}
