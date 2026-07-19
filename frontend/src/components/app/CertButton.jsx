import React from 'react';
import { Award } from 'lucide-react';
import { API_BASE } from '@/lib/api';
import { toast } from 'sonner';

/**
 * Reusable "Download certificate" button.
 * Fetches PDF with the auth header, then triggers a file download.
 */
export default function CertButton({ courseId, className = '' }) {
  const handle = async (e) => {
    e.preventDefault();
    try {
      const resp = await fetch(`${API_BASE}/certificate/${courseId}`, {
        headers: { Authorization: `Bearer ${localStorage.getItem('bonjour_token')}` },
      });
      if (!resp.ok) { toast.error('Certificat indisponible'); return; }
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'certificat-bonjour.pdf';
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch { toast.error('Téléchargement échoué'); }
  };

  return (
    <a
      href={`${API_BASE}/certificate/${courseId}`}
      onClick={handle}
      className={`inline-flex items-center justify-center gap-1.5 w-full rounded-full h-11 border border-bordeaux/30 text-bordeaux hover:bg-bordeaux/5 text-sm font-semibold ${className}`}
      data-testid="download-certificate-btn"
    >
      <Award className="h-4 w-4" /> Télécharger le certificat
    </a>
  );
}
