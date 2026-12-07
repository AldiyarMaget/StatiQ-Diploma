import { useState, type FormEvent, type KeyboardEvent } from 'react';
import { Loader2, Send } from 'lucide-react';
import { QUICK_PROMPTS_BY_MODE } from '../data/quickPrompts';
import type { UserMode } from '../types/chat';

interface ChatInputProps {
  mode: UserMode;
  isLoading: boolean;
  onSubmit: (question: string) => void;
}

export function ChatInput({ mode, isLoading, onSubmit }: ChatInputProps) {
  const [question, setQuestion] = useState('');
  const prompts = QUICK_PROMPTS_BY_MODE[mode];

  const submitCurrent = () => {
    const trimmed = question.trim();
    if (!trimmed || isLoading) {
      return;
    }
    onSubmit(trimmed);
    setQuestion('');
  };

  const handleFormSubmit = (event: FormEvent) => {
    event.preventDefault();
    submitCurrent();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submitCurrent();
    }
  };

  return (
    <div className="chat-input-dock">
      <div className="chat-input-container">
        <div className="quick-strip" aria-label="Contextual query examples">
          {prompts.map((item) => (
            <button
              key={item.id}
              type="button"
              className="quick-strip-pill"
              disabled={isLoading}
              onClick={() => onSubmit(item.prompt)}
              title={item.prompt}
            >
              {item.label}
            </button>
          ))}
        </div>

        <form
          className={`composer-form ${mode === 'analyst' ? 'analyst' : ''}`}
          onSubmit={handleFormSubmit}
        >
          <textarea
            className="composer-textarea"
            rows={1}
            value={question}
            disabled={isLoading}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              mode === 'analyst'
                ? 'Ask about REST endpoints, JSON schemas, headers, or error codes...'
                : 'Ask about reporting guidelines, Draft 010 / Error 104, or user roles...'
            }
            aria-label="Ask StatIQ"
          />
          <button
            type="submit"
            className={`composer-submit-btn ${mode === 'analyst' ? 'analyst' : ''}`}
            disabled={isLoading || question.trim().length === 0}
          >
            {isLoading ? <Loader2 size={15} /> : <Send size={15} />}
            <span>{isLoading ? 'Sending...' : 'Send'}</span>
          </button>
        </form>

        <div className="composer-hint">
          <span>Press Enter to submit · Shift+Enter for a new line</span>
          <span>Active persona: {mode === 'analyst' ? 'Analyst' : 'User'}</span>
        </div>
      </div>
    </div>
  );
}
