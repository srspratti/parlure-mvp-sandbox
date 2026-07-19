import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import {
  Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogFooter, DialogTrigger,
} from '@/components/ui/dialog';
import { toast } from 'sonner';
import { Video, Sparkles, Users, Clock } from 'lucide-react';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DIALECTS = [
  { v: 'both', label: 'Indifférent' },
  { v: 'quebec', label: 'Québécois' },
  { v: 'european', label: 'Européen' },
];
const DURATIONS = [5, 10, 15, 20, 30];

export default function Practice() {
  const [rooms, setRooms] = useState([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ duration_min: 10, level: 'A1', dialect: 'both', topic: '' });
  const nav = useNavigate();

  const load = () => api.get('/practice/rooms').then(r => setRooms(r.data));
  useEffect(() => { load(); const t = setInterval(load, 8000); return () => clearInterval(t); }, []);

  const create = async () => {
    try {
      const r = await api.post('/practice/rooms', form);
      toast.success('Salle créée !');
      nav(`/practice/${r.data.id}`);
    } catch { toast.error('Impossible de créer la salle'); }
  };

  const join = async (roomId) => {
    try {
      await api.post(`/practice/rooms/${roomId}/join`);
      nav(`/practice/${roomId}`);
    } catch { toast.error('Impossible de rejoindre'); }
  };

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-10">
        <div className="grid grid-cols-1 md:grid-cols-12 gap-8 items-end">
          <div className="md:col-span-8">
            <div className="accent-eyebrow">Conversation en direct</div>
            <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight leading-tight">
              Cinq minutes.<br /><span className="italic text-bordeaux">Un progrès.</span>
            </h1>
            <p className="text-ink-2 mt-3 max-w-xl">Ouvrez une salle ou rejoignez-en une. Vidéo peer-to-peer, aucun compte externe requis.</p>
          </div>
          <div className="md:col-span-4 flex md:justify-end">
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-12 px-6" data-testid="create-room-btn">
                  <Sparkles className="h-4 w-4 mr-1" /> Ouvrir une salle
                </Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle className="font-display text-2xl">Ouvrir une salle</DialogTitle>
                  <DialogDescription>Un autre apprenant pourra vous rejoindre.</DialogDescription>
                </DialogHeader>
                <div className="space-y-3">
                  <div>
                    <Label>Durée</Label>
                    <Select value={String(form.duration_min)} onValueChange={(v) => setForm(f => ({ ...f, duration_min: parseInt(v, 10) }))}>
                      <SelectTrigger data-testid="room-duration-select"><SelectValue /></SelectTrigger>
                      <SelectContent>{DURATIONS.map(d => <SelectItem key={d} value={String(d)}>{d} min</SelectItem>)}</SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label>Niveau</Label>
                    <Select value={form.level} onValueChange={(v) => setForm(f => ({ ...f, level: v }))}>
                      <SelectTrigger data-testid="room-level-select"><SelectValue /></SelectTrigger>
                      <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l}</SelectItem>)}</SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label>Dialecte</Label>
                    <Select value={form.dialect} onValueChange={(v) => setForm(f => ({ ...f, dialect: v }))}>
                      <SelectTrigger data-testid="room-dialect-select"><SelectValue /></SelectTrigger>
                      <SelectContent>{DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}</SelectContent>
                    </Select>
                  </div>
                  <div>
                    <Label>Sujet (optionnel)</Label>
                    <Input placeholder="Ex: la nourriture, les vacances…" value={form.topic} onChange={e => setForm(f => ({ ...f, topic: e.target.value }))} data-testid="room-topic-input" />
                  </div>
                </div>
                <DialogFooter>
                  <Button onClick={create} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="create-room-submit">Créer & entrer</Button>
                </DialogFooter>
              </DialogContent>
            </Dialog>
          </div>
        </div>

        <section className="mt-12">
          <h2 className="font-display text-2xl tracking-tight">Salles ouvertes</h2>
          {rooms.length === 0 ? (
            <div className="mt-6 rounded-3xl border border-dashed border-[#E2D9D0] p-14 text-center bg-white">
              <Users className="h-10 w-10 mx-auto text-bordeaux" />
              <h3 className="font-display text-2xl mt-4">Aucune salle pour le moment</h3>
              <p className="text-ink-2 mt-2 max-w-md mx-auto">Soyez le premier à ouvrir une salle — un partenaire vous rejoindra rapidement.</p>
              <div className="mt-5">
                <Link to="/ai-partner">
                  <Button variant="outline" className="rounded-full border-[#E2D9D0]" data-testid="fallback-ai-partner-btn">
                    Parler avec Amélie IA en attendant
                  </Button>
                </Link>
              </div>
            </div>
          ) : (
            <div className="mt-6 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5" data-testid="rooms-grid">
              {rooms.map(r => (
                <div key={r.id} className="hover-lift rounded-2xl border border-[#E2D9D0] bg-white p-5" data-testid={`room-card-${r.id}`}>
                  <div className="flex items-center gap-3">
                    <div className="h-10 w-10 rounded-full bg-bordeaux/10 text-bordeaux grid place-items-center font-display text-lg">
                      {r.host_name?.charAt(0)?.toUpperCase() || 'B'}
                    </div>
                    <div>
                      <div className="font-semibold text-ink">{r.host_name}</div>
                      <div className="text-xs text-ink-2">{r.level} · {r.dialect === 'quebec' ? 'Québec' : r.dialect === 'european' ? 'Europe' : 'Standard'}</div>
                    </div>
                    <div className="ml-auto flex items-center gap-1 text-xs text-bordeaux font-semibold">
                      <Clock className="h-3 w-3" /> {r.duration_min}m
                    </div>
                  </div>
                  {r.topic && (
                    <div className="mt-3 text-sm text-ink-2 italic">« {r.topic} »</div>
                  )}
                  <Button onClick={() => join(r.id)} className="mt-4 w-full rounded-full bg-slate hover:bg-ink text-white" data-testid={`join-room-${r.id}`}>
                    <Video className="h-4 w-4 mr-1" /> Rejoindre
                  </Button>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
