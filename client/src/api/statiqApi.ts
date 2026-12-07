import type {
  ChatErrorResponsePayload,
  ChatHistoryTurn,
  ChatMessage,
  ChatRequestPayload,
  ChatResponsePayload,
  SystemStatusResponse,
  UserMode,
} from '../types/chat';

export const INSUFFICIENT_CONTEXT_MARKER = '[INSUFFICIENT_CONTEXT]';

const MAX_HISTORY_TURNS = 10;

function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL ?? '';
  return configured.replace(/\/+$/, '');
}

/**
 * Filters out refusal and error turns and maps remaining history strictly to { role, content }.
 */
export function buildHistoryPayload(messages: ChatMessage[]): ChatHistoryTurn[] {
  const validTurns = messages
    .filter((msg) => !msg.isRefusal && !msg.isError && msg.content.trim().length > 0)
    .map<ChatHistoryTurn>((msg) => ({
      role: msg.role,
      content: msg.content,
    }));

  if (validTurns.length <= MAX_HISTORY_TURNS) {
    return validTurns;
  }
  return validTurns.slice(validTurns.length - MAX_HISTORY_TURNS);
}

export async function fetchSystemStatus(): Promise<SystemStatusResponse> {
  const response = await fetch(`${getApiBaseUrl()}/api/status`, {
    method: 'GET',
    headers: {
      Accept: 'application/json',
    },
  });

  const payload = (await response.json().catch(() => null)) as SystemStatusResponse | null;
  if (!response.ok) {
    if (payload && typeof payload.status === 'string') {
      return payload;
    }
    throw new Error(`Status check failed with HTTP ${response.status}`);
  }

  if (!payload) {
    throw new Error('Empty status payload returned by backend');
  }
  return payload;
}

export async function sendChatMessage(
  question: string,
  mode: UserMode,
  historyMessages: ChatMessage[],
): Promise<ChatResponsePayload> {
  const requestBody: ChatRequestPayload = {
    question: question.trim(),
    mode,
    messages: buildHistoryPayload(historyMessages),
  };

  const response = await fetch(`${getApiBaseUrl()}/api/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    },
    body: JSON.stringify(requestBody),
  });

  const rawBody = await response.json().catch(() => null);
  if (!response.ok) {
    const errPayload = rawBody as Partial<ChatErrorResponsePayload> | null;
    const message =
      errPayload && typeof errPayload.error === 'string' && errPayload.error.trim().length > 0
        ? errPayload.error
        : `Request failed with HTTP ${response.status}`;
    throw new Error(message);
  }

  return rawBody as ChatResponsePayload;
}
