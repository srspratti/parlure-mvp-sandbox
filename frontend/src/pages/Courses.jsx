import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Input } from '@/components/ui/input';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Sparkles, Users, Search, GraduationCap } from 'lucide-react';

const LEVELS = ['all', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DIALECTS = [
  { v: 'both', label: 'Toutes' },
  { v: 'quebec', label: 'Québec' },
  { v: 'european', label: 'Europe' },
];

export default function Courses() {
  const [courses, setCourses] = useState([]);
  const [q, setQ] = useState('');
  const [dialect, setDialect] = useState('both');
  const [level, setLevel] = useState('all');
  const [loading, setLoading] = useState(true);

  const load = () => {
    setLoading(true);
    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (dialect) params.set('dialect', dialect);
    if (level && level !== 'all') params.set('level', level);
    api.get(`/courses?${params.toString()}`)
      .then(r => setCourses(r.data))
      .finally(() => setLoading(false));
  };

  useEffect(() => { load(); /* eslint-disable-next-line */ }, [dialect, level]);

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-[1360px] mx-auto px-6 md:px-10 py-10">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
          <div>
            <div className="accent-eyebrow">Catalogue</div>
            <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight">
              Cours de <span className="italic text-bordeaux">français</span>
            </h1>
            <p className="text-ink-2 mt-2 max-w-xl">Des cours créés par des enseignants ou générés par IA, adaptés à votre niveau et à votre dialecte.</p>
          </div>
          <div className="flex gap-2">
            <div className="relative">
              <Search className="h-4 w-4 absolute left-3 top-1/2 -translate-y-1/2 text-ink-2" />
              <Input
                value={q} onChange={(e) => setQ(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && load()}
                placeholder="Rechercher un cours…"
                className="w-64 pl-9 h-11 rounded-full border-[#E2D9D0] bg-white focus-visible:ring-bordeaux"
                data-testid="courses-search-input"
              />
            </div>
            <Select value={dialect} onValueChange={setDialect}>
              <SelectTrigger className="w-36 h-11 rounded-full border-[#E2D9D0] bg-white" data-testid="courses-dialect-filter"><SelectValue /></SelectTrigger>
              <SelectContent>{DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}</SelectContent>
            </Select>
            <Select value={level} onValueChange={setLevel}>
              <SelectTrigger className="w-28 h-11 rounded-full border-[#E2D9D0] bg-white" data-testid="courses-level-filter"><SelectValue /></SelectTrigger>
              <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l === 'all' ? 'Niveau' : l}</SelectItem>)}</SelectContent>
            </Select>
          </div>
        </div>

        {loading ? (
          <div className="mt-14 text-center text-ink-2">Chargement…</div>
        ) : courses.length === 0 ? (
          <div className="mt-14 rounded-2xl border border-dashed border-[#E2D9D0] p-12 text-center bg-white">
            <GraduationCap className="h-10 w-10 mx-auto text-bordeaux" />
            <h3 className="mt-4 font-display text-2xl">Aucun cours pour le moment</h3>
            <p className="text-ink-2 mt-2 max-w-md mx-auto">Le catalogue s'enrichit chaque semaine. Revenez bientôt !</p>
          </div>
        ) : (
          <div className="mt-10 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6" data-testid="courses-grid">
            {courses.map(c => (
              <Link key={c.id} to={`/courses/${c.id}`} className="hover-lift group rounded-[24px] border border-[#E2D9D0] bg-white overflow-hidden flex flex-col" data-testid={`course-card-${c.id}`}>
                <div className="relative h-40 overflow-hidden bg-bone-2">
                  {c.cover_url ? (
                    <img src={c.cover_url} alt={c.title} className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105" />
                  ) : (
                    <CoverPattern />
                  )}
                  <div className="absolute top-3 left-3 flex gap-2">
                    <Badge className="bg-white text-ink border border-[#E2D9D0] hover:bg-white">{c.level}</Badge>
                    {c.is_ai_generated && (
                      <Badge className="bg-bordeaux text-white border-0"><Sparkles className="h-3 w-3 mr-1" /> IA</Badge>
                    )}
                  </div>
                </div>
                <div className="p-5 flex-1 flex flex-col">
                  <div className="text-xs text-bordeaux font-semibold uppercase tracking-widest">
                    {c.dialect === 'quebec' ? 'Québécois' : c.dialect === 'european' ? 'Européen' : 'Fr. standard'}
                  </div>
                  <h3 className="font-display text-2xl text-ink mt-2 leading-tight tracking-tight">{c.title}</h3>
                  <p className="text-sm text-ink-2 mt-2 line-clamp-3 flex-1">{c.description}</p>
                  <div className="mt-4 flex items-center gap-4 text-xs text-ink-2">
                    <div className="flex items-center gap-1.5"><Users className="h-3.5 w-3.5" /> {c.enrolled_count} inscrits</div>
                    <div>{(c.lessons || []).length} leçons</div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function CoverPattern() {
  return (
    <div className="absolute inset-0 bg-gradient-to-br from-bone-2 to-bone-3 grid place-items-center">
      <div className="font-display text-6xl italic text-bordeaux/25 select-none">Français</div>
    </div>
  );
}
