import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react';
import { z } from 'zod';

// ===== SCHEMAS =====

// Patient search response
const PatientSchema = z.object({
  patient_id: z.string(),
  label: z.string(),
  count: z.number(),
});

const PatientSearchResponseSchema = z.object({
  patients: z.array(PatientSchema),
  total: z.number(),
});

// Document schemas
const DocumentMetadataSchema = z.object({
  filename: z.string().optional(),
  patient_id: z.string().optional(),
  file_path: z.string().optional(),
  file_size: z.number().optional(),
  created_at: z.string().optional(),
  modified_at: z.string().optional(),
});

const DocumentListItemSchema = z.object({
  external_id: z.string(),
  metadata: DocumentMetadataSchema,
  has_content: z.boolean(),
});

const DocumentListResponseSchema = z.object({
  source: z.string(),
  documents: z.array(DocumentListItemSchema),
  total: z.number().optional(),
});

// Fetch response
const FetchDocumentSchema = z.object({
  external_id: z.string(),
  metadata: DocumentMetadataSchema,
  file_size: z.number(),
  content_available: z.boolean(),
  error: z.string().optional(),
});

const FetchResponseSchema = z.object({
  source: z.string(),
  documents: z.array(FetchDocumentSchema),
  total_requested: z.number(),
  total_retrieved: z.number(),
  successful: z.number(),
});

// Task schemas
const TaskResultSchema = z.object({
  status: z.string(),
  total_documents: z.number().optional(),
  processed_count: z.number().optional(),
  successful_count: z.number().optional(),
  failed_count: z.number().optional(),
  current_document: z.string().optional().nullable(),
  results: z.array(z.any()).optional(),
  progress_percentage: z.number().optional(),
});

const TaskStatusSchema = z.object({
  status: z.enum(['pending', 'processing', 'completed', 'failed', 'cancelled']),
  result: TaskResultSchema.optional().nullable(),
  error: z.string().optional().nullable(),
  exc_type: z.string().optional().nullable(),
  exc_message: z.string().optional().nullable(),
});

// Document metadata (from DB)
const DocumentSchema = z.object({
  source: z.string(),
  external_id: z.string(),
  id: z.number().optional(),
  status: z.string(),
  document_metadata: DocumentMetadataSchema,
  content: z.string().optional(),
  summary: z.string().optional(),
  tags: z.union([z.array(z.string()), z.record(z.unknown())]).optional(),
  file_path: z.string().optional(),
  file_size: z.number().optional(),
  checksum: z.string().optional(),
  error_message: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string(),
});

// ===== TYPES =====
export type Patient = z.infer<typeof PatientSchema>;
export type PatientSearchResponse = z.infer<typeof PatientSearchResponseSchema>;
export type DocumentListItem = z.infer<typeof DocumentListItemSchema>;
export type DocumentListResponse = z.infer<typeof DocumentListResponseSchema>;
export type FetchDocument = z.infer<typeof FetchDocumentSchema>;
export type FetchResponse = z.infer<typeof FetchResponseSchema>;
export type TaskStatus = z.infer<typeof TaskStatusSchema>;
export type Document = z.infer<typeof DocumentSchema>;

