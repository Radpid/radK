import { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { X, Download, FileText, AlertCircle, Loader2, ExternalLink } from 'lucide-react';
import { Button } from './ui/button';

interface PortalPDFViewerProps {
  isOpen: boolean;
  onClose: () => void;
  source: string;
  externalId: string;
  filename?: string;
  onDownload?: () => void;
}

export default function PortalPDFViewer({ 
  isOpen, 
  onClose, 
  source, 
  externalId, 
  filename,
  onDownload 
}: PortalPDFViewerProps) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  const [mounted, setMounted] = useState(false);

  console.log('PortalPDFViewer - isOpen:', isOpen, 'externalId:', externalId);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (isOpen) {
      setLoading(true);
      setError(null);
      setPdfUrl(null);
      
      console.log('PortalPDFViewer - Récupération du PDF...');
      
      const token = localStorage.getItem('access_token');
      const documentUrl = `/api/backend/documents/${source}/${externalId}/file`;
      
      fetch(documentUrl, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Accept': 'application/pdf, application/octet-stream, */*',
        },
      })
      .then(response => {
        console.log('PortalPDFViewer - Response status:', response.status);
        console.log('PortalPDFViewer - Response headers:', {
          'content-type': response.headers.get('content-type'),
          'content-disposition': response.headers.get('content-disposition'),
          'content-length': response.headers.get('content-length')
        });
        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }
        return response.blob();
      })
      .then(blob => {
        console.log('PortalPDFViewer - PDF blob received:', {
          type: blob.type,
          size: blob.size
        });
        
        // Créer un nouveau blob avec le bon type MIME
        const pdfBlob = new Blob([blob], { type: 'application/pdf' });
        console.log('PortalPDFViewer - PDF blob créé avec type:', pdfBlob.type);
        
        const url = URL.createObjectURL(pdfBlob);
        setPdfUrl(url);
        setLoading(false);
      })
      .catch(err => {
        console.error('PortalPDFViewer - Error loading PDF:', err);
        setError('Fehler beim Laden des PDF-Dokuments.');
        setLoading(false);
      });
    }

    return () => {
      if (pdfUrl) {
        URL.revokeObjectURL(pdfUrl);
      }
    };
  }, [isOpen, source, externalId]);

  const handleClose = () => {
    if (pdfUrl) {
      URL.revokeObjectURL(pdfUrl);
    }
    onClose();
  };

  const handleOpenInNewTab = () => {
    console.log('PortalPDFViewer - Ouverture dans un nouvel onglet');
    const token = localStorage.getItem('access_token');
    const documentUrl = `/api/backend/documents/${source}/${externalId}/file`;
    window.open(documentUrl, '_blank');
  };

  if (!isOpen || !mounted) {
    console.log('PortalPDFViewer - Modal fermé ou pas monté, ne pas rendre');
    return null;
  }

  console.log('PortalPDFViewer - Rendu du modal avec portal...');

  const modalContent = (
    <div 
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        width: '100vw',
        height: '100vh',
        zIndex: 999999,
        backgroundColor: 'rgba(0, 0, 0, 0.8)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '1rem'
      }}
      onClick={handleClose}
    >
      <div
        style={{
          backgroundColor: 'white',
          borderRadius: '0.5rem',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
          maxWidth: '90vw',
          width: '100%',
          maxHeight: '90vh',
          display: 'flex',
          flexDirection: 'column',
          zIndex: 1000000,
          position: 'relative'
        }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div style={{
          padding: '1rem',
          borderBottom: '1px solid #e5e7eb',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          backgroundColor: '#f8fafc'
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
            <div style={{
              padding: '0.5rem',
              borderRadius: '0.5rem',
              backgroundColor: '#dbeafe'
            }}>
              <FileText style={{ width: '1.25rem', height: '1.25rem', color: '#2563eb' }} />
            </div>
            <div>
              <h2 style={{ fontSize: '1.125rem', fontWeight: '600', margin: 0, color: '#111827' }}>
                {filename || `Dokument ${externalId}`}
              </h2>
              <p style={{ fontSize: '0.875rem', color: '#6b7280', margin: 0 }}>
                Quelle: {source} • ID: {externalId}
              </p>
            </div>
          </div>
          
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            {onDownload && (
              <Button
                variant="outline"
                size="sm"
                onClick={onDownload}
                style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}
              >
                <Download style={{ width: '1rem', height: '1rem' }} />
                <span>Herunterladen</span>
              </Button>
            )}
            <Button
              variant="outline"
              size="sm"
              onClick={handleOpenInNewTab}
              style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}
            >
              <ExternalLink style={{ width: '1rem', height: '1rem' }} />
              <span>In neuem Tab</span>
            </Button>
            <Button
              variant="ghost"
              size="icon"
              onClick={handleClose}
              style={{ 
                width: '2rem', 
                height: '2rem',
                backgroundColor: 'transparent',
                border: 'none',
                cursor: 'pointer',
                borderRadius: '0.25rem',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}
            >
              <X style={{ width: '1rem', height: '1rem' }} />
            </Button>
          </div>
        </div>

        {/* Content */}
        <div style={{ flex: 1, overflow: 'hidden', backgroundColor: '#f1f5f9' }}>
          {loading && (
            <div style={{ 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center', 
              height: '100%',
              flexDirection: 'column',
              gap: '1rem'
            }}>
              <Loader2 style={{ width: '2rem', height: '2rem', color: '#2563eb', animation: 'spin 1s linear infinite' }} />
              <p style={{ color: '#6b7280', margin: 0 }}>
                PDF wird geladen...
              </p>
            </div>
          )}

          {error && (
            <div style={{ 
              display: 'flex', 
              alignItems: 'center', 
              justifyContent: 'center', 
              height: '100%',
              flexDirection: 'column',
              gap: '1rem'
            }}>
              <AlertCircle style={{ width: '3rem', height: '3rem', color: '#ef4444' }} />
              <div style={{ textAlign: 'center' }}>
                <h3 style={{ fontSize: '1.125rem', fontWeight: '600', color: '#111827', marginBottom: '0.5rem' }}>
                  Fehler beim Laden
                </h3>
                <p style={{ color: '#6b7280', marginBottom: '1rem' }}>
                  {error}
                </p>
                <Button
                  variant="outline"
                  onClick={() => {
                    setError(null);
                    setLoading(true);
                  }}
                >
                  Erneut versuchen
                </Button>
              </div>
            </div>
          )}

          {!loading && !error && pdfUrl && (
            <div style={{ height: '100%', padding: '1rem' }}>
              <div style={{ 
                height: '100%', 
                backgroundColor: 'white', 
                borderRadius: '0.5rem', 
                boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1)',
                overflow: 'hidden'
              }}>
                <iframe
                  src={`${pdfUrl}#toolbar=1&navpanes=1&scrollbar=1&view=FitH`}
                  style={{ 
                    width: '100%', 
                    height: '100%', 
                    border: 'none',
                    minHeight: '600px'
                  }}
                  title={filename || `Dokument ${externalId}`}
                />
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );

  return createPortal(modalContent, document.body);
}
