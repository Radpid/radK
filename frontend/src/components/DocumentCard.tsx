import { useState } from "react";
import { motion } from "framer-motion";
import { FileText, MoreVertical } from "lucide-react";
import { Button } from "./ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./ui/card";
import { Badge } from "./ui/badge";
import DocumentProgress from "./DocumentProgress";
import PortalPDFViewer from "./PortalPDFViewer";
import DocumentActions from "./DocumentActions";
import DocumentActionsGrid from "./DocumentActionsGrid";

interface DocumentCardProps {
  document: any;
  source: string;
  viewMode: 'grid' | 'list';
  progress?: {
    status: 'pending' | 'processing' | 'completed' | 'failed';
    progress?: number;
    taskName?: string;
  };
}

export default function DocumentCard({ document, source, viewMode, progress }: DocumentCardProps) {
  const filename = document.metadata?.filename || document.external_id;
  const hasContent = document.has_content || document.content_available;
  const [isViewerOpen, setIsViewerOpen] = useState(false);

  console.log('DocumentCard - hasContent:', hasContent, 'document:', document);
  console.log('DocumentCard - isViewerOpen state:', isViewerOpen);

  const handleView = () => {
    console.log('=== handleView CALLED ===');
    console.log('Document ID:', document.external_id);
    console.log('Current isViewerOpen:', isViewerOpen);
    console.log('Setting isViewerOpen to TRUE');
    setIsViewerOpen(true);
    console.log('=== handleView COMPLETED ===');
    
    // Force a re-render to see the state change
    setTimeout(() => {
      console.log('=== AFTER TIMEOUT ===');
      console.log('isViewerOpen should be true now');
    }, 100);
  };

  const handleCloseViewer = () => {
    console.log('=== handleCloseViewer CALLED ===');
    console.log('Setting isViewerOpen to FALSE');
    setIsViewerOpen(false);
    console.log('=== handleCloseViewer COMPLETED ===');
  };

  const handleDownload = async () => {
    // This will be handled by the DocumentActions components
    console.log('Download requested for:', document.external_id);
  };


  return (
    <>
      {viewMode === 'list' ? (
        <Card className="hover:shadow-lg transition-all duration-200 border-slate-200 dark:border-slate-700">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-4">
                <div className="p-2 rounded-lg bg-blue-100 dark:bg-blue-900">
                  <FileText className="w-5 h-5 text-blue-600 dark:text-blue-400" />
                </div>
                <div>
                  <h3 className="font-medium text-slate-900 dark:text-white truncate max-w-xs">
                    {filename}
            </h3>
                  <p className="text-sm text-slate-500 dark:text-slate-400">
                    ID: {document.external_id}
            </p>
          </div>
        </div>

              <div className="flex items-center space-x-2">
                {progress && (
                  <DocumentProgress 
                    status={progress.status}
                    progress={progress.progress}
                    taskName={progress.taskName}
                  />
                )}
                
                <div className="flex space-x-1">
                  <DocumentActions
                    document={document}
                    source={source}
                    onView={handleView}
                    hasContent={hasContent}
                  />
                  <Button variant="ghost" size="icon" className="h-8 w-8">
                    <MoreVertical className="w-4 h-4" />
                  </Button>
          </div>
          </div>
        </div>
          </CardContent>
        </Card>
      ) : (
        <Card className="hover:shadow-lg transition-all duration-200 border-slate-200 dark:border-slate-700 group">
          <CardHeader className="pb-3">
            <div className="flex items-start justify-between">
              <div className="p-2 rounded-lg bg-blue-100 dark:bg-blue-900 group-hover:bg-blue-200 dark:group-hover:bg-blue-800 transition-colors">
                <FileText className="w-6 h-6 text-blue-600 dark:text-blue-400" />
              </div>
              <Button variant="ghost" size="icon" className="h-8 w-8 opacity-0 group-hover:opacity-100 transition-opacity">
                <MoreVertical className="w-4 h-4" />
              </Button>
          </div>
            <CardTitle className="text-sm font-medium text-slate-900 dark:text-white line-clamp-2">
              {filename}
            </CardTitle>
            <CardDescription className="text-xs text-slate-500 dark:text-slate-400">
              ID: {document.external_id}
            </CardDescription>
          </CardHeader>
          
          <CardContent className="pt-0">
            <div className="space-y-3">
              {progress && (
                <DocumentProgress 
                  status={progress.status}
                  progress={progress.progress}
                  taskName={progress.taskName}
                />
              )}

              <DocumentActionsGrid
                document={document}
                source={source}
                onView={handleView}
                hasContent={hasContent}
              />
            </div>
          </CardContent>
        </Card>
      )}
      
      <PortalPDFViewer
        isOpen={isViewerOpen}
        onClose={handleCloseViewer}
        source={source}
        externalId={document.external_id}
        filename={filename}
        onDownload={handleDownload}
      />
    </>
  );
}