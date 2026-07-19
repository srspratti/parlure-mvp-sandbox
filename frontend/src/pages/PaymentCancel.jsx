import React from 'react';
import { Link } from 'react-router-dom';
import Nav from '@/components/app/Nav';
import { Button } from '@/components/ui/button';
import { XCircle } from 'lucide-react';

export default function PaymentCancel() {
  return (
    <div className="min-h-screen bg-bone">
      <Nav />
      <div className="max-w-2xl mx-auto px-6 py-20 text-center" data-testid="payment-cancel-page">
        <XCircle className="h-14 w-14 mx-auto text-ink-2" />
        <div className="accent-eyebrow mt-6">Paiement annulé</div>
        <h1 className="font-display text-4xl mt-2 text-ink">Aucun souci.</h1>
        <p className="text-ink-2 mt-3 max-w-md mx-auto">Vous avez annulé le paiement. Rien n'a été prélevé.</p>
        <div className="mt-8 flex gap-3 justify-center">
          <Link to="/private-classes"><Button className="rounded-full bg-bordeaux hover:bg-bordeaux-dark text-white h-11 px-6" data-testid="payment-cancel-retry">Réessayer</Button></Link>
          <Link to="/dashboard"><Button variant="ghost">Tableau de bord</Button></Link>
        </div>
      </div>
    </div>
  );
}
