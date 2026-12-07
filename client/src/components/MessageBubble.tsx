import { useState, type ReactNode } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  AlertCircle,
  Bot,
  Check,
  Clock,
  Compass,
  Copy,
  FileWarning,
  Paperclip,
  User,
} from 'lucide-react';
import { INSUFFICIENT_CONTEXT_MARKER } from '../api/statiqApi';
import type { ChatMessage } from '../types/chat';
import { MermaidDiagram } from './MermaidDiagram';

interface CodeBlockProps {
  language: string;
  code: string;
}

function CodeBlock({ language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="code-block-card">
      <div className="code-block-toolbar">
        <span>{language || 'code'}</span>
        <button type="button" className="code-copy-btn" onClick={handleCopy}>
          {copied ? <Check size={12} /> : <Copy size={12} />}
          <span>{copied ? 'Copied' : 'Copy'}</span>
        </button>
      </div>
      <pre className="code-block-pre">
        <code>{code}</code>
      </pre>
    </div>
  );
}

function stripTrailingSourceLine(content: string, hasSources: boolean): string {
  if (!hasSources) {
    return content;
  }
  return content.replace(/\n*📎\s*(?:\*\*)?(?:Source|Источник):(?:\*\*)?\s*[^\n]+$/iu, '').trim();
}

interface MessageBubbleProps {
  message: ChatMessage;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const isRefusal =
    Boolean(message.isRefusal) || message.content.trim() === INSUFFICIENT_CONTEXT_MARKER;
  const sources = !isRefusal && message.sources ? message.sources : [];
  const displayMarkdown = stripTrailingSourceLine(message.content, sources.length > 0);

  return (
    <article
      className={`message-row ${isUser ? 'user' : 'assistant'}`}
      data-testid={`message-${message.role}`}
    >
      <div
        className={`message-bubble ${isUser ? 'user' : 'assistant'} ${
          isUser && message.mode === 'analyst' ? 'analyst' : ''
        } ${message.isError ? 'error' : ''}`}
      >
        <div className="message-header">
          <span className="message-role-label">
            {isUser ? <User size={14} /> : <Bot size={14} />}
            <span>{isUser ? 'You' : 'StatIQ Assistant'}</span>
          </span>
          {!isUser && (
            <span className={`message-mode-badge ${message.mode === 'analyst' ? 'analyst' : ''}`}>
              {message.mode === 'analyst' ? 'Analyst Mode' : 'User Mode'}
            </span>
          )}
        </div>

        {isUser ? (
          <p className="user-message-text">{message.content}</p>
        ) : message.isError ? (
          <div className="refusal-card" role="alert">
            <AlertCircle size={18} />
            <div>
              <p className="refusal-title">Unable to reach StatIQ knowledge engine</p>
              <p className="refusal-body">{message.content}</p>
            </div>
          </div>
        ) : isRefusal ? (
          <div className="refusal-card" data-testid="insufficient-context-card">
            <FileWarning size={18} />
            <div>
              <p className="refusal-title">Insufficient evidence in indexed documents</p>
              <p className="refusal-body">
                The indexed corporate regulations, RBAC matrix, and OpenAPI contracts do not contain
                verified information to answer this question. Try rephrasing with specific document
                terms, role identifiers, or endpoint paths.
              </p>
            </div>
          </div>
        ) : (
          <div className="markdown-body">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                pre({ children }: { children?: ReactNode }) {
                  return <>{children}</>;
                },
                code({
                  className,
                  children,
                }: {
                  className?: string;
                  children?: ReactNode;
                }) {
                  const rawCode = String(children ?? '');
                  const match = /language-([\w-]+)/i.exec(className || '');
                  const isBlock = Boolean(match) || rawCode.includes('\n');

                  if (!isBlock) {
                    return <code className="inline-code">{rawCode}</code>;
                  }

                  const cleanCode = rawCode.replace(/\n$/, '');
                  const language = match ? match[1].toLowerCase() : '';
                  if (language === 'mermaid') {
                    return <MermaidDiagram code={cleanCode} />;
                  }
                  return <CodeBlock language={language} code={cleanCode} />;
                },
              }}
            >
              {displayMarkdown}
            </ReactMarkdown>
          </div>
        )}

        {!isUser && !message.isError && (sources.length > 0 || message.intent || message.latencyMs !== undefined) && (
          <footer className="message-footer">
            {sources.length > 0 ? (
              <div className="source-chips" aria-label="Source citations">
                {sources.map((src) => (
                  <span key={src} className="source-chip">
                    <Paperclip size={12} />
                    <span>{src}</span>
                  </span>
                ))}
              </div>
            ) : (
              <span />
            )}

            <div className="meta-badges">
              {message.intent && (
                <span className="intent-badge" title="Classified semantic intent">
                  <Compass size={12} />
                  <span>{message.intent}</span>
                </span>
              )}
              {message.latencyMs !== undefined && (
                <span className="latency-badge" title="End-to-end response latency">
                  <Clock size={12} />
                  <span>{message.latencyMs} ms</span>
                </span>
              )}
            </div>
          </footer>
        )}
      </div>
    </article>
  );
}
