import { Code2, Menu, RefreshCw, ShieldCheck, Trash2, User } from 'lucide-react';
import type { SystemStatusResponse, UserMode } from '../types/chat';

interface HeaderProps {
  mode: UserMode;
  onModeChange: (mode: UserMode) => void;
  status: SystemStatusResponse | null;
  statusError: boolean;
  isCheckingStatus: boolean;
  onRefreshStatus: () => void;
  onClearChat: () => void;
  hasMessages: boolean;
  onToggleSidebar: () => void;
}

export function Header({
  mode,
  onModeChange,
  status,
  statusError,
  isCheckingStatus,
  onRefreshStatus,
  onClearChat,
  hasMessages,
  onToggleSidebar,
}: HeaderProps) {
  const statusState = statusError || !status
    ? 'offline'
    : status.status === 'ready'
      ? 'ready'
      : 'degraded';

  const statusLabel =
    statusState === 'ready'
      ? `Ready · ${status?.documentsLoaded ?? 0} docs / ${status?.segmentsIndexed ?? 0} segments`
      : statusState === 'degraded'
        ? `Degraded · DB ${status?.database ?? 'DOWN'}`
        : 'Backend offline';

  return (
    <header className="app-header">
      <div className="header-brand-group">
        <button
          type="button"
          className="mobile-menu-btn"
          onClick={onToggleSidebar}
          aria-label="Toggle knowledge corpus sidebar"
        >
          <Menu size={18} />
        </button>
        <div className="brand-mark" aria-hidden="true">
          <ShieldCheck size={20} />
        </div>
        <div className="brand-titles">
          <span className="brand-name">StatIQ</span>
          <span className="brand-subtitle">Enterprise Knowledge Discovery</span>
        </div>
      </div>

      <div className="header-controls">
        <div className="role-toggle" role="group" aria-label="Persona mode">
          <button
            type="button"
            className={`role-toggle-btn ${mode === 'user' ? 'active-user' : ''}`}
            aria-pressed={mode === 'user'}
            onClick={() => onModeChange('user')}
          >
            <User size={15} />
            <span>User</span>
          </button>
          <button
            type="button"
            className={`role-toggle-btn ${mode === 'analyst' ? 'active-analyst' : ''}`}
            aria-pressed={mode === 'analyst'}
            onClick={() => onModeChange('analyst')}
          >
            <Code2 size={15} />
            <span>Analyst</span>
          </button>
        </div>

        <div className={`status-pill ${statusState}`} data-testid="backend-status-pill">
          <span className="status-dot" aria-hidden="true" />
          <span>{statusLabel}</span>
          <button
            type="button"
            className="status-refresh-btn"
            onClick={onRefreshStatus}
            disabled={isCheckingStatus}
            aria-label="Refresh backend status"
            title="Refresh backend status"
          >
            <RefreshCw size={13} className={isCheckingStatus ? 'spin' : undefined} />
          </button>
        </div>

        <button
          type="button"
          className="icon-btn"
          onClick={onClearChat}
          disabled={!hasMessages}
          aria-label="Clear chat history"
        >
          <Trash2 size={15} />
          <span>Clear Chat</span>
        </button>
      </div>
    </header>
  );
}
