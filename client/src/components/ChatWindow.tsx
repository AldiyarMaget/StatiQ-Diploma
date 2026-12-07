import { useEffect, useRef } from 'react';
import { Sparkles } from 'lucide-react';
import { QUICK_PROMPTS_BY_MODE } from '../data/quickPrompts';
import type { ChatMessage, UserMode } from '../types/chat';
import { MessageBubble } from './MessageBubble';

interface ChatWindowProps {
  messages: ChatMessage[];
  mode: UserMode;
  isLoading: boolean;
  onSelectPrompt: (prompt: string) => void;
}

export function ChatWindow({ messages, mode, isLoading, onSelectPrompt }: ChatWindowProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);
  const prompts = QUICK_PROMPTS_BY_MODE[mode];

  useEffect(() => {
    bottomRef.current?.scrollIntoView?.({ behavior: 'smooth' });
  }, [messages, isLoading]);

  return (
    <div className="chat-scroll-area">
      {messages.length === 0 ? (
        <section className="empty-state" aria-label="Discovery starter prompts">
          <span className={`empty-badge ${mode === 'analyst' ? 'analyst' : ''}`}>
            <Sparkles size={13} />
            <span>{mode === 'analyst' ? 'Analyst Mode · OpenAPI & Schemas' : 'User Mode · Procedures & Flows'}</span>
          </span>
          <h1 className="empty-title">Ask StatIQ across regulations and API contracts</h1>
          <p className="empty-subtitle">
            {mode === 'analyst'
              ? 'Query exact REST endpoint signatures, path/header parameters, JSON request & response models, and RBAC matrices.'
              : 'Explore step-by-step reporting workflows, lifecycle state diagrams (Draft 010 → Approved 020), error remediation, and roles.'}
          </p>

          <div className="quick-grid">
            {prompts.map((item) => (
              <button
                key={item.id}
                type="button"
                className="quick-card"
                onClick={() => onSelectPrompt(item.prompt)}
              >
                <span className="quick-card-tag">{item.tag}</span>
                <span className="quick-card-label">{item.label}</span>
                <span className="quick-card-prompt">{item.prompt}</span>
              </button>
            ))}
          </div>
        </section>
      ) : (
        <div className="chat-thread">
          {messages.map((msg) => (
            <MessageBubble key={msg.id} message={msg} />
          ))}

          {isLoading && (
            <div className="skeleton-card" role="status" aria-label="Generating grounded answer">
              <div className="skeleton-label">
                <span>Routing intent &amp; synthesizing grounded response...</span>
              </div>
              <div className="skeleton-line long" />
              <div className="skeleton-line medium" />
              <div className="skeleton-line short" />
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      )}
    </div>
  );
}
