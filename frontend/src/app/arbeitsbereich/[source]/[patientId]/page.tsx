"use client";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useListDocumentsQuery, useFetchDocumentsMutation, useSummarizeDocumentsMutation, useExtractDocumentsMutation, useGetTaskStatusQuery } from "@/store/api";
import { useInView } from "react-intersection-observer";
import DocumentCard from "@/components/DocumentCard";
import ChatPanel from "@/components/ChatPanel";

export default function WorkspacePage() {
  const params = useParams<{ source: string; patientId: string }>();
  const { source, patientId } = params;
  
  const [offset, setOffset] = useState(0);
  const [allDocuments, setAllDocuments] = useState<any[]>([]);
  const [hasTriggeredFetch, setHasTriggeredFetch] = useState(false);
  const [activeTasks, setActiveTasks] = useState<string[]>([]);
  const [completedTasks, setCompletedTasks] = useState<string[]>([]);
  
  const { ref: loadMoreRef, inView } = useInView({
    threshold: 0.1,
  });

  // List documents with pagination
  const { 
    data: listData, 
    isLoading: isLoadingList, 
    error: listError,
    refetch: refetchList 
  } = useListDocumentsQuery({ 
    source, 
    patientId, 
    limit: 20, 
    offset 
  });

  // Mutations for fetch, summarize, extract
  const [fetchDocuments] = useFetchDocumentsMutation();
  const [summarizeDocuments] = useSummarizeDocumentsMutation();
  const [extractDocuments] = useExtractDocumentsMutation();

  // Track task status
  const { data: summarizeTaskStatus } = useGetTaskStatusQuery(
    activeTasks[0] || '',
    { 
      skip: !activeTasks[0] || completedTasks.includes(activeTasks[0])
    }
  );
  
  const { data: extractTaskStatus } = useGetTaskStatusQuery(
    activeTasks[1] || '',
    { 
      skip: !activeTasks[1] || completedTasks.includes(activeTasks[1])
    }
  );

  // Auto-fetch documents when list is loaded
  useEffect(() => {
    if (listData?.documents && listData.documents.length > 0 && !hasTriggeredFetch) {
      setHasTriggeredFetch(true);
      
      // Fetch all documents
      const externalIds = listData.documents.map(doc => doc.external_id);
      fetchDocuments({ source, externalIds }).then((fetchResult) => {
        // Update allDocuments with fetch results
        if (fetchResult.data?.documents) {
          setAllDocuments(prev => 
            prev.map(doc => {
              const fetchedDoc = fetchResult.data.documents.find(fd => fd.external_id === doc.external_id);
              return fetchedDoc ? { ...doc, has_content: fetchedDoc.content_available } : doc;
            })
          );
        }
        
        // Trigger summarize and extract tasks and track the task IDs
        summarizeDocuments({ source, externalIds }).then((summarizeResult) => {
          if (summarizeResult.data?.task_id) {
            console.log(`Summarize task started: ${summarizeResult.data.task_id}`);
            setActiveTasks(prev => [...prev, summarizeResult.data.task_id]);
          }
        });
        
        extractDocuments({ source, externalIds }).then((extractResult) => {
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

  // Track when tasks are completed
  useEffect(() => {
    console.log('Summarize task status:', summarizeTaskStatus);
    if (summarizeTaskStatus?.status === 'completed' && !completedTasks.includes(activeTasks[0])) {
      setCompletedTasks(prev => [...prev, activeTasks[0]]);
      console.log(`Summarize task completed: ${activeTasks[0]}`);
    }
  }, [summarizeTaskStatus, activeTasks, completedTasks]);

  useEffect(() => {
    console.log('Extract task status:', extractTaskStatus);
    if (extractTaskStatus?.status === 'completed' && !completedTasks.includes(activeTasks[1])) {
      setCompletedTasks(prev => [...prev, activeTasks[1]]);
      console.log(`Extract task completed: ${activeTasks[1]}`);
    }
  }, [extractTaskStatus, activeTasks, completedTasks]);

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

  return (
    <div className="h-screen flex">
                    <aside className="w-[420px] max-w-full border-r bg-base-100">
                <ChatPanel 
                  source={source} 
                  patientId={patientId} 
                  isActive={allTasksCompleted} 
                />
              </aside>
      <main className="flex-1 p-4 overflow-y-auto">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-xl font-semibold">Arbeitsbereich</h1>
            <div className="text-sm opacity-70">Quelle: {source} · Patient: {patientId}</div>
          </div>
                            {hasTriggeredFetch && (
                    <div className="flex items-center gap-2">
                      <div className="badge badge-primary">Verarbeitung gestartet</div>
                      {activeTasks.length > 0 && (
                        <div className="badge badge-outline">
                          {activeTasks.length} Aufgabe{activeTasks.length > 1 ? 'n' : ''} aktiv
                        </div>
                      )}
                    </div>
                  )}
        </div>

        {isLoading && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {[...Array(6)].map((_, i) => (
              <div key={i} className="skeleton h-32"></div>
            ))}
          </div>
        )}

        {listError && (
          <div className="alert alert-error">
            <span>Fehler beim Laden der Dokumente: {String(listError)}</span>
          </div>
        )}

        {!isLoading && allDocuments.length > 0 && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {allDocuments.map((doc) => (
              <DocumentCard 
                key={doc.external_id} 
                document={doc} 
                source={source}
              />
            ))}
            
            {/* Load more trigger */}
            <div ref={loadMoreRef} className="col-span-full flex justify-center py-4">
              {isLoadingList && offset > 0 && (
                <div className="loading loading-spinner loading-md"></div>
              )}
            </div>
          </div>
        )}

        {!isLoading && allDocuments.length === 0 && !listError && (
          <div className="text-center py-8 text-base-content opacity-60">
            Keine Dokumente gefunden
          </div>
        )}
      </main>
    </div>
  );
}
