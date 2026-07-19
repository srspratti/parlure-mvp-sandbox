import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter, DialogTrigger,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import { Zap, Check, X, Clock, User } from 'lucide-react';

const DURATIONS = [30, 45, 60, 90];

export default function PrivateClasses() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [teachers, setTeachers] = useState([]);
  const [my, setMy] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ teacher_id: '', topic: '', requested_date: '', duration_min: 60, notes: '' });

  const load = () => {
    api.get('/teachers').then(r => setTeachers(r.data));
    api.get('/private-classes/my').then(r => setMy(r.data));
  };
  useEffect(() => { load(); }, []);

  const submit = async () => {
    if (!form.teacher_id || !form.topic || !form.requested_date) {
      toast.error('Champs manquants');
      return;
    }
    const teacher = teachers.find(t => t.id === form.teacher_id);
    const hourlyRate = teacher?.hourly_rate || 0;
    try {
      if (hourlyRate > 0) {
        // Stripe checkout flow
        const r = await api.post('/payments/private-class/checkout', {
          ...form,
          origin_url: window.location.origin,
        });
        window.location.href = r.data.checkout_url;
      } else {
        // Free class flow (original behaviour)
        await api.post('/private-classes', form);
        toast.success('Demande envoyée !');
        setOpen(false);
        setForm({ teacher_id: '', topic: '', requested_date: '', duration_min: 60, notes: '' });
        load();
      }
    } catch (e) { toast.error(e?.response?.data?.detail || 'Erreur'); }
  };

  const accept = async (id) => {
    await api.post(`/private-classes/${id}/accept`);
    toast.success('Cours accepté — salle créée');
    load();
  };
  const decline = async (id) => {
    await api.post(`/private-classes/${id}/decline`);
    toast('Cours refusé');
    load();
  };

  const isTeacher = user?.role === 'teacher';

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-10">
        <div className="flex items-end justify-between flex-wrap gap-6">
          <div>
            <div className="accent-eyebrow">Cours particuliers</div>
            <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight leading-tight">
              Un enseignant.<br /><span className="italic text-bordeaux">Rien que pour vous.</span>
            </h1>
            <p className="text-ink-2 mt-3 max-w-xl">Demandez un cours à la carte auprès d'un enseignant. Il choisit d'accepter — vous obtenez une salle privée en vidéo.</p>
          </div>
          {!isTeacher && (
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-12 px-6" data-testid="request-class-btn">
                  <Zap className="h-4 w-4 mr-1" /> Demander un cours
                </Button>
              </DialogTrigger>
              <DialogContent className="max-w-lg">
                <DialogHeader>
                  <DialogTitle className="font-display text-2xl">Demander un cours privé</DialogTitle>
                  <DialogDescription>L'enseignant recevra votre demande et pourra l'accepter.</DialogDescription>
                </DialogHeader>
                <div className="space-y-3">
                  <div>
                    <Label>Enseignant</Label>
                    <Select value={form.teacher_id} onValueChange={(v) => setForm(f => ({ ...f, teacher_id: v }))}>
                      <SelectTrigger data-testid="pc-teacher-select"><SelectValue placeholder="Choisir un enseignant…" /></SelectTrigger>
                      <SelectContent>
                        {teachers.length === 0 && <div className="px-3 py-2 text-sm text-ink-2">Aucun enseignant inscrit encore</div>}
                        {teachers.map(t => (
                          <SelectItem key={t.id} value={t.id}>
                            {t.name} · {t.level}{t.hourly_rate ? ` · $${t.hourly_rate}/h` : ' · Gratuit'}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                    {(() => {
                      const t = teachers.find(x => x.id === form.teacher_id);
                      const rate = t?.hourly_rate || 0;
                      if (!t) return null;
                      const total = (rate * form.duration_min / 60).toFixed(2);
                      return (
                        <div className="mt-2 text-xs text-ink-2" data-testid="pc-price-preview">
                          {rate > 0
                            ? <>Total : <span className="font-semibold text-bordeaux">${total}</span> · paiement via Stripe avant l'envoi de la demande.</>
                            : <>Cours gratuit — envoi direct de la demande.</>}
                        </div>
                      );
                    })()}
                  </div>
                  <div>
                    <Label>Sujet</Label>
                    <Input placeholder="Ex: préparation entretien d'embauche" value={form.topic} onChange={e => setForm(f => ({ ...f, topic: e.target.value }))} data-testid="pc-topic-input" />
                  </div>
                  <div>
                    <Label>Date & heure souhaitée</Label>
                    <Input type="datetime-local" value={form.requested_date} onChange={e => setForm(f => ({ ...f, requested_date: e.target.value }))} data-testid="pc-date-input" />
                  </div>
                  <div>
                    <Label>Durée</Label>
                    <Select value={String(form.duration_min)} onValueChange={(v) => setForm(f => ({ ...f, duration_min: parseInt(v, 10) }))}>
                      <SelectTrigger data-testid="pc-duration-select"><SelectValue /></SelectTrigger>
                      <SelectContent>{DURATIONS.map(d => <SelectItem key={d} value={String(d)}>{d} min</SelectItem>)}</SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label>Notes (optionnel)</Label>
                    <Textarea rows={3} value={form.notes} onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} data-testid="pc-notes-input" />
                  </div>
                </div>
                <DialogFooter>
                  <Button onClick={submit} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="pc-submit-btn">Envoyer la demande</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          )}
        </div>

        <section className="mt-12">
          <h2 className="font-display text-2xl tracking-tight">{isTeacher ? 'Demandes reçues' : 'Mes demandes'}</h2>
          {my.length === 0 ? (
            <div className="mt-6 rounded-2xl border border-dashed border-[#E2D9D0] p-10 text-center bg-white">
              <p className="text-ink-2">Aucune demande pour le moment.</p>
            </div>
          ) : (
            <div className="mt-6 space-y-3" data-testid="private-classes-list">
              {my.map(pc => (
                <div key={pc.id} className="rounded-2xl border border-[#E2D9D0] bg-white p-5" data-testid={`pc-item-${pc.id}`}>
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <StatusBadge status={pc.status} />
                        <div className="text-xs text-ink-2 flex items-center gap-1"><Clock className="h-3 w-3" /> {formatDate(pc.requested_date)}</div>
                        <div className="text-xs text-ink-2">{pc.duration_min} min</div>
                      </div>
                      <h3 className="font-display text-xl text-ink mt-2 leading-snug">{pc.topic}</h3>
                      <div className="text-sm text-ink-2 mt-1 flex items-center gap-2">
                        <User className="h-3.5 w-3.5" />
                        {isTeacher ? `Apprenant : ${pc.learner_name}` : `Enseignant : ${pc.teacher_name}`}
                      </div>
                      {pc.notes && <div className="text-sm text-ink-2 mt-2 italic">« {pc.notes} »</div>}
                    </div>
                    <div className="shrink-0 flex gap-2">
                      {isTeacher && pc.status === 'requested' && (
                        <>
                          <Button onClick={() => accept(pc.id)} className="rounded-full bg-emerald-600 hover:bg-emerald-700 text-white" data-testid={`pc-accept-${pc.id}`}>
                            <Check className="h-4 w-4 mr-1" /> Accepter
                          </Button>
                          <Button onClick={() => decline(pc.id)} variant="outline" className="rounded-full border-[#E2D9D0]" data-testid={`pc-decline-${pc.id}`}>
                            <X className="h-4 w-4 mr-1" /> Refuser
                          </Button>
                        </>
                      )}
                      {pc.status === 'accepted' && pc.meeting_room_id && (
                        <Button onClick={() => nav(`/practice/${pc.meeting_room_id}`)} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid={`pc-join-${pc.id}`}>
                          Rejoindre la salle
                        </Button>
                      )}
                    </div>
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

function StatusBadge({ status }) {
  const map = {
    requested: { label: 'En attente', cls: 'bg-amber-100 text-amber-800 border-amber-200' },
    accepted: { label: 'Accepté', cls: 'bg-emerald-100 text-emerald-800 border-emerald-200' },
    declined: { label: 'Refusé', cls: 'bg-rose-100 text-rose-800 border-rose-200' },
    completed: { label: 'Terminé', cls: 'bg-slate-200 text-slate-800 border-slate-300' },
    cancelled: { label: 'Annulé', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  };
  const c = map[status] || map.requested;
  return <Badge className={`${c.cls} border font-semibold`}>{c.label}</Badge>;
}

function formatDate(iso) {
  try {
    const d = new Date(iso);
    return d.toLocaleString('fr-FR', { dateStyle: 'medium', timeStyle: 'short' });
  } catch { return iso; }
}
