import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';

const ROLES = [
  { v: 'learner', label: 'Apprenant · je veux apprendre le français' },
  { v: 'teacher', label: 'Enseignant · je veux enseigner le français' },
  { v: 'community', label: 'Communauté · je parle déjà français' },
];
const DIALECTS = [
  { v: 'both', label: 'Les deux · Québec & Europe' },
  { v: 'quebec', label: 'Français québécois' },
  { v: 'european', label: 'Français européen' },
];

export default function Signup() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'learner', dialect_preference: 'both' });
  const [loading, setLoading] = useState(false);

  const set = (k) => (v) => setForm(f => ({ ...f, [k]: typeof v === 'string' ? v : v.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user = await register(form);
      toast.success(`Bienvenue chez Bonjour, ${user.name} !`);
      nav(user.role === 'teacher' ? '/teacher' : '/dashboard');
    } catch (err) {
      toast.error(err?.response?.data?.detail || "Impossible de s'inscrire");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-bone grid md:grid-cols-2">
      <div className="flex items-center justify-center px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-md" data-testid="signup-form">
          <Link to="/" className="inline-flex items-center gap-2 mb-8">
            <div className="h-8 w-8 rounded-full bg-bordeaux grid place-items-center text-white font-display text-lg leading-none">B</div>
            <div className="font-display text-2xl">Bonjour<span className="text-bordeaux">.</span></div>
          </Link>
          <div className="accent-eyebrow">Commencer votre voyage</div>
          <h1 className="font-display text-4xl md:text-5xl mt-2 text-ink">Créer un compte</h1>
          <p className="text-ink-2 mt-3">Gratuit. Pas de carte de crédit.</p>

          <div className="mt-8 space-y-5">
            <div>
              <Label htmlFor="name" className="text-ink font-medium">Votre nom</Label>
              <Input id="name" required value={form.name} onChange={set('name')} className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white focus-visible:ring-bordeaux" data-testid="signup-name-input" />
            </div>
            <div>
              <Label htmlFor="email" className="text-ink font-medium">Adresse e-mail</Label>
              <Input id="email" type="email" required value={form.email} onChange={set('email')} className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white focus-visible:ring-bordeaux" data-testid="signup-email-input" />
            </div>
            <div>
              <Label htmlFor="password" className="text-ink font-medium">Mot de passe</Label>
              <Input id="password" type="password" required minLength={6} value={form.password} onChange={set('password')} className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white focus-visible:ring-bordeaux" data-testid="signup-password-input" />
              <div className="mt-1 text-xs text-ink-2/70">6 caractères minimum</div>
            </div>
            <div>
              <Label className="text-ink font-medium">Je suis…</Label>
              <Select value={form.role} onValueChange={set('role')}>
                <SelectTrigger className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white" data-testid="signup-role-select">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {ROLES.map(r => <SelectItem key={r.v} value={r.v}>{r.label}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-ink font-medium">Dialecte préféré</Label>
              <Select value={form.dialect_preference} onValueChange={set('dialect_preference')}>
                <SelectTrigger className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white" data-testid="signup-dialect-select">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>

            <Button type="submit" disabled={loading} className="w-full h-12 rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="signup-submit-btn">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "Créer mon compte"}
            </Button>
          </div>

          <div className="mt-8 text-sm text-ink-2">
            Déjà inscrit ?{' '}
            <Link to="/login" className="text-bordeaux font-semibold hover:underline" data-testid="signup-login-link">Se connecter</Link>
          </div>
        </form>
      </div>

      <div className="relative hidden md:block bg-slate overflow-hidden">
        <img src="https://images.pexels.com/photos/7316153/pexels-photo-7316153.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940" alt="Quebec" className="absolute inset-0 w-full h-full object-cover opacity-70" />
        <div className="absolute inset-0 grain opacity-15" />
        <div className="relative z-10 h-full flex flex-col justify-end p-12 text-bone">
          <div className="font-display text-4xl italic leading-tight max-w-lg">« La langue française est comme la lumière : plus on la partage, plus elle éclaire. »</div>
        </div>
      </div>
    </div>
  );
}
