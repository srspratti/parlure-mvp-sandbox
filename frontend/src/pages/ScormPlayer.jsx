import React, { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import { api, API_BASE } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';
import { ArrowLeft, Maximize2, Loader2, CheckCircle2 } from 'lucide-react';

/**
 * Full-screen SCORM 1.2 + 2004 player.
 * Exposes `window.API` (1.2) AND `window.API_1484_11` (2004) to the same-origin iframe.
 */
export default function ScormPlayer() {
  const { id: courseId } = useParams();
  const nav = useNavigate();
  const iframeRef = useRef(null);
  const [course, setCourse] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [status, setStatus] = useState('not attempted');
  const cmiRef = useRef({});
  const startedRef = useRef(false);

  // Install SCORM 1.2 + 2004 APIs on window
  useEffect(() => {
    const cmi = cmiRef.current;

    const commit = async () => {
      try {
        await api.post(`/courses/${courseId}/scorm/track`, {
          // SCORM 1.2 keys
          lesson_status: cmi['cmi.core.lesson_status'],
          score_raw: numOrNull(cmi['cmi.core.score.raw'] ?? cmi['cmi.score.raw']),
          score_max: numOrNull(cmi['cmi.core.score.max'] ?? cmi['cmi.score.max']),
          score_min: numOrNull(cmi['cmi.core.score.min'] ?? cmi['cmi.score.min']),
          session_time: cmi['cmi.core.session_time'] ?? cmi['cmi.session_time'],
          total_time: cmi['cmi.core.total_time'] ?? cmi['cmi.total_time'],
          location: cmi['cmi.core.lesson_location'] ?? cmi['cmi.location'],
          suspend_data: cmi['cmi.suspend_data'],
          // SCORM 2004 keys
          completion_status: cmi['cmi.completion_status'],
          success_status: cmi['cmi.success_status'],
          score_scaled: numOrNull(cmi['cmi.score.scaled']),
        });
        const ls = (
          cmi['cmi.core.lesson_status'] ||
          cmi['cmi.completion_status'] ||
          cmi['cmi.success_status'] ||
          ''
        ).toLowerCase();
        if (ls) setStatus(ls);
      } catch (e) {
        // swallow — SCORM content must not fail because of tracking errors
      }
    };

    // ---- SCORM 1.2 API ----
    const API12 = {
      LMSInitialize: (_p) => { startedRef.current = true; return 'true'; },
      LMSFinish: (_p) => { commit(); return 'true'; },
      LMSGetValue: (el) => cmi[el] ?? '',
      LMSSetValue: (el, val) => { cmi[el] = String(val); return 'true'; },
      LMSCommit: (_p) => { commit(); return 'true'; },
      LMSGetLastError: () => '0',
      LMSGetErrorString: (_c) => '',
      LMSGetDiagnostic: (_c) => '',
    };
    // ---- SCORM 2004 API ----
    const API2004 = {
      Initialize: (_p) => { startedRef.current = true; return 'true'; },
      Terminate: (_p) => { commit(); return 'true'; },
      GetValue: (el) => cmi[el] ?? '',
      SetValue: (el, val) => { cmi[el] = String(val); return 'true'; },
      Commit: (_p) => { commit(); return 'true'; },
      GetLastError: () => '0',
      GetErrorString: (_c) => '',
      GetDiagnostic: (_c) => '',
    };
    window.API = API12;
    window.API_1484_11 = API2004;

    return () => {
      try { delete window.API; delete window.API_1484_11; }
      catch { window.API = undefined; window.API_1484_11 = undefined; }
    };
  }, [courseId]);

  // Load course & existing tracking
  useEffect(() => {
    api.get(`/courses/${courseId}`).then(r => {
      setCourse(r.data);
      if (!r.data.is_scorm || !r.data.scorm_url) {
        setError('Ce cours n\'est pas un package SCORM.');
      }
    }).catch(() => setError('Cours introuvable.'))
      .finally(() => setLoading(false));

    api.get(`/courses/${courseId}/scorm/tracking`).then(r => {
      const t = r.data || {};
      if (t.lesson_status) setStatus(t.lesson_status);
      // Pre-populate CMI so learner can resume
      const cmi = cmiRef.current;
      if (t.lesson_status) cmi['cmi.core.lesson_status'] = t.lesson_status;
      if (t.location) cmi['cmi.core.lesson_location'] = t.location;
      if (t.suspend_data) cmi['cmi.suspend_data'] = t.suspend_data;
      if (t.total_time) cmi['cmi.core.total_time'] = t.total_time;
    }).catch(() => {});
  }, [courseId]);

  const goFullscreen = () => {
    const el = iframeRef.current;
    if (el?.requestFullscreen) el.requestFullscreen();
  };

  if (loading) return <FullScreenNote>Chargement du package SCORM…</FullScreenNote>;
  if (error) return <FullScreenNote error>{error} <Link to={`/courses/${courseId}`} className="underline">Retour</Link></FullScreenNote>;
  if (!course?.scorm_url) return <FullScreenNote error>Aucune ressource SCORM disponible.</FullScreenNote>;

  const src = `${process.env.REACT_APP_BACKEND_URL}${course.scorm_url}`;

  return (
    <div className="min-h-screen bg-slate flex flex-col text-bone">
      <div className="glass-nav sticky top-0 z-40 border-b border-white/10 bg-slate/80">
        <div className="max-w-[1360px] mx-auto px-6 md:px-10 h-14 flex items-center justify-between text-bone">
          <button onClick={() => nav(`/courses/${courseId}`)} className="inline-flex items-center gap-2 text-sm hover:text-warm" data-testid="scorm-back-btn">
            <ArrowLeft className="h-4 w-4" /> Retour au cours
          </button>
          <div className="flex items-center gap-3">
            <div className="text-xs uppercase tracking-widest text-bone/60">SCORM {course.scorm_version || '1.2'}</div>
            <StatusPill status={status} />
            <button onClick={goFullscreen} className="text-bone/70 hover:text-bone" title="Plein écran" data-testid="scorm-fullscreen-btn">
              <Maximize2 className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
      <div className="flex-1 flex">
        <iframe
          ref={iframeRef}
          src={src}
          title={course.title}
          className="w-full h-[calc(100vh-3.5rem)] bg-white"
          allow="autoplay; fullscreen; microphone; camera"
          data-testid="scorm-iframe"
        />
      </div>
    </div>
  );
}

function StatusPill({ status }) {
  const ok = ['passed', 'completed'].includes((status || '').toLowerCase());
  return (
    <div className={`text-xs px-2.5 py-1 rounded-full font-semibold border ${ok ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' : 'bg-white/10 text-bone/80 border-white/10'}`} data-testid="scorm-status-pill">
      {ok && <CheckCircle2 className="h-3 w-3 inline mr-1" />}
      {status || 'not attempted'}
    </div>
  );
}

function FullScreenNote({ children, error }) {
  return (
    <div className="min-h-screen bg-bone grid place-items-center p-10 text-center">
      <div className={`font-display text-2xl ${error ? 'text-rose-700' : 'text-ink-2 flex items-center gap-2'}`}>
        {!error && <Loader2 className="h-5 w-5 animate-spin" />}
        {children}
      </div>
    </div>
  );
}

function numOrNull(v) {
  if (v === undefined || v === null || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}
