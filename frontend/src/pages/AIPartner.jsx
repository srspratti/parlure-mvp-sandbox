import React, { useEffect, useRef, useState } from 'react';
import Nav from '@/components/app/Nav';
import { API_BASE } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Label } from '@/components/ui/label';
import { Send, Sparkles, Loader2 } from 'lucide-react';

const LEVELS = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2'];
const DIALECTS = [
  { v: 'both', label: 'Standard' },
  { v: 'quebec', label: 'Québec' },
  { v: 'european', label: 'Europe' },
];

export default function AIPartner() {
  const { user } = useAuth();
  const [messages, setMessages] = useState([
    { role: 'ai', text: 'Bonjour ! Je m\'appelle Amélie. Voulez-vous parler de vos projets, de la culture française, ou d\'autre chose ?\n[EN] Hello! I\'m Amélie. Would you like to talk about your projects, French culture, or something else?' },
  ]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [level, setLevel] = useState(user?.level || 'A1');
  const [dialect, setDialect] = useState(user?.dialect_preference || 'both');
  const [sessionId] = useState(() => `conv-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
  const bottomRef = useRef(null);

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }); }, [messages]);

  const send = async () => {
    if (!input.trim() || streaming) return;
    const userText = input;
    setMessages(m => [...m, { role: 'user', text: userText }, { role: 'ai', text: '' }]);
    setInput('');
    setStreaming(true);

    try {
      const token = localStorage.getItem('bonjour_token');
      const res = await fetch(`${API_BASE}/ai/conversation`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ text: userText, session_id: sessionId, level, dialect }),
      });
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let acc = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() || '';
        for (const part of parts) {
          const line = part.trim();
          if (!line.startsWith('data:')) continue;
          const payload = line.slice(5).trim();
          try {
            const data = JSON.parse(payload);
            if (data.text) {
              acc += data.text;
              setMessages(m => {
                const c = [...m];
                c[c.length - 1] = { role: 'ai', text: acc };
                return c;
              });
            }
            if (data.error) {
              setMessages(m => {
                const c = [...m];
                c[c.length - 1] = { role: 'ai', text: `Désolé, une erreur est survenue : ${data.error}` };
                return c;
              });
            }
          } catch {}
        }
      }
    } catch (e) {
      setMessages(m => {
        const c = [...m];
        c[c.length - 1] = { role: 'ai', text: `Désolé, connexion perdue.` };
        return c;
      });
    } finally {
      setStreaming(false);
    }
  };

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-4xl mx-auto px-6 md:px-10 py-10">
        <div className="flex items-end justify-between gap-6 flex-wrap">
          <div>
            <div className="accent-eyebrow">Partenaire de conversation IA</div>
            <h1 className="font-display text-4xl md:text-5xl text-ink mt-2 tracking-tight leading-tight">
              <span className="italic text-bordeaux">Amélie</span> vous écoute.
            </h1>
            <p className="text-ink-2 mt-3">Une pratique bienveillante, patiente et sans jugement — 24/7.</p>
          </div>
          <div className="flex gap-2">
            <div>
              <Label className="text-xs uppercase tracking-widest text-ink-2/70">Niveau</Label>
              <Select value={level} onValueChange={setLevel}>
                <SelectTrigger className="w-24 h-10 rounded-full border-[#E2D9D0] bg-white mt-1" data-testid="ai-level-select"><SelectValue /></SelectTrigger>
                <SelectContent>{LEVELS.map(l => <SelectItem key={l} value={l}>{l}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs uppercase tracking-widest text-ink-2/70">Dialecte</Label>
              <Select value={dialect} onValueChange={setDialect}>
                <SelectTrigger className="w-32 h-10 rounded-full border-[#E2D9D0] bg-white mt-1" data-testid="ai-dialect-select"><SelectValue /></SelectTrigger>
                <SelectContent>{DIALECTS.map(d => <SelectItem key={d.v} value={d.v}>{d.label}</SelectItem>)}</SelectContent>
              </Select>
            </div>
          </div>
        </div>

        <div className="mt-8 rounded-3xl border border-[#E2D9D0] bg-white p-6 md:p-8 min-h-[520px] flex flex-col" data-testid="ai-chat-box">
          <div className="flex-1 space-y-5 overflow-y-auto max-h-[60vh] pr-2">
            {messages.map((m, i) => (
              <Bubble key={i} role={m.role} text={m.text} name={m.role === 'ai' ? 'Amélie' : user?.name} />
            ))}
            <div ref={bottomRef} />
          </div>

          <div className="mt-6 border-t border-[#E2D9D0] pt-4 flex gap-3 items-end">
            <Textarea
              rows={1}
              value={input}
              onChange={e => setInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); } }}
              placeholder="Écrivez en français (ou en anglais, Amélie comprend)…"
              className="rounded-2xl border-[#E2D9D0] bg-white focus-visible:ring-bordeaux resize-none"
              data-testid="ai-chat-input"
            />
            <Button onClick={send} disabled={streaming || !input.trim()} className="rounded-full h-11 px-5 bg-bordeaux hover:bg-bordeaux-dark text-white" data-testid="ai-chat-send-btn">
              {streaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <><Send className="h-4 w-4 mr-1" /> Envoyer</>}
            </Button>
          </div>
        </div>

        <div className="mt-4 flex items-center gap-2 text-xs text-ink-2/70">
          <Sparkles className="h-3.5 w-3.5 text-bordeaux" /> Amélie corrige gentiment vos phrases et traduit à la demande.
        </div>
      </div>
    </div>
  );
}

function Bubble({ role, text, name }) {
  const isAI = role === 'ai';
  // Split by [EN] marker
  const parts = text.split(/\n?\[EN\]\s*/);
  const fr = parts[0];
  const en = parts.slice(1).join(' ').trim();

  return (
    <div className={`flex gap-3 ${isAI ? '' : 'flex-row-reverse'}`}>
      <div className={`h-9 w-9 rounded-full grid place-items-center font-display text-lg shrink-0 ${isAI ? 'bg-bordeaux text-white' : 'bg-slate text-bone'}`}>
        {isAI ? 'A' : name?.charAt(0)?.toUpperCase() || 'M'}
      </div>
      <div className={`max-w-[80%] rounded-2xl px-4 py-3 ${isAI ? 'bg-bone-2 text-ink' : 'bg-slate text-bone'}`}>
        <div className="text-xs uppercase tracking-widest opacity-60 mb-1">{isAI ? 'Amélie' : name}</div>
        <div className="whitespace-pre-wrap leading-relaxed">{fr}</div>
        {en && <div className="mt-2 text-xs opacity-70 italic border-t border-current/20 pt-2">{en}</div>}
      </div>
    </div>
  );
}
