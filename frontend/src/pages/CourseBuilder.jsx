import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';
import { toast } from 'sonner';
import { Sparkles, Loader2, PenLine, Wand2, Plus, X } from 'lucide-react';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DIALECTS = [
  { v: 'both', label: 'Standard' },
  { v: 'quebec', label: 'Québec' },
  { v: 'european', label: 'Europe' },
];

export default function CourseBuilder() {
  const nav = useNavigate();
  const [useAI, setUseAI] = useState(true);
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    title: '',
    description: '',
    level: 'A1',
    dialect: 'both',
    schedule: '',
    topics: [],
    lessons_count: 5,
  });
  const [topicInput, setTopicInput] = useState('');

  const addTopic = () => {
    const t = topicInput.trim();
    if (t) {
      setForm(f => ({ ...f, topics: [...f.topics, t] }));
      setTopicInput('');
    }
  };
  const removeTopic = (i) => setForm(f => ({ ...f, topics: f.topics.filter((_, x) => x !== i) }));

  const submit = async () => {
    if (!form.title.trim()) { toast.error('Titre requis'); return; }
    if (useAI && form.topics.length === 0) { toast.error('Ajoutez au moins un sujet pour l\'IA'); return; }
    setLoading(true);
    try {
      if (useAI) {
        const r = await api.post('/courses/ai-generate', {
          title: form.title,
          description: form.description || undefined,
          level: form.level,
          dialect: form.dialect,
          topics: form.topics,
          lessons_count: parseInt(form.lessons_count, 10),
        });
        toast.success('Cours généré avec succès !');
        nav(`/teacher/courses/${r.data.id}/edit`);
      } else {
        const r = await api.post('/courses', {
          title: form.title,
          description: form.description,
          level: form.level,
          dialect: form.dialect,
          schedule: form.schedule,
          topics: form.topics,
        });
        toast.success('Cours créé (brouillon)');
        nav(`/teacher/courses/${r.data.id}/edit`);
      }
    } catch (e) {
      toast.error(e?.response?.data?.detail || 'Erreur lors de la création');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-4xl mx-auto px-6 md:px-10 py-10">
        <div className="accent-eyebrow">Nouveau cours</div>
        <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight leading-tight">
          Un cours en quelques minutes.
        </h1>
        <p className="text-ink-2 mt-3 max-w-xl">Choisissez : générez tout avec l'IA, ou construisez manuellement. Vous pouvez toujours modifier après.</p>

        <div className="mt-8 rounded-3xl border border-[#E2D9D0] bg-white p-6 md:p-8">
          <div className="flex items-center gap-4 pb-6 border-b border-[#E2D9D0]">
            <div className={`h-10 w-10 rounded-xl grid place-items-center ${useAI ? 'bg-bordeaux text-white' : 'bg-bone-2 text-ink'}`}>
              {useAI ? <Wand2 className="h-5 w-5" /> : <PenLine className="h-5 w-5" />}
            </div>
            <div className="flex-1">
              <div className="font-display text-xl">{useAI ? 'Mode IA' : 'Mode manuel'}</div>
              <div className="text-sm text-ink-2">
                {useAI
                  ? 'Fournissez les topics, l\'IA génère leçons, vocabulaire et exercices.'
                  : 'Créez un brouillon vide. Vous ajouterez les leçons manuellement.'}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-xs text-ink-2">IA</span>
              <Switch checked={useAI} onCheckedChange={setUseAI} data-testid="ai-mode-toggle" />
            </div>
          </div>

          <div className="pt-6 space-y-5">
            <div>
              <Label>Titre du cours</Label>
              <Input value={form.title} onChange={e => setForm(f => ({ ...f, title: e.target.value }))} placeholder="Ex: Français pour l'entreprise à Montréal" className="mt-1" data-testid="course-title-input" />
            </div>

            <div>
              <Label>Description {useAI && <span className="text-ink-2 text-xs">(optionnel — l'IA améliorera)</span>}</Label>
              <Textarea rows={3} value={form.description} onChange={e => setForm(f => ({ ...f, description: e.target.value }))} placeholder="À qui s'adresse ce cours, quels sont les objectifs…" className="mt-1" data-testid="course-desc-input" />
            </div>

            <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
              <div>
                <Label>Niveau CEFR</Label>
                <Select value={form.level} onValueChange={(v) => setForm(f => ({ ...f, level: v }))}>
                  <SelectTrigger data-testid="course-level-select"><SelectValue /></SelectTrigger>
                  <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l}</SelectItem>)}</SelectContent>
                </Select>
              </div>
              <div>
                <Label>Dialecte</Label>
                <Select value={form.dialect} onValueChange={(v) => setForm(f => ({ ...f, dialect: v }))}>
                  <SelectTrigger data-testid="course-dialect-select"><SelectValue /></SelectTrigger>
                  <SelectContent>{DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}</SelectContent>
                </Select>
              </div>
              {useAI && (
                <div>
                  <Label>Nombre de leçons</Label>
                  <Input type="number" min="1" max="12" value={form.lessons_count} onChange={e => setForm(f => ({ ...f, lessons_count: e.target.value }))} data-testid="course-lessons-count" />
                </div>
              )}
            </div>

            {!useAI && (
              <div>
                <Label>Calendrier (optionnel)</Label>
                <Input value={form.schedule} onChange={e => setForm(f => ({ ...f, schedule: e.target.value }))} placeholder="Ex: 2 leçons par semaine, 6 semaines" className="mt-1" />
              </div>
            )}

            <div>
              <Label>Sujets à couvrir {useAI && <span className="text-ink-2 text-xs">(l'IA générera le contenu autour de ces sujets)</span>}</Label>
              <div className="flex gap-2 mt-1">
                <Input
                  value={topicInput}
                  onChange={e => setTopicInput(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && (e.preventDefault(), addTopic())}
                  placeholder="Ex: Se présenter, commander au restaurant, la famille…"
                  data-testid="course-topic-input"
                />
                <Button onClick={addTopic} variant="outline" className="rounded-full border-[#E2D9D0]" data-testid="course-topic-add">
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
              {form.topics.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2" data-testid="course-topics-list">
                  {form.topics.map((t, i) => (
                    <div key={i} className="flex items-center gap-1.5 rounded-full bg-bordeaux/10 text-bordeaux px-3 py-1 text-sm">
                      {t}
                      <button onClick={() => removeTopic(i)} className="hover:opacity-70" data-testid={`topic-remove-${i}`}><X className="h-3.5 w-3.5" /></button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="pt-4 flex justify-end gap-3">
              <Button variant="ghost" onClick={() => nav('/teacher')} className="text-ink hover:bg-bone-2">Annuler</Button>
              <Button onClick={submit} disabled={loading} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-12 px-6" data-testid="create-course-submit">
                {loading ? <><Loader2 className="h-4 w-4 mr-1 animate-spin" /> {useAI ? 'Génération IA…' : 'Création…'}</> :
                  useAI ? <><Sparkles className="h-4 w-4 mr-1" /> Générer le cours</> : 'Créer le brouillon'}
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
