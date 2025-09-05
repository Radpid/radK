"use client";
import { useState, useEffect } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import { X, Download, ZoomIn, ZoomOut, RotateCw } from "lucide-react";

// Configure PDF.js worker only on client side
if (typeof window !== 'undefined') {
  pdfjs.GlobalWorkerOptions.workerSrc = `//unpkg.com/pdfjs-dist@${pdfjs.version}/build/pdf.worker.min.js`;
}

interface DocumentPreviewModalProps {
  isOpen: boolean;
  onClose: () => void;
  source: string;
  externalId: string;
  filename?: string;
}

export default function DocumentPreviewModal({
  isOpen,
  onClose,
  source,
  externalId,
  filename,
}: DocumentPreviewModalProps) {
  const [numPages, setNumPages] = useState<number>(0);
  const [pageNumber, setPageNumber] = useState<number>(1);
  const [scale, setScale] = useState<number>(1.0);
  const [rotation, setRotation] = useState<number>(0);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Reset state when modal opens/closes
  useEffect(() => {
    if (isOpen) {
      setPageNumber(1);
      setScale(1.0);
      setRotation(0);
      setLoading(true);
      setError(null);
    }
  }, [isOpen]);

  const onDocumentLoadSuccess = ({ numPages }: { numPages: number }) => {
    setNumPages(numPages);
    setLoading(false);
    setError(null);
  };

  const onDocumentLoadError = (error: Error) => {
    console.error("PDF load error:", error);
    setError("Fehler beim Laden des PDF-Dokuments");
    setLoading(false);
  };

  const goToPrevPage = () => {
    setPageNumber((prev) => Math.max(prev - 1, 1));
  };

  const goToNextPage = () => {
    setPageNumber((prev) => Math.min(prev + 1, numPages));
  };

  const zoomIn = () => {
    setScale((prev) => Math.min(prev + 0.25, 3.0));
  };

  const zoomOut = () => {
    setScale((prev) => Math.max(prev - 0.25, 0.5));
  };

  const rotate = () => {
    setRotation((prev) => (prev + 90) % 360);
  };

  const downloadFile = () => {
    const url = `/api/backend/documents/${source}/${externalId}/file`;
    const link = document.createElement("a");
    link.href = url;
    link.download = filename || `${externalId}.pdf`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-base-100 rounded-lg max-w-6xl max-h-[90vh] w-full flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b">
          <div className="flex-1 min-w-0">
            <h3 className="text-lg font-semibold truncate">
              {filename || `Dokument ${externalId}`}
            </h3>
            <p className="text-sm text-base-content opacity-70">
              Seite {pageNumber} von {numPages}
            </p>
          </div>
          
          <div className="flex items-center gap-2 ml-4">
            {/* Zoom Controls */}
            <div className="flex items-center gap-1">
              <button
                className="btn btn-sm btn-outline btn-circle"
                onClick={zoomOut}
                disabled={scale <= 0.5}
                title="Verkleinern"
              >
                <ZoomOut className="w-4 h-4" />
              </button>
              <span className="text-sm px-2">{Math.round(scale * 100)}%</span>
              <button
                className="btn btn-sm btn-outline btn-circle"
                onClick={zoomIn}
                disabled={scale >= 3.0}
                title="Vergrößern"
              >
                <ZoomIn className="w-4 h-4" />
              </button>
            </div>

            {/* Rotate */}
            <button
              className="btn btn-sm btn-outline btn-circle"
              onClick={rotate}
              title="Drehen"
            >
              <RotateCw className="w-4 h-4" />
            </button>

            {/* Download */}
            <button
              className="btn btn-sm btn-outline"
              onClick={downloadFile}
              title="Herunterladen"
            >
              <Download className="w-4 h-4" />
            </button>

            {/* Close */}
            <button
              className="btn btn-sm btn-circle btn-outline"
              onClick={onClose}
              title="Schließen"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Navigation */}
        {numPages > 1 && (
          <div className="flex items-center justify-center gap-4 p-2 border-b bg-base-200">
            <button
              className="btn btn-sm"
              onClick={goToPrevPage}
              disabled={pageNumber <= 1}
            >
              ← Vorherige
            </button>
            
            <div className="flex items-center gap-2">
              <input
                type="number"
                className="input input-sm w-16 text-center"
                value={pageNumber}
                onChange={(e) => {
                  const page = parseInt(e.target.value);
                  if (page >= 1 && page <= numPages) {
                    setPageNumber(page);
                  }
                }}
                min={1}
                max={numPages}
              />
              <span className="text-sm">/ {numPages}</span>
            </div>
            
            <button
              className="btn btn-sm"
              onClick={goToNextPage}
              disabled={pageNumber >= numPages}
            >
              Nächste →
            </button>
          </div>
        )}

        {/* PDF Content */}
        <div className="flex-1 overflow-auto p-4 flex justify-center">
          {loading && (
            <div className="flex items-center justify-center h-64">
              <div className="loading loading-spinner loading-lg"></div>
              <span className="ml-2">PDF wird geladen...</span>
            </div>
          )}

          {error && (
            <div className="flex items-center justify-center h-64">
              <div className="alert alert-error">
                <span>{error}</span>
              </div>
            </div>
          )}

          {!loading && !error && (
            <div className="shadow-lg">
              <Document
                file={`/api/backend/documents/${source}/${externalId}/file`}
                onLoadSuccess={onDocumentLoadSuccess}
                onLoadError={onDocumentLoadError}
                loading={
                  <div className="flex items-center justify-center h-64">
                    <div className="loading loading-spinner loading-lg"></div>
                  </div>
                }
              >
                <Page
                  pageNumber={pageNumber}
                  scale={scale}
                  rotate={rotation}
                  renderTextLayer={false}
                  renderAnnotationLayer={false}
                />
              </Document>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
