import React, { useEffect, useState } from 'react';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter, DialogTrigger,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import { Brain, Sparkles, Plus, Volume2, RotateCcw } from 'lucide-react';

const QUALITY = [
  { v: 0, label: 'À revoir', hint: 'Je ne me souviens pas', color: 'bg-rose-100 hover:bg-rose-200 text-rose-800 border-rose-200' },
  { v: 3, label: 'Difficile', hint: 'Avec effort', color: 'bg-amber-100 hover:bg-amber-200 text-amber-800 border-amber-200' },
  { v: 4, label: 'Bien', hint: 'Un peu d\'hésitation', color: 'bg-emerald-100 hover:bg-emerald-200 text-emerald-800 border-emerald-200' },
  { v: 5, label: 'Facile', hint: 'Instantané', color: 'bg-teal-100 hover:bg-teal-200 text-teal-800 border-teal-200' },
];

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];

export default function Flashcards() {
  const [due, setDue] = useState([]);
  const [all, setAll] = useState([]);
  const [idx, setIdx] = useState(0);
  const [showBack, setShowBack] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiTopic, setAiTopic] = useState('');
  const [aiLevel, setAiLevel] = useState('A1');
  const [aiLoading, setAiLoading] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [addForm, setAddForm] = useState({ front: '', back: '', example: '' });

  const load = async () => {
    const [d, a] = await Promise.all([api.get('/flashcards/due'), api.get('/flashcards/all')]);
    setDue(d.data); setAll(a.data);
    setIdx(0); setShowBack(false);
  };
  useEffect(() => { load(); }, []);

  const current = due[idx];

  const speak = (text) => {
    try {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = 'fr-FR';
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    } catch {}
  };

  const review = async (q) => {
    if (!current) return;
    try {
      await api.post(`/flashcards/${current.id}/review`, { quality: q });
      const next = idx + 1;
      if (next >= due.length) {
        toast.success('Session terminée ! Revenez demain.');
        await load();
      } else {
        setIdx(next); setShowBack(false);
      }
    } catch (e) {
      toast.error('Erreur');
    }
  };

  const aiGenerate = async () => {
    if (!aiTopic.trim()) return;
    setAiLoading(true);
    try {
      const r = await api.post('/flashcards/ai-generate', { topic: aiTopic, level: aiLevel, count: 10 });
      toast.success(`${r.data.length} cartes créées !`);
      setAiOpen(false); setAiTopic('');
      await load();
    } catch (e) {
      toast.error('Impossible de générer les cartes');
    } finally {
      setAiLoading(false);
    }
  };

  const addOne = async () => {
    if (!addForm.front || !addForm.back) return;
    try {
      await api.post('/flashcards', addForm);
      toast.success('Carte ajoutée');
      setAddForm({ front: '', back: '', example: '' });
      setAddOpen(false);
      await load();
    } catch { toast.error('Erreur'); }
  };

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-4xl mx-auto px-6 md:px-10 py-10">
        <div className="flex items-end justify-between gap-6 flex-wrap">
          <div>
            <div className="accent-eyebrow">Répétition espacée · SM-2</div>
            <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight">Cartes de révision</h1>
            <p className="text-ink-2 mt-2">Chaque carte revient juste avant que vous ne l'oubliiez.</p>
          </div>
          <div className="flex gap-2">
            <Dialog open={addOpen} onOpenChange={setAddOpen}>
              <DialogTrigger asChild>
                <Button variant="outline" className="rounded-full border-[#E2D9D0]" data-testid="add-card-btn">
                  <Plus className="h-4 w-4 mr-1" /> Nouvelle carte
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle className="font-display text-2xl">Nouvelle carte</DialogTitle>
                  <DialogDescription>Ajoutez un mot ou une expression à mémoriser.</DialogDescription>
                </DialogHeader>
                <div className="space-y-3">
                  <div><Label>Français (recto)</Label><Input value={addForm.front} onChange={e => setAddForm(f => ({ ...f, front: e.target.value }))} data-testid="add-front-input" /></div>
                  <div><Label>Anglais (verso)</Label><Input value={addForm.back} onChange={e => setAddForm(f => ({ ...f, back: e.target.value }))} data-testid="add-back-input" /></div>
                  <div><Label>Exemple (optionnel)</Label><Input value={addForm.example} onChange={e => setAddForm(f => ({ ...f, example: e.target.value }))} data-testid="add-example-input" /></div>
                </div>
                <DialogFooter>
                  <Button onClick={addOne} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="add-card-submit">Ajouter</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>

            <Dialog open={aiOpen} onOpenChange={setAiOpen}>
              <DialogTrigger asChild>
                <Button className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="ai-generate-cards-btn">
                  <Sparkles className="h-4 w-4 mr-1" /> IA · Générer
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle className="font-display text-2xl">Générer avec l'IA</DialogTitle>
                  <DialogDescription>Donnez-nous un sujet, on crée 10 cartes de vocabulaire.</DialogDescription>
                </DialogHeader>
                <div className="space-y-3">
                  <div><Label>Sujet</Label><Input placeholder="Ex: la nourriture, le voyage, le travail…" value={aiTopic} onChange={e => setAiTopic(e.target.value)} data-testid="ai-topic-input" /></div>
                  <div>
                    <Label>Niveau CEFR</Label>
                    <Select value={aiLevel} onValueChange={setAiLevel}>
                      <SelectTrigger data-testid="ai-level-select"><SelectValue /></SelectTrigger>
                      <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l}</SelectItem>)}</SelectContent>
                    </Select>
                  </div>
                </div>
                <DialogFooter>
                  <Button onClick={aiGenerate} disabled={aiLoading} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="ai-generate-submit">
                    {aiLoading ? 'Génération…' : 'Générer 10 cartes'}
                  </Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          </div>
        </div>

        {/* Session card */}
        <div className="mt-10">
          {due.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-[#E2D9D0] p-14 text-center bg-white">
              <Brain className="h-10 w-10 mx-auto text-bordeaux" />
              <h3 className="font-display text-2xl mt-4">Rien à réviser aujourd'hui</h3>
              <p className="text-ink-2 mt-2 max-w-md mx-auto">
                {all.length === 0
                  ? 'Créez vos premières cartes ou générez-en avec l\'IA.'
                  : 'Vos cartes reviendront à leur date prévue.'}
              </p>
            </div>
          ) : current ? (
            <div className="rounded-3xl border border-[#E2D9D0] bg-white p-10 min-h-[360px] flex flex-col justify-center items-center text-center relative" data-testid="flashcard">
              <div className="absolute top-4 right-6 text-xs uppercase tracking-widest text-ink-2/70">{idx + 1} / {due.length}</div>
              <div className="text-xs text-bordeaux uppercase tracking-widest font-semibold">{showBack ? 'Anglais' : 'Français'}</div>
              <div className="font-display text-5xl md:text-6xl text-ink mt-4 leading-tight">
                {showBack ? current.back : current.front}
              </div>
              {showBack && current.example && (
                <div className="text-ink-2 italic mt-3 max-w-md">« {current.example} »</div>
              )}
              <div className="mt-6 flex items-center gap-3">
                <Button variant="ghost" onClick={() => speak(current.front)} className="rounded-full text-ink-2 hover:text-bordeaux" data-testid="tts-btn">
                  <Volume2 className="h-4 w-4 mr-1" /> Écouter
                </Button>
                {!showBack ? (
                  <Button onClick={() => setShowBack(true)} className="rounded-full bg-slate hover:bg-ink text-white px-6 h-11" data-testid="flip-card-btn">
                    Voir la réponse
                  </Button>
                ) : (
                  <Button variant="ghost" onClick={() => setShowBack(false)} className="rounded-full text-ink-2" data-testid="flip-back-btn">
                    <RotateCcw className="h-4 w-4 mr-1" /> Retourner
                  </Button>
                )}
              </div>
              {showBack && (
                <div className="mt-8 grid grid-cols-2 md:grid-cols-4 gap-3 w-full max-w-2xl">
                  {QUALITY.map(q => (
                    <button
                      key={q.v}
                      onClick={() => review(q.v)}
                      className={`rounded-xl border p-3 text-left transition-transform hover:-translate-y-0.5 ${q.color}`}
                      data-testid={`review-quality-${q.v}`}
                    >
                      <div className="font-display text-lg leading-tight">{q.label}</div>
                      <div className="text-xs opacity-80">{q.hint}</div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : null}
        </div>

        <div className="mt-8 text-sm text-ink-2">
          Total : <span className="font-semibold text-ink">{all.length}</span> cartes ·
          À réviser aujourd'hui : <span className="font-semibold text-bordeaux">{due.length}</span>
        </div>
      </div>
    </div>
  );
}
