export type UserMode = 'user' | 'analyst';

export type UserIntent =
  | 'API_REQUEST'
  | 'ROLES_AND_ACCESS'
  | 'PROCESS_GUIDELINE'
  | 'METHODOLOGY_REGULATION';

export interface ChatHistoryTurn {
  role: 'user' | 'assistant';
  content: string;
}

export interface ChatRequestPayload {
  question: string;
  mode: UserMode;
  messages: ChatHistoryTurn[];
}

export interface ChatResponsePayload {
  answer: string;
  intent: UserIntent | string;
  sources: string[];
  latencyMs: number;
}

export interface ChatErrorResponsePayload {
  error: string;
  status: number;
}

export interface SystemStatusResponse {
  status: string;
  database: string;
  pgvectorEnabled: boolean;
  embeddingModel: string;
  embeddingDimension: number;
  documentsLoaded: number;
  segmentsIndexed: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  mode: UserMode;
  intent?: string;
  sources?: string[];
  latencyMs?: number;
  isRefusal?: boolean;
  isError?: boolean;
  timestamp: string;
}
