import { useParams } from "react-router-dom";
import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useSelector } from "react-redux";
import { 
  FileText, 
  Download, 
  Eye, 
  MoreVertical, 
  Search, 
  Filter, 
  Grid, 
  List,
  Sparkles,
  Clock,
  CheckCircle,
  AlertCircle,
  Loader2
} from "lucide-react";
import { useListDocumentsQuery, useFetchDocumentsMutation, useSummarizeDocumentsMutation, useExtractDocumentsMutation, useGetTaskStatusQuery } from "../store/api";
import { useInView } from "react-intersection-observer";
import DocumentCard from "../components/DocumentCard";
import ChatPanel from "../components/ChatPanel";
import UnifiedHeader from "../components/UnifiedHeader";
import DocumentProgress from "../components/DocumentProgress";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/card";
import { Badge } from "../components/ui/badge";

export default function WorkspacePage() {
  const params = useParams<{ source: string; patientId: string }>();
  const { source, patientId } = params;
  
  // Check authentication state
  const isAuthenticated = useSelector((state: any) => state.auth.isAuthenticated);
  
  const [offset, setOffset] = useState(0);
  const [allDocuments, setAllDocuments] = useState<any[]>([]);
  const [hasTriggeredFetch, setHasTriggeredFetch] = useState(false);
  const [activeTasks, setActiveTasks] = useState<string[]>([]);
  const [completedTasks, setCompletedTasks] = useState<string[]>([]);
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [searchQuery, setSearchQuery] = useState('');
  
  const { ref: loadMoreRef, inView } = useInView({
    threshold: 0.1,
  });

  // List documents with pagination - only if authenticated
  const { 
    data: listData, 
    isLoading: isLoadingList, 
    error: listError,
    refetch: refetchList 
  } = useListDocumentsQuery({ 
    source: source || '', 
    patientId: patientId || '', 
    limit: 20, 
    offset 
  }, {
    skip: !isAuthenticated || !source || !patientId
  });

  // Mutations for fetch, summarize, extract
  const [fetchDocuments] = useFetchDocumentsMutation();
  const [summarizeDocuments] = useSummarizeDocumentsMutation();
  const [extractDocuments] = useExtractDocumentsMutation();

  // Track task status for individual tasks (max 2 tasks)
  const task1Status = useGetTaskStatusQuery(
    activeTasks[0] || '', 
    { 
      skip: !activeTasks[0] || completedTasks.includes(activeTasks[0]),
      pollingInterval: 2000
    }
  );
  
  const task2Status = useGetTaskStatusQuery(
    activeTasks[1] || '', 
    { 
      skip: !activeTasks[1] || completedTasks.includes(activeTasks[1]),
      pollingInterval: 2000
    }
  );

  // Auto-fetch documents when list is loaded
  useEffect(() => {
    if (listData?.documents && listData.documents.length > 0 && !hasTriggeredFetch) {
      setHasTriggeredFetch(true);
      
      // Fetch all documents
      const externalIds = listData.documents.map(doc => doc.external_id);
      fetchDocuments({ source: source || '', externalIds }).then((fetchResult) => {
        console.log('Fetch result:', fetchResult);
        // Update allDocuments with fetch results
        if (fetchResult.data?.documents) {
          setAllDocuments(prev => 
            prev.map(doc => {
              const fetchedDoc = fetchResult.data.documents.find(fd => fd.external_id === doc.external_id);
              if (fetchedDoc) {
                console.log(`Updated document ${doc.external_id}: content_available = ${fetchedDoc.content_available}`);
                return { ...doc, has_content: fetchedDoc.content_available, content_available: fetchedDoc.content_available };
              }
              return doc;
            })
          );
        }
        
        // Trigger summarize and extract tasks and track the task IDs
        summarizeDocuments({ source: source || '', externalIds }).then((summarizeResult) => {
          if (summarizeResult.data?.task_id) {
            console.log(`Summarize task started: ${summarizeResult.data.task_id}`);
            setActiveTasks(prev => [...prev, summarizeResult.data.task_id]);
          }
        });
        
        extractDocuments({ source: source || '', externalIds }).then((extractResult) => {
          if (extractResult.data?.task_id) {
            console.log(`Extract task started: ${extractResult.data.task_id}`);
            setActiveTasks(prev => [...prev, extractResult.data.task_id]);
          }
        });
      });
    }
  }, [listData, hasTriggeredFetch, source, fetchDocuments, summarizeDocuments, extractDocuments]);

  // Check if all tasks are completed
  const allTasksCompleted = activeTasks.length > 0 && completedTasks.length === activeTasks.length;

  // Get document progress status
  const getDocumentProgress = (document: any) => {
    if (!hasTriggeredFetch) {
      return { status: 'pending' as const, progress: 0, taskName: 'Wartend auf Verarbeitung' };
    }
    
    if (activeTasks.length > 0 && !allTasksCompleted) {
      const progress = (completedTasks.length / activeTasks.length) * 100;
      return { 
        status: 'processing' as const, 
        progress: Math.round(progress), 
        taskName: `${completedTasks.length}/${activeTasks.length} Aufgaben abgeschlossen` 
      };
    }
    
    if (allTasksCompleted && document.has_content) {
      return { status: 'completed' as const, progress: 100, taskName: 'Verarbeitung abgeschlossen' };
    }
    
    if (allTasksCompleted && !document.has_content) {
      return { status: 'failed' as const, progress: 0, taskName: 'Verarbeitung fehlgeschlagen' };
    }
    
    return { status: 'pending' as const, progress: 0, taskName: 'Wartend' };
  };

  // Track when tasks are completed
  useEffect(() => {
    if (task1Status.data?.status === 'completed' && activeTasks[0] && !completedTasks.includes(activeTasks[0])) {
      console.log(`Task 1 completed: ${activeTasks[0]}`);
      setCompletedTasks(prev => [...prev, activeTasks[0]]);
      
      // Refresh the document list to get updated content status
      setTimeout(() => {
        refetchList();
      }, 1000);
    }
  }, [task1Status.data, activeTasks, completedTasks, refetchList]);

  useEffect(() => {
    if (task2Status.data?.status === 'completed' && activeTasks[1] && !completedTasks.includes(activeTasks[1])) {
      console.log(`Task 2 completed: ${activeTasks[1]}`);
      setCompletedTasks(prev => [...prev, activeTasks[1]]);
      
      // Refresh the document list to get updated content status
      setTimeout(() => {
        refetchList();
      }, 1000);
    }
  }, [task2Status.data, activeTasks, completedTasks, refetchList]);

  // Debug active tasks
  useEffect(() => {
    console.log('Active tasks:', activeTasks);
    console.log('Completed tasks:', completedTasks);
    console.log('All tasks completed:', allTasksCompleted);
  }, [activeTasks, completedTasks, allTasksCompleted]);

  // Accumulate documents for infinite scroll
  useEffect(() => {
    if (listData?.documents) {
      if (offset === 0) {
        setAllDocuments(listData.documents);
      } else {
        setAllDocuments(prev => [...prev, ...listData.documents]);
      }
    }
  }, [listData, offset]);

  // Load more when in view
  useEffect(() => {
    if (inView && listData?.documents && listData.documents.length === 20) {
      setOffset(prev => prev + 20);
    }
  }, [inView, listData]);

  const isLoading = isLoadingList && offset === 0;

  // Filter documents based on search query
  const filteredDocuments = allDocuments.filter(doc => 
    doc.metadata?.filename?.toLowerCase().includes(searchQuery.toLowerCase()) ||
    doc.external_id.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const getTaskStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'processing':
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />;
      case 'failed':
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      default:
        return <Clock className="w-4 h-4 text-yellow-500" />;
    }
  };

  return (
    <div className="h-screen flex flex-col bg-gradient-to-br from-slate-50 to-slate-100 dark:from-slate-900 dark:to-slate-800 overflow-hidden">
      {/* Unified Header */}
      <UnifiedHeader 
        title="Arbeitsbereich" 
        showBackButton={true}
        onBackClick={() => window.history.back()}
      />
      
      {/* Main Content */}
      <div className="flex flex-1 overflow-hidden">
        {/* Chat Panel */}
        <motion.aside 
          initial={{ x: -400, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          transition={{ duration: 0.5, type: "spring", stiffness: 100 }}
          className="w-1/2 max-w-full border-r border-slate-200/50 dark:border-slate-700/50"
        >
          <ChatPanel 
            source={source || ''} 
            patientId={patientId || ''} 
            isActive={allTasksCompleted} 
          />
        </motion.aside>

        {/* Main Content */}
        <main className="flex-1 flex flex-col overflow-hidden">
          {/* Header */}
          <motion.div
            initial={{ opacity: 0, y: -20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.2 }}
            className="p-6 border-b border-slate-200/50 dark:border-slate-700/50 bg-white/80 dark:bg-slate-900/80 backdrop-blur-xl flex-shrink-0"
          >
          <div className="flex items-center justify-between mb-4">
            <div>
              <h1 className="text-3xl font-bold bg-gradient-to-r from-blue-600 to-blue-800 bg-clip-text text-transparent">
                Arbeitsbereich
              </h1>
              <div className="flex items-center space-x-2 mt-2">
                <Badge variant="outline" className="bg-blue-50 text-blue-700 dark:bg-blue-900 dark:text-blue-300">
                  Quelle: {source}
                </Badge>
                <Badge variant="outline" className="bg-blue-50 text-blue-700 dark:bg-blue-900 dark:text-blue-300">
                  Patient: {patientId}
                </Badge>
              </div>
            </div>
            
            {hasTriggeredFetch && (
              <motion.div
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                className="flex items-center gap-3"
              >
                {allTasksCompleted ? (
                  <Badge className="bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300">
                    <CheckCircle className="w-3 h-3 mr-1" />
                    Verarbeitung abgeschlossen
                  </Badge>
                ) : (
                  <>
                    <Badge className="bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300">
                      <Loader2 className="w-3 h-3 mr-1 animate-spin" />
                      In Bearbeitung...
                    </Badge>
                    {activeTasks.length > 0 && (
                      <Badge variant="outline" className="bg-slate-50 text-slate-700 dark:bg-slate-900 dark:text-slate-300">
                        {completedTasks.length}/{activeTasks.length} abgeschlossen
                      </Badge>
                    )}
                  </>
                )}
              </motion.div>
            )}
          </div>

          {/* Search and Controls */}
          <div className="flex items-center space-x-4">
            <div className="flex-1 relative">
              <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <Input
                placeholder="In Dokumenten suchen..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="pl-10"
              />
            </div>
            
            <div className="flex items-center space-x-2">
              <Button
                variant={viewMode === 'grid' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setViewMode('grid')}
                className={viewMode === 'grid' ? 'gradient-medical' : ''}
              >
                <Grid className="w-4 h-4" />
              </Button>
              <Button
                variant={viewMode === 'list' ? 'default' : 'outline'}
                size="sm"
                onClick={() => setViewMode('list')}
                className={viewMode === 'list' ? 'gradient-medical' : ''}
              >
                <List className="w-4 h-4" />
              </Button>
            </div>
          </div>
        </motion.div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto p-6">
          {isLoading && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6"
            >
              {[...Array(6)].map((_, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.1 }}
                  className="h-48 bg-slate-200 dark:bg-slate-700 rounded-lg animate-pulse"
                />
              ))}
            </motion.div>
          )}

          {listError && (
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              className="text-center py-12"
            >
              <Card className="max-w-md mx-auto border-red-200 dark:border-red-800">
                <CardContent className="pt-6">
                  <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />
                  <h3 className="text-lg font-semibold text-red-700 dark:text-red-400 mb-2">
                    Erreur de chargement
                  </h3>
                  <p className="text-red-600 dark:text-red-500">
                    {String(listError)}
                  </p>
                </CardContent>
              </Card>
            </motion.div>
          )}

          {!isLoading && filteredDocuments.length > 0 && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ duration: 0.5, delay: 0.3 }}
              className={`${
                viewMode === 'grid' 
                  ? 'grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6' 
                  : 'space-y-4'
              }`}
            >
              <AnimatePresence>
                {filteredDocuments.map((doc, index) => (
                  <motion.div
                    key={doc.external_id}
                    initial={{ opacity: 0, y: 20, scale: 0.95 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: -20, scale: 0.95 }}
                    transition={{ 
                      duration: 0.4, 
                      delay: index * 0.05,
                      type: "spring",
                      stiffness: 100
                    }}
                    whileHover={{ 
                      y: -5, 
                      scale: 1.02,
                      transition: { duration: 0.2 }
                    }}
                    layout
                  >
                    <DocumentCard 
                      key={doc.external_id}
                      document={doc} 
                      source={source || ''}
                      viewMode={viewMode}
                      progress={getDocumentProgress(doc)}
                    />
                  </motion.div>
                ))}
              </AnimatePresence>
              
              {/* Load more trigger */}
              <div ref={loadMoreRef} className="col-span-full flex justify-center py-8">
                {isLoadingList && offset > 0 && (
                  <div className="flex items-center space-x-2 text-slate-600 dark:text-slate-400">
                    <Loader2 className="w-5 h-5 animate-spin" />
                    <span>Chargement...</span>
                  </div>
                )}
              </div>
            </motion.div>
          )}

          {!isLoading && filteredDocuments.length === 0 && !listError && (
            <motion.div
              initial={{ opacity: 0, scale: 0.95 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.5 }}
              className="text-center py-16"
            >
              <div className="p-6 rounded-full bg-slate-100 dark:bg-slate-800 w-24 h-24 mx-auto mb-6 flex items-center justify-center">
                <FileText className="w-12 h-12 text-slate-400" />
              </div>
              <h3 className="text-2xl font-semibold text-slate-900 dark:text-white mb-2">
                Aucun document trouvé
              </h3>
              <p className="text-slate-600 dark:text-slate-400 max-w-md mx-auto">
                {searchQuery 
                  ? "Aucun document ne correspond à votre recherche."
                  : "Aucun document disponible pour ce patient."
                }
              </p>
            </motion.div>
          )}
        </div>
      </main>
      </div>
    </div>
  );
}

