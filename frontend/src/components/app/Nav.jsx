import React from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { LogOut, User, Sparkles } from 'lucide-react';
import {
  DropdownMenu, DropdownMenuTrigger, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator,
} from '@/components/ui/dropdown-menu';

const LINKS_LEARNER = [
  { to: '/dashboard', label: 'Tableau de bord' },
  { to: '/courses', label: 'Cours' },
  { to: '/flashcards', label: 'Cartes' },
  { to: '/practice', label: 'Conversation' },
  { to: '/private-classes', label: 'Cours privés' },
  { to: '/ai-partner', label: 'Amélie IA' },
];

const LINKS_TEACHER = [
  { to: '/teacher', label: 'Tableau enseignant' },
  { to: '/teacher/course-builder', label: 'Créer un cours' },
  { to: '/courses', label: 'Catalogue' },
  { to: '/private-classes', label: 'Demandes' },
];

export default function Nav() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const links = user?.role === 'teacher' ? LINKS_TEACHER : LINKS_LEARNER;

  return (
    <header className="glass-nav sticky top-0 z-40 border-b border-[#E2D9D0]" data-testid="app-nav">
      <div className="max-w-[1360px] mx-auto px-6 md:px-10 h-16 flex items-center justify-between">
        <Link to={user ? (user.role === 'teacher' ? '/teacher' : '/dashboard') : '/'} className="flex items-center gap-2" data-testid="nav-logo">
          <div className="h-8 w-8 rounded-full bg-bordeaux grid place-items-center text-white font-display text-lg leading-none">B</div>
          <div className="font-display text-xl tracking-tight text-ink">Bonjour<span className="text-bordeaux">.</span></div>
        </Link>

        {user && (
          <nav className="hidden md:flex items-center gap-6">
            {links.map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                data-testid={`nav-link-${l.to.replace(/\//g, '-')}`}
                className={({ isActive }) =>
                  `text-sm transition-colors ${isActive ? 'text-bordeaux font-semibold' : 'text-ink-2 hover:text-ink'}`
                }
              >
                {l.label}
              </NavLink>
            ))}
          </nav>
        )}

        <div className="flex items-center gap-3">
          {!user && (
            <>
              <Link to="/login">
                <Button variant="ghost" className="text-ink hover:bg-bone-2" data-testid="nav-login-btn">Se connecter</Button>
              </Link>
              <Link to="/signup">
                <Button className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white px-5" data-testid="nav-signup-btn">
                  <Sparkles className="h-4 w-4 mr-1.5" /> Essayer gratuitement
                </Button>
              </Link>
            </>
          )}
          {user && (
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <button className="flex items-center gap-2 pl-2 pr-3 py-1.5 rounded-full hover:bg-bone-2 transition-colors" data-testid="nav-user-menu">
                  <div className="h-8 w-8 rounded-full bg-bordeaux/10 text-bordeaux grid place-items-center font-semibold text-sm">
                    {user.name?.charAt(0)?.toUpperCase() || 'U'}
                  </div>
                  <div className="hidden sm:block text-left">
                    <div className="text-sm font-semibold leading-tight">{user.name}</div>
                    <div className="text-[10px] uppercase tracking-widest text-mute-foreground">{user.role}</div>
                  </div>
                </button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuItem onClick={() => navigate('/profile')} data-testid="menu-profile">
                  <User className="h-4 w-4 mr-2" /> Profil
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={() => { logout(); navigate('/'); }} data-testid="menu-logout">
                  <LogOut className="h-4 w-4 mr-2" /> Déconnexion
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          )}
        </div>
      </div>
    </header>
  );
}
