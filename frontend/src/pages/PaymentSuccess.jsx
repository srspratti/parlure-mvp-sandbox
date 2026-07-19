import React, { useEffect, useState } from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { api } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { CheckCircle2, Loader2, XCircle } from 'lucide-react';

const MAX_ATTEMPTS = 10;
const POLL_INTERVAL_MS = 2000;

export default function PaymentSuccess() {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const sessionId = sp.get('session_id');
  const [status, setStatus] = useState('polling');
  const [attempts, setAttempts] = useState(0);

  useEffect(() => {
    if (!sessionId) { setStatus('missing'); return; }
    let cancelled = false;

    const poll = async () => {
      for (let i = 0; i < MAX_ATTEMPTS; i++) {
        if (cancelled) return;
        try {
          const r = await api.get(`/payments/status/${sessionId}`);
          setAttempts(i + 1);
          if (r.data.payment_status === 'paid') { setStatus('paid'); return; }
          if (r.data.payment_status === 'failed' || r.data.status === 'expired') { setStatus('failed'); return; }
        } catch {
          setStatus('failed'); return;
        }
        await new Promise(res => setTimeout(res, POLL_INTERVAL_MS));
      }
      setStatus('timeout');
    };
    poll();
    return () => { cancelled = true; };
  }, [sessionId]);

  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-2xl mx-auto px-6 py-20 text-center" data-testid="payment-success-page">
        {status === 'polling' && (
          <>
            <Loader2 className="h-12 w-12 mx-auto animate-spin text-bordeaux" />
            <h1 className="font-display text-3xl mt-6 text-ink">Confirmation du paiement…</h1>
            <p className="text-ink-2 mt-2">Tentative {attempts}/{MAX_ATTEMPTS}. Ne fermez pas cette page.</p>
          </>
        )}
        {status === 'paid' && (
          <>
            <CheckCircle2 className="h-14 w-14 mx-auto text-emerald-600" />
            <div className="accent-eyebrow mt-6">Paiement reçu</div>
            <h1 className="font-display text-4xl mt-2 text-ink">Merci beaucoup !</h1>
            <p className="text-ink-2 mt-3 max-w-md mx-auto">Votre demande de cours privé a été envoyée à l'enseignant. Vous serez notifié dès qu'il l'accepte.</p>
            <div className="mt-8 flex gap-3 justify-center">
              <Button onClick={() => nav('/private-classes')} className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-11 px-6" data-testid="payment-success-view-classes">
                Voir mes cours privés
              </Button>
              <Link to="/dashboard"><Button variant="ghost">Tableau de bord</Button></Link>
            </div>
          </>
        )}
        {status === 'failed' && (
          <>
            <XCircle className="h-14 w-14 mx-auto text-rose-600" />
            <h1 className="font-display text-3xl mt-6 text-ink">Paiement échoué</h1>
            <p className="text-ink-2 mt-2">Le paiement n'a pas pu être finalisé. Aucun montant n'a été prélevé.</p>
            <Link to="/private-classes"><Button className="mt-6 rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-11 px-6">Réessayer</Button></Link>
          </>
        )}
        {status === 'timeout' && (
          <>
            <Loader2 className="h-14 w-14 mx-auto text-amber-600" />
            <h1 className="font-display text-3xl mt-6 text-ink">Confirmation en cours…</h1>
            <p className="text-ink-2 mt-2">Le paiement met plus de temps que prévu à se confirmer. Vérifiez à nouveau depuis votre tableau de bord.</p>
            <Link to="/private-classes"><Button className="mt-6 rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-11 px-6">Aller aux cours privés</Button></Link>
          </>
        )}
        {status === 'missing' && (
          <>
            <h1 className="font-display text-3xl mt-6 text-ink">Session introuvable</h1>
            <Link to="/dashboard"><Button className="mt-6 rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-11 px-6">Retour au tableau de bord</Button></Link>
          </>
        )}
      </div>
    </div>
  );
}