// ===== API SLICE =====
export const api = createApi({
  reducerPath: 'api',
  baseQuery: fetchBaseQuery({
    baseUrl: '/api/backend',
    credentials: 'include',
    prepareHeaders: (headers, { getState }) => {
      // Get token from localStorage or state
      const token = localStorage.getItem('access_token');
      if (token) {
        headers.set('authorization', `Bearer ${token}`);
      }
      return headers;
    },
  }),
  tagTypes: ['Patient', 'Document', 'Task'],
  endpoints: (builder) => ({
    // Patient search
    searchPatients: builder.query<PatientSearchResponse, { q?: string; limit?: number }>({
      query: ({ q, limit = 50 }) => ({
        url: 'patients/search',
        params: { q, limit },
      }),
      transformResponse: (response: unknown) => PatientSearchResponseSchema.parse(response),
      providesTags: ['Patient'],
    }),

    // Document listing
    listDocuments: builder.query<DocumentListResponse, { 
      source: string; 
      patientId: string; 
      limit?: number; 
      offset?: number;
      query?: Record<string, any>;
    }>({
      query: ({ source, patientId, limit = 50, offset = 0, query }) => ({
        url: `documents/retriever/${source}/${patientId}/list`,
        method: 'POST',
        body: query || {},
        params: { limit, offset },
      }),
      transformResponse: (response: unknown) => DocumentListResponseSchema.parse(response),
      providesTags: (result, error, { source, patientId }) => [
        { type: 'Document', id: `${source}-${patientId}` },
      ],
    }),

    // Fetch documents
    fetchDocuments: builder.mutation<FetchResponse, {
      source: string;
      externalIds: string[];
    }>({
      query: ({ source, externalIds }) => ({
        url: `documents/retriever/${source}/fetch`,
        method: 'POST',
        body: externalIds,
      }),
      transformResponse: (response: unknown) => FetchResponseSchema.parse(response),
      invalidatesTags: (result, error, { source }) => [
        { type: 'Document', id: source },
      ],
    }),

    // Get document metadata
    getDocumentMetadata: builder.query<Document, { source: string; externalId: string }>({
      query: ({ source, externalId }) => `documents/${source}/${externalId}/metadata`,
      transformResponse: (response: unknown) => {
        // Skip Zod validation for now due to v4 compatibility issues
        return response as Document;
      },
      providesTags: (result, error, { source, externalId }) => [
        { type: 'Document', id: `${source}-${externalId}` },
      ],
    }),

    // Summarize documents
    summarizeDocuments: builder.mutation<{ message: string; task_id: string; total_documents: number }, {
      source: string;
      externalIds: string[];
    }>({
      query: ({ source, externalIds }) => ({
        url: `documents/retriever/${source}/summarize`,
        method: 'POST',
        body: externalIds,
      }),
      invalidatesTags: (result, error, { source }) => [
        { type: 'Document', id: source },
        'Task',
      ],
    }),

    // Extract documents
    extractDocuments: builder.mutation<{ message: string; task_id: string; total_documents: number }, {
      source: string;
      externalIds: string[];
    }>({
      query: ({ source, externalIds }) => ({
        url: `documents/retriever/${source}/extract`,
        method: 'POST',
        body: externalIds,
      }),
      invalidatesTags: (result, error, { source }) => [
        { type: 'Document', id: source },
        'Task',
      ],
    }),

    // Get task status
    getTaskStatus: builder.query<TaskStatus, string>({
      query: (taskId) => `tasks/${taskId}`,
      transformResponse: (response: unknown) => TaskStatusSchema.parse(response),
      providesTags: (result, error, taskId) => [
        { type: 'Task', id: taskId },
      ],
      // Poll every 1 second when task is processing
      pollingInterval: (result, error, taskId) => {
        if (result?.status === 'processing' || result?.status === 'pending') {
          return 1000;
        }
        return 0; // Stop polling when completed/failed/cancelled
      },
    }),

    // Chat with RAG
    chat: builder.mutation<{ response: string; sources?: string[] }, {
      source: string;
      patientId: string;
      message: string;
    }>({
      query: ({ source, patientId, message }) => ({
        url: `chat/${source}/${patientId}`,
        method: 'POST',
        body: { message },
      }),
      transformResponse: (response: unknown) => {
        return z.object({
          response: z.string(),
          sources: z.array(z.string()).optional(),
        }).parse(response);
      },
    }),

    // Cancel task
    cancelTask: builder.mutation<{ task_id: string; status: string; message: string }, string>({
      query: (taskId) => ({
        url: `tasks/${taskId}/cancel`,
        method: 'POST',
      }),
      invalidatesTags: (result, error, taskId) => [
        { type: 'Task', id: taskId },
      ],
    }),

    // Delete document
    deleteDocument: builder.mutation<{ message: string; file_deleted: boolean; file_note?: string }, {
      source: string;
      externalId: string;
    }>({
      query: ({ source, externalId }) => ({
        url: `documents/${source}/${externalId}`,
        method: 'DELETE',
      }),
      invalidatesTags: (result, error, { source, externalId }) => [
        { type: 'Document', id: `${source}-${externalId}` },
      ],
    }),

    // Download document file
    downloadDocument: builder.mutation<Blob, { source: string; externalId: string }>({
      query: ({ source, externalId }) => ({
        url: `documents/${source}/${externalId}/file`,
        responseType: 'blob',
      }),
    }),

  }),
});

// Export hooks
export const {
  useSearchPatientsQuery,
  useListDocumentsQuery,
  useFetchDocumentsMutation,
  useGetDocumentMetadataQuery,
  useSummarizeDocumentsMutation,
  useExtractDocumentsMutation,
  useGetTaskStatusQuery,
  useCancelTaskMutation,
  useDeleteDocumentMutation,
  useDownloadDocumentMutation,
  useChatMutation,
} = api;

