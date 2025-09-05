import { useState } from 'react';
import { Download, Eye, Loader2 } from 'lucide-react';
import { Button } from './ui/button';
import { useFetchDocumentsMutation } from '../store/api';
import { saveAs } from 'file-saver';

interface DocumentActionsProps {
  document: any;
  source: string;
  onView: () => void;
  hasContent: boolean;
}

export default function DocumentActions({ document, source, onView, hasContent }: DocumentActionsProps) {
  const [isDownloading, setIsDownloading] = useState(false);
  const [fetchDocuments] = useFetchDocumentsMutation();

  const handleDownload = async () => {
    if (!hasContent) {
      alert('Dokument ist noch nicht verfügbar. Bitte warten Sie, bis die Verarbeitung abgeschlossen ist.');
      return;
    }

    setIsDownloading(true);
    try {
      console.log('Fetching document for download:', { source, externalId: document.external_id });
      
      // Use the fetch endpoint to get the document content
      const result = await fetchDocuments({
        source,
        externalIds: [document.external_id]
      }).unwrap();

      console.log('Fetch result:', result);

      if (result.documents && result.documents.length > 0) {
        const doc = result.documents[0];
        
        if (doc.content_available) {
          // Create a blob from the document content
          // Note: This assumes the API returns the document content in a downloadable format
          // You might need to adjust this based on your API response
          
          // For now, let's try to download using the file endpoint
          const response = await fetch(`/api/backend/documents/${source}/${document.external_id}/file`, {
            headers: {
              'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
          });

          if (response.ok) {
            const blob = await response.blob();
            const filename = document.metadata?.filename || `${document.external_id}.pdf`;
            saveAs(blob, filename);
            console.log('Download successful:', filename);
          } else {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
          }
        } else {
          throw new Error('Document content not available');
        }
      } else {
        throw new Error('No documents returned from fetch');
      }
    } catch (error: any) {
      console.error('Download failed:', error);
      
      // Show user-friendly error message
      if (error?.status === 404) {
        alert('Dokument nicht gefunden. Möglicherweise ist es noch nicht verfügbar.');
      } else if (error?.status === 403) {
        alert('Keine Berechtigung zum Herunterladen dieses Dokuments.');
      } else {
        alert(`Fehler beim Herunterladen des Dokuments: ${error?.message || 'Unbekannter Fehler'}`);
      }
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <div className="flex space-x-1">
      <Button 
        variant="ghost" 
        size="icon" 
        className="h-8 w-8"
        onClick={() => {
          console.log('=== ANZEIGEN BUTTON CLICKED (LIST VIEW) ===');
          console.log('hasContent:', hasContent);
          console.log('document.external_id:', document.external_id);
          console.log('Calling onView()...');
          onView();
          console.log('onView() called successfully');
          console.log('=== ANZEIGEN BUTTON CLICK COMPLETED ===');
        }}
        title="Dokument anzeigen"
      >
        <Eye className="w-4 h-4" />
      </Button>
      <Button 
        variant="ghost" 
        size="icon" 
        className="h-8 w-8"
        onClick={handleDownload}
        disabled={!hasContent || isDownloading}
        title={hasContent ? "Dokument herunterladen" : "Dokument noch nicht verfügbar"}
      >
        {isDownloading ? (
          <Loader2 className="w-4 h-4 animate-spin" />
        ) : (
          <Download className={`w-4 h-4 ${!hasContent ? 'text-slate-400' : ''}`} />
        )}
      </Button>
    </div>
  );
}
