import React, { useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { toast } from 'sonner';
import { Loader2 } from 'lucide-react';

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const redirect = sp.get('redirect') || '/dashboard';
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user = await login(email, password);
      toast.success(`Bienvenue, ${user.name} !`);
      nav(user.role === 'teacher' ? '/teacher' : redirect);
    } catch (err) {
      toast.error(err?.response?.data?.detail || 'Connexion échouée');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-bone grid md:grid-cols-2">
      <div className="relative hidden md:block bg-slate overflow-hidden">
        <img src="https://images.pexels.com/photos/17560312/pexels-photo-17560312.jpeg?auto=compress&cs=tinysrgb&dpr=2&h=650&w=940" alt="Paris" className="absolute inset-0 w-full h-full object-cover opacity-60" />
        <div className="absolute inset-0 grain opacity-15" />
        <div className="relative z-10 h-full flex flex-col justify-between p-12 text-bone">
          <Link to="/" className="flex items-center gap-2" data-testid="login-logo-link">
            <div className="h-8 w-8 rounded-full bg-bordeaux grid place-items-center text-white font-display text-lg leading-none">B</div>
            <div className="font-display text-2xl">Bonjour<span className="text-warm">.</span></div>
          </Link>
          <div>
            <div className="font-display text-4xl italic leading-tight">« Bien parler, c’est vivre deux fois. »</div>
            <div className="mt-3 text-bone/70 text-sm">— Proverbe adapté</div>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-center px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-md" data-testid="login-form">
          <Link to="/" className="md:hidden inline-flex items-center gap-2 mb-8">
            <div className="h-8 w-8 rounded-full bg-bordeaux grid place-items-center text-white font-display text-lg leading-none">B</div>
            <div className="font-display text-2xl">Bonjour<span className="text-bordeaux">.</span></div>
          </Link>
          <div className="accent-eyebrow">Content de vous revoir</div>
          <h1 className="font-display text-4xl md:text-5xl mt-2 text-ink">Se connecter</h1>
          <p className="text-ink-2 mt-3">Reprenez là où vous vous êtes arrêté.</p>

          <div className="mt-8 space-y-5">
            <div>
              <Label htmlFor="email" className="text-ink font-medium">Adresse e-mail</Label>
              <Input
                id="email" type="email" required value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white focus-visible:ring-bordeaux"
                data-testid="login-email-input"
              />
            </div>
            <div>
              <Label htmlFor="password" className="text-ink font-medium">Mot de passe</Label>
              <Input
                id="password" type="password" required value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-2 h-12 rounded-lg border-[#E2D9D0] bg-white focus-visible:ring-bordeaux"
                data-testid="login-password-input"
              />
            </div>
            <Button type="submit" disabled={loading} className="w-full h-12 rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="login-submit-btn">
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Se connecter'}
            </Button>
          </div>

          <div className="mt-8 text-sm text-ink-2">
            Pas encore de compte ?{' '}
            <Link to="/signup" className="text-bordeaux font-semibold hover:underline" data-testid="login-signup-link">Créez-en un</Link>
          </div>
        </form>
      </div>
    </div>
  );
}
