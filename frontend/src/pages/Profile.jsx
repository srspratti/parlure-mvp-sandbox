import React, { useState } from 'react';
import Nav from '@/components/app/Nav';
import { useAuth } from '@/lib/auth';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { toast } from 'sonner';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DIALECTS = [
  { v: 'both', label: 'Les deux · Québec & Europe' },
  { v: 'quebec', label: 'Québécois' },
  { v: 'european', label: 'Européen' },
];

export default function Profile() {
  const { user, refresh } = useAuth();
  const [form, setForm] = useState({
    name: user?.name || '',
    bio: user?.bio || '',
    dialect_preference: user?.dialect_preference || 'both',
    level: user?.level || 'A1',
    hourly_rate: user?.hourly_rate ?? '',
  });
  const [saving, setSaving] = useState(false);

  const save = async () => {
    setSaving(true);
    try {
      const body = { ...form };
      if (body.hourly_rate === '' || body.hourly_rate === null || body.hourly_rate === undefined) {
        delete body.hourly_rate;
      } else {
        body.hourly_rate = parseFloat(body.hourly_rate);
      }
      await api.patch('/auth/me', body);
      await refresh();
      toast.success('Profil mis à jour');
    } catch { toast.error('Erreur'); }
    finally { setSaving(false); }
  };

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-2xl mx-auto px-6 md:px-10 py-10">
        <div className="accent-eyebrow">Votre profil</div>
        <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight">
          <span className="italic text-bordeaux">Vous</span>, en français.
        </h1>

        <div className="mt-8 rounded-3xl border border-[#E2D9D0] bg-white p-6 md:p-8 space-y-5">
          <div className="flex items-center gap-4">
            <div className="h-16 w-16 rounded-full bg-bordeaux text-white grid place-items-center font-display text-2xl">
              {user?.name?.charAt(0)?.toUpperCase()}
            </div>
            <div className="min-w-0">
              <div className="font-display text-2xl">{user?.name}</div>
              <div className="text-sm text-ink-2">{user?.email}</div>
              <div className="text-xs uppercase tracking-widest text-ink-2/70 mt-1">{user?.role}</div>
            </div>
          </div>

          <div>
            <Label>Nom</Label>
            <Input value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} className="mt-1" data-testid="profile-name-input" />
          </div>
          <div>
            <Label>Bio</Label>
            <Textarea rows={3} value={form.bio} onChange={e => setForm(f => ({ ...f, bio: e.target.value }))} className="mt-1" data-testid="profile-bio-input" />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label>Dialecte préféré</Label>
              <Select value={form.dialect_preference} onValueChange={(v) => setForm(f => ({ ...f, dialect_preference: v }))}>
                <SelectTrigger className="mt-1" data-testid="profile-dialect-select"><SelectValue /></SelectTrigger>
                <SelectContent>{DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <Label>Niveau CEFR</Label>
              <Select value={form.level} onValueChange={(v) => setForm(f => ({ ...f, level: v }))}>
                <SelectTrigger className="mt-1" data-testid="profile-level-select"><SelectValue /></SelectTrigger>
                <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </div>
          </div>

          {user?.role === 'teacher' && (
            <div className="pt-4 border-t border-[#E2D9D0]">
              <Label>Tarif horaire (USD/heure)</Label>
              <p className="text-xs text-ink-2 mt-1 mb-2">Laissez vide pour donner des cours privés gratuitement. Sinon, les apprenants paieront ce tarif × durée avant de vous demander un cours.</p>
              <div className="relative max-w-[200px]">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-2 font-semibold">$</span>
                <Input
                  type="number" min="0" step="1"
                  className="pl-7"
                  placeholder="Ex: 45"
                  value={form.hourly_rate}
                  onChange={e => setForm(f => ({ ...f, hourly_rate: e.target.value }))}
                  data-testid="profile-hourly-rate-input"
                />
              </div>
            </div>
          )}

          <div className="pt-4 flex justify-end">
            <Button onClick={save} disabled={saving} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-11 px-6" data-testid="profile-save-btn">
              {saving ? 'Enregistrement…' : 'Enregistrer'}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
