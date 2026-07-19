import React, { useEffect, useMemo, useState } from 'react';
import { useNavigate, useParams, Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api, API_BASE } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { Badge } from '@/components/ui/badge';
import RichEditor from '@/components/app/RichEditor';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter, DialogTrigger,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import {
  ArrowLeft, Save, Plus, Trash2, ChevronUp, ChevronDown, Upload, FileArchive, Sparkles, Loader2, X,
} from 'lucide-react';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DIALECTS = [
  { v: 'both', label: 'Standard' },
  { v: 'quebec', label: 'Québec' },
  { v: 'european', label: 'Europe' },
];

export default function CourseEditor() {
  const { id } = useParams();
  const nav = useNavigate();
  const [course, setCourse] = useState(null);
  const [meta, setMeta] = useState(null);
  const [savingMeta, setSavingMeta] = useState(false);
  const [uploadingScorm, setUploadingScorm] = useState(false);
  const [openLessonId, setOpenLessonId] = useState(null);

  useEffect(() => { load(); /* eslint-disable-next-line */ }, [id]);
  const load = async () => {
    try {
      const r = await api.get(`/courses/${id}`);
      setCourse(r.data);
      setMeta({
        title: r.data.title,
        description: r.data.description,
        level: r.data.level,
        dialect: r.data.dialect,
        cover_url: r.data.cover_url || '',
        tags: r.data.tags || [],
        published: r.data.published,
      });
    } catch { toast.error('Cours introuvable'); nav('/teacher'); }
  };

  const saveMeta = async () => {
    setSavingMeta(true);
    try {
      const r = await api.patch(`/courses/${id}`, meta);
      setCourse(r.data);
      toast.success('Enregistré');
    } catch { toast.error('Erreur'); }
    finally { setSavingMeta(false); }
  };

  const addLesson = async () => {
    try {
      const r = await api.post(`/courses/${id}/lessons`, {
        title: 'Nouvelle leçon',
        summary: '',
        content_md: '',
        duration_min: 15,
      });
      const fresh = await api.get(`/courses/${id}`);
      setCourse(fresh.data);
      setOpenLessonId(r.data.id);
      toast.success('Leçon ajoutée');
    } catch { toast.error('Erreur'); }
  };

  const updateLesson = async (lessonId, patch) => {
    const r = await api.patch(`/courses/${id}/lessons/${lessonId}`, patch);
    setCourse(r.data);
  };

  const removeLesson = async (lessonId) => {
    if (!window.confirm('Supprimer cette leçon ?')) return;
    await api.delete(`/courses/${id}/lessons/${lessonId}`);
    const fresh = await api.get(`/courses/${id}`);
    setCourse(fresh.data);
    toast.success('Leçon supprimée');
  };

  const moveLesson = async (lessonId, dir) => {
    if (!course) return;
    const ids = (course.lessons || []).map(l => l.id);
    const idx = ids.indexOf(lessonId);
    const next = idx + dir;
    if (next < 0 || next >= ids.length) return;
    [ids[idx], ids[next]] = [ids[next], ids[idx]];
    const r = await api.post(`/courses/${id}/lessons/reorder`, { lesson_ids: ids });
    setCourse(r.data);
  };

  const uploadScorm = async (file) => {
    if (!file) return;
    setUploadingScorm(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const token = localStorage.getItem('bonjour_token');
      const res = await fetch(`${API_BASE}/courses/${id}/scorm`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: fd,
      });
      if (!res.ok) {
        const j = await res.json().catch(() => ({}));
        throw new Error(j.detail || 'Upload failed');
      }
      toast.success('SCORM chargé avec succès');
      await load();
    } catch (e) {
      toast.error(e.message || 'Erreur lors du chargement');
    } finally {
      setUploadingScorm(false);
    }
  };

  const removeScorm = async () => {
    if (!window.confirm('Supprimer le package SCORM ?')) return;
    await api.delete(`/courses/${id}/scorm`);
    toast.success('SCORM supprimé');
    await load();
  };

  if (!course || !meta) {
    return <div className="min-h-screen bg-bone"><Nav /><div className="p-10 text-ink-2">Chargement…</div></div>;
  }

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-4xl mx-auto px-6 md:px-10 py-10">
        <Link to="/teacher" className="inline-flex items-center gap-1.5 text-sm text-ink-2 hover:text-ink" data-testid="editor-back-btn">
          <ArrowLeft className="h-4 w-4" /> Retour au tableau enseignant
        </Link>

        <div className="mt-6 flex items-end justify-between gap-4 flex-wrap">
          <div>
            <div className="accent-eyebrow">Éditer le cours</div>
            <h1 className="font-display text-3xl md:text-4xl text-ink mt-2 tracking-tight leading-tight">
              {course.title}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-2 text-sm text-ink-2 mr-2">
              <span>Publié</span>
              <Switch checked={!!meta.published} onCheckedChange={(v) => setMeta(m => ({ ...m, published: v }))} data-testid="editor-published-toggle" />
            </div>
            <Button onClick={saveMeta} disabled={savingMeta} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="editor-save-meta-btn">
              {savingMeta ? <Loader2 className="h-4 w-4 animate-spin" /> : <><Save className="h-4 w-4 mr-1.5" /> Enregistrer</>}
            </Button>
          </div>
        </div>

        {/* Metadata */}
        <section className="mt-8 rounded-3xl border border-[#E2D9D0] bg-white p-6 md:p-8 space-y-4" data-testid="editor-metadata-section">
          <h2 className="font-display text-2xl">Informations générales</h2>
          <div>
            <Label>Titre</Label>
            <Input value={meta.title} onChange={e => setMeta(m => ({ ...m, title: e.target.value }))} className="mt-1" data-testid="editor-title-input" />
          </div>
          <div>
            <Label>Description</Label>
            <Textarea rows={3} value={meta.description} onChange={e => setMeta(m => ({ ...m, description: e.target.value }))} className="mt-1" data-testid="editor-desc-input" />
          </div>
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div>
              <Label>Niveau</Label>
              <Select value={meta.level} onValueChange={(v) => setMeta(m => ({ ...m, level: v }))}>
                <SelectTrigger data-testid="editor-level-select"><SelectValue /></SelectTrigger>
                <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <Label>Dialecte</Label>
              <Select value={meta.dialect} onValueChange={(v) => setMeta(m => ({ ...m, dialect: v }))}>
                <SelectTrigger data-testid="editor-dialect-select"><SelectValue /></SelectTrigger>
                <SelectContent>{DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <Label>Image de couverture (URL)</Label>
              <Input value={meta.cover_url} onChange={e => setMeta(m => ({ ...m, cover_url: e.target.value }))} className="mt-1" placeholder="https://…" data-testid="editor-cover-input" />
            </div>
          </div>
        </section>

        {/* SCORM section */}
        <section className="mt-8 rounded-3xl border border-[#E2D9D0] bg-white p-6 md:p-8" data-testid="editor-scorm-section">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-bordeaux/10 text-bordeaux grid place-items-center">
              <FileArchive className="h-5 w-5" />
            </div>
            <div>
              <h2 className="font-display text-2xl leading-tight">Package SCORM 1.2</h2>
              <div className="text-sm text-ink-2">Chargez un .zip conforme SCORM 1.2 pour transformer ce cours en lecteur SCORM.</div>
            </div>
          </div>

          {course.is_scorm && course.scorm_url ? (
            <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 flex items-center justify-between gap-3">
              <div className="min-w-0">
                <div className="font-semibold text-emerald-800">Package chargé</div>
                <div className="text-xs text-emerald-700 font-mono-lite truncate">{course.scorm_url}</div>
              </div>
              <div className="flex gap-2 shrink-0">
                <Button onClick={() => nav(`/courses/${id}/scorm`)} variant="outline" className="rounded-full border-emerald-300 text-emerald-800 hover:bg-emerald-100" data-testid="editor-scorm-launch-btn">
                  Aperçu
                </Button>
                <Button onClick={removeScorm} variant="outline" className="rounded-full border-[#E2D9D0]" data-testid="editor-scorm-remove-btn">
                  <Trash2 className="h-4 w-4 mr-1" /> Supprimer
                </Button>
              </div>
            </div>
          ) : (
            <div className="mt-5">
              <label className="block rounded-2xl border-2 border-dashed border-[#E2D9D0] p-8 text-center cursor-pointer hover:border-bordeaux transition-colors" data-testid="editor-scorm-drop">
                <input type="file" accept=".zip,application/zip" onChange={e => uploadScorm(e.target.files?.[0])} className="hidden" data-testid="editor-scorm-file-input" />
                {uploadingScorm ? (
                  <div className="text-ink-2 flex items-center justify-center gap-2"><Loader2 className="h-4 w-4 animate-spin" /> Chargement…</div>
                ) : (
                  <div className="text-ink-2">
                    <Upload className="h-6 w-6 mx-auto mb-2 text-bordeaux" />
                    Cliquez pour choisir un fichier <span className="font-mono-lite">.zip</span> SCORM 1.2
                  </div>
                )}
              </label>
            </div>
          )}
        </section>

        {/* Lessons */}
        <section className="mt-8" data-testid="editor-lessons-section">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-2xl">Leçons ({(course.lessons || []).length})</h2>
            <Button onClick={addLesson} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="editor-add-lesson-btn">
              <Plus className="h-4 w-4 mr-1.5" /> Ajouter une leçon
            </Button>
          </div>

          {(course.lessons || []).length === 0 && (
            <div className="rounded-2xl border border-dashed border-[#E2D9D0] p-10 text-center bg-white text-ink-2">
              Aucune leçon. Cliquez sur « Ajouter une leçon » pour commencer.
            </div>
          )}

          <div className="space-y-3">
            {(course.lessons || []).map((l, idx) => (
              <LessonEditor
                key={l.id}
                lesson={l}
                idx={idx}
                total={course.lessons.length}
                open={openLessonId === l.id}
                onToggle={() => setOpenLessonId(openLessonId === l.id ? null : l.id)}
                onSave={(patch) => updateLesson(l.id, patch)}
                onDelete={() => removeLesson(l.id)}
                onMove={(dir) => moveLesson(l.id, dir)}
              />
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}

function LessonEditor({ lesson, idx, total, open, onToggle, onSave, onDelete, onMove }) {
  const [form, setForm] = useState({
    title: lesson.title,
    summary: lesson.summary || '',
    content_md: lesson.content_md || '',
    duration_min: lesson.duration_min || 15,
    vocabulary: lesson.vocabulary || [],
    exercises: lesson.exercises || [],
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setForm({
      title: lesson.title,
      summary: lesson.summary || '',
      content_md: lesson.content_md || '',
      duration_min: lesson.duration_min || 15,
      vocabulary: lesson.vocabulary || [],
      exercises: lesson.exercises || [],
    });
  }, [lesson]);

  const save = async () => {
    setSaving(true);
    try {
      await onSave(form);
      toast.success('Leçon enregistrée');
    } catch { toast.error('Erreur'); }
    finally { setSaving(false); }
  };

  return (
    <div className="rounded-2xl border border-[#E2D9D0] bg-white overflow-hidden" data-testid={`editor-lesson-${lesson.id}`}>
      <div className="flex items-center gap-3 p-4">
        <div className="h-9 w-9 rounded-full bg-bone-2 text-ink grid place-items-center font-display shrink-0">{idx + 1}</div>
        <button onClick={onToggle} className="flex-1 text-left min-w-0" data-testid={`editor-lesson-toggle-${lesson.id}`}>
          <div className="font-display text-lg text-ink truncate">{lesson.title}</div>
          <div className="text-xs text-ink-2 truncate">{lesson.summary}</div>
        </button>
        <div className="flex items-center gap-1 shrink-0">
          <button onClick={() => onMove(-1)} disabled={idx === 0} className="h-8 w-8 rounded-lg hover:bg-bone-2 disabled:opacity-30 grid place-items-center" title="Monter" data-testid={`editor-lesson-up-${lesson.id}`}>
            <ChevronUp className="h-4 w-4" />
          </button>
          <button onClick={() => onMove(1)} disabled={idx === total - 1} className="h-8 w-8 rounded-lg hover:bg-bone-2 disabled:opacity-30 grid place-items-center" title="Descendre" data-testid={`editor-lesson-down-${lesson.id}`}>
            <ChevronDown className="h-4 w-4" />
          </button>
          <button onClick={onDelete} className="h-8 w-8 rounded-lg hover:bg-rose-50 text-rose-600 grid place-items-center" title="Supprimer" data-testid={`editor-lesson-delete-${lesson.id}`}>
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {open && (
        <div className="border-t border-[#E2D9D0] bg-bone-2/40 p-5 space-y-4">
          <div>
            <Label>Titre</Label>
            <Input value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} className="mt-1" data-testid={`editor-lesson-title-${lesson.id}`} />
          </div>
          <div>
            <Label>Résumé</Label>
            <Input value={form.summary} onChange={e => setForm(f => ({ ...f, summary: e.target.value }))} className="mt-1" data-testid={`editor-lesson-summary-${lesson.id}`} />
          </div>
          <div>
            <Label>Contenu de la leçon</Label>
            <div className="mt-1">
              <RichEditor
                value={form.content_md}
                onChange={(v) => setForm(f => ({ ...f, content_md: v }))}
                placeholder="Rédigez le contenu de la leçon…"
                testId={`editor-lesson-content-${lesson.id}`}
              />
            </div>
          </div>
          <div>
            <Label>Durée (min)</Label>
            <Input type="number" min="1" value={form.duration_min} onChange={e => setForm(f => ({ ...f, duration_min: parseInt(e.target.value || '0', 10) }))} className="mt-1 max-w-[120px]" data-testid={`editor-lesson-duration-${lesson.id}`} />
          </div>

          {/* Vocabulary */}
          <VocabEditor
            items={form.vocabulary}
            onChange={(v) => setForm(f => ({ ...f, vocabulary: v }))}
            lessonId={lesson.id}
          />

          {/* Exercises */}
          <ExerciseEditor
            items={form.exercises}
            onChange={(v) => setForm(f => ({ ...f, exercises: v }))}
            lessonId={lesson.id}
          />

          <div className="pt-3 flex justify-end">
            <Button onClick={save} disabled={saving} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid={`editor-lesson-save-${lesson.id}`}>
              {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <><Save className="h-4 w-4 mr-1.5" /> Enregistrer la leçon</>}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

function VocabEditor({ items, onChange, lessonId }) {
  const [fr, setFr] = useState('');
  const [en, setEn] = useState('');
  const [ex, setEx] = useState('');
  const add = () => {
    if (!fr.trim() || !en.trim()) return;
    onChange([...(items || []), { fr, en, example: ex }]);
    setFr(''); setEn(''); setEx('');
  };
  return (
    <div>
      <Label>Vocabulaire ({items.length})</Label>
      <div className="mt-2 space-y-2">
        {items.map((v, i) => (
          <div key={i} className="flex items-center gap-2 rounded-lg border border-[#E2D9D0] bg-white p-2 text-sm">
            <div className="flex-1 min-w-0">
              <div className="font-semibold">{v.fr} <span className="text-ink-2 font-normal">— {v.en}</span></div>
              {v.example && <div className="text-xs text-ink-2 italic truncate">« {v.example} »</div>}
            </div>
            <button onClick={() => onChange(items.filter((_, x) => x !== i))} className="text-rose-600 hover:opacity-70" data-testid={`editor-vocab-remove-${lessonId}-${i}`}>
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
      <div className="mt-2 grid grid-cols-3 gap-2">
        <Input placeholder="Français" value={fr} onChange={e => setFr(e.target.value)} data-testid={`editor-vocab-fr-${lessonId}`} />
        <Input placeholder="Anglais" value={en} onChange={e => setEn(e.target.value)} data-testid={`editor-vocab-en-${lessonId}`} />
        <div className="flex gap-2">
          <Input placeholder="Exemple (opt.)" value={ex} onChange={e => setEx(e.target.value)} data-testid={`editor-vocab-ex-${lessonId}`} />
          <Button onClick={add} variant="outline" className="rounded-full border-[#E2D9D0] shrink-0" data-testid={`editor-vocab-add-${lessonId}`}><Plus className="h-4 w-4" /></Button>
        </div>
      </div>
    </div>
  );
}

function ExerciseEditor({ items, onChange, lessonId }) {
  const [kind, setKind] = useState('mcq');
  const [prompt, setPrompt] = useState('');
  const [answer, setAnswer] = useState('');
  const [options, setOptions] = useState('');
  const [explanation, setExplanation] = useState('');

  const add = () => {
    if (!prompt.trim() || !answer.trim()) return;
    const ex = { kind, prompt, answer, explanation };
    if (kind === 'mcq') {
      const opts = options.split('|').map(s => s.trim()).filter(Boolean);
      if (opts.length < 2) return toast.error('MCQ nécessite au moins 2 options (séparées par |)');
      ex.options = opts;
    }
    onChange([...(items || []), ex]);
    setPrompt(''); setAnswer(''); setOptions(''); setExplanation('');
  };

  return (
    <div>
      <Label>Exercices ({items.length})</Label>
      <div className="mt-2 space-y-2">
        {items.map((e, i) => (
          <div key={i} className="rounded-lg border border-[#E2D9D0] bg-white p-2 text-sm flex items-start gap-2">
            <Badge className="bg-bordeaux/10 text-bordeaux hover:bg-bordeaux/10 border-0 shrink-0 mt-0.5">{e.kind}</Badge>
            <div className="flex-1 min-w-0">
              <div className="font-semibold text-ink">{e.prompt}</div>
              <div className="text-xs text-ink-2">Réponse : <span className="font-semibold">{e.answer}</span></div>
            </div>
            <button onClick={() => onChange(items.filter((_, x) => x !== i))} className="text-rose-600 hover:opacity-70" data-testid={`editor-exercise-remove-${lessonId}-${i}`}>
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
      <div className="mt-2 space-y-2 rounded-lg border border-dashed border-[#E2D9D0] p-3">
        <div className="flex gap-2 flex-wrap items-end">
          <div className="w-32">
            <Label className="text-xs">Type</Label>
            <Select value={kind} onValueChange={setKind}>
              <SelectTrigger className="h-9" data-testid={`editor-exercise-kind-${lessonId}`}><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="mcq">QCM</SelectItem>
                <SelectItem value="fill_blank">Texte à trous</SelectItem>
                <SelectItem value="translate">Traduction</SelectItem>
              </SelectContent>
            </Select>
          </div>
          <Input placeholder="Question" value={prompt} onChange={e => setPrompt(e.target.value)} className="flex-1 min-w-[200px]" data-testid={`editor-exercise-prompt-${lessonId}`} />
          <Input placeholder="Réponse correcte" value={answer} onChange={e => setAnswer(e.target.value)} className="w-48" data-testid={`editor-exercise-answer-${lessonId}`} />
        </div>
        {kind === 'mcq' && (
          <Input placeholder="Options séparées par | (ex: chien|chat|oiseau|poisson)" value={options} onChange={e => setOptions(e.target.value)} data-testid={`editor-exercise-options-${lessonId}`} />
        )}
        <div className="flex gap-2">
          <Input placeholder="Explication (optionnel)" value={explanation} onChange={e => setExplanation(e.target.value)} className="flex-1" data-testid={`editor-exercise-explanation-${lessonId}`} />
          <Button onClick={add} variant="outline" className="rounded-full border-[#E2D9D0] shrink-0" data-testid={`editor-exercise-add-${lessonId}`}><Plus className="h-4 w-4" /></Button>
        </div>
      </div>
    </div>
  );
}
