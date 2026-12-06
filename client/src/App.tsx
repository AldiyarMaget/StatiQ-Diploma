import { useCallback, useEffect, useState } from 'react';
import {
  fetchSystemStatus,
  INSUFFICIENT_CONTEXT_MARKER,
  sendChatMessage,
} from './api/statiqApi';
import { ChatInput } from './components/ChatInput';
import { ChatWindow } from './components/ChatWindow';
import { Header } from './components/Header';
import { Sidebar } from './components/Sidebar';
import type { ChatMessage, SystemStatusResponse, UserMode } from './types/chat';

function createMessageId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return crypto.randomUUID();
  }
  return `msg-${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

export function App() {
  const [mode, setMode] = useState<UserMode>('user');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [statusError, setStatusError] = useState(false);
  const [isCheckingStatus, setIsCheckingStatus] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const loadStatus = useCallback(async () => {
    setIsCheckingStatus(true);
    try {
      const nextStatus = await fetchSystemStatus();
      setStatus(nextStatus);
      setStatusError(false);
    } catch {
      setStatusError(true);
    } finally {
      setIsCheckingStatus(false);
    }
  }, []);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  const handleSubmitQuestion = async (question: string) => {
    const trimmed = question.trim();
    if (!trimmed || isLoading) {
      return;
    }

    const activeMode = mode;
    const historySnapshot = messages;
    const userMessage: ChatMessage = {
      id: createMessageId(),
      role: 'user',
      content: trimmed,
      mode: activeMode,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);
    setSidebarOpen(false);

    try {
      const response = await sendChatMessage(trimmed, activeMode, historySnapshot);
      const isRefusal = response.answer.trim() === INSUFFICIENT_CONTEXT_MARKER;

      const assistantMessage: ChatMessage = {
        id: createMessageId(),
        role: 'assistant',
        content: response.answer,
        mode: activeMode,
        intent: response.intent,
        sources: isRefusal ? [] : response.sources ?? [],
        latencyMs: response.latencyMs,
        isRefusal,
        timestamp: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err: unknown) {
      const errorText = err instanceof Error ? err.message : 'Unexpected backend error';
      const errorMessage: ChatMessage = {
        id: createMessageId(),
        role: 'assistant',
        content: errorText,
        mode: activeMode,
        isError: true,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleClearChat = () => {
    setMessages([]);
  };

  return (
    <div className="app-shell">
      <Header
        mode={mode}
        onModeChange={setMode}
        status={status}
        statusError={statusError}
        isCheckingStatus={isCheckingStatus}
        onRefreshStatus={() => void loadStatus()}
        onClearChat={handleClearChat}
        hasMessages={messages.length > 0}
        onToggleSidebar={() => setSidebarOpen((prev) => !prev)}
      />

      <div className="workspace-body">
        <Sidebar
          mode={mode}
          status={status}
          statusError={statusError}
          mobileOpen={sidebarOpen}
        />

        <main className="chat-main">
          <ChatWindow
            messages={messages}
            mode={mode}
            isLoading={isLoading}
            onSelectPrompt={(prompt) => void handleSubmitQuestion(prompt)}
          />
          <ChatInput
            mode={mode}
            isLoading={isLoading}
            onSubmit={(question) => void handleSubmitQuestion(question)}
          />
        </main>
      </div>
    </div>
  );
}

export default App;
