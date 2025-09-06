// constants.ts
export const ChatStatus = {
    PATIENT: 'patient' as const,
    REPORT: 'report' as const,
    GENERAL: 'general' as const,
    AUTO: 'auto' as const,
  };
  
  // Optional: Type definition for AppStatus
  export type ChatStatusType = keyof typeof ChatStatus;

  export enum STREAMING_EVENTS {
    SESSION_ID = '[SESSION_ID]',
    MESSAGE = '[MESSAGE]',
    SOURCE = '[SOURCE]',
    DONE = '[DONE]',
  }