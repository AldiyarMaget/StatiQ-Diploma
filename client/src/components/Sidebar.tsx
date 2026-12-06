import { Activity, BookOpen, Cpu } from 'lucide-react';
import { CORPUS_DOCUMENTS } from '../data/quickPrompts';
import type { SystemStatusResponse, UserMode } from '../types/chat';

interface SidebarProps {
  mode: UserMode;
  status: SystemStatusResponse | null;
  statusError: boolean;
  mobileOpen: boolean;
}

export function Sidebar({ mode, status, statusError, mobileOpen }: SidebarProps) {
  return (
    <aside className={`sidebar ${mobileOpen ? 'mobile-open' : ''}`} aria-label="Knowledge Base Corpus">
      <section className="sidebar-section">
        <h2 className="sidebar-heading">
          <BookOpen size={13} />
          <span>Knowledge Base Corpus</span>
        </h2>
        <ul className="corpus-list">
          {CORPUS_DOCUMENTS.map((doc) => (
            <li key={doc.fileName} className="corpus-item">
              <div className="corpus-item-top">
                <span className="corpus-file" title={doc.fileName}>
                  {doc.fileName}
                </span>
                <span className="corpus-type-tag">{doc.docType}</span>
              </div>
              <p className="corpus-desc">{doc.description}</p>
            </li>
          ))}
        </ul>
      </section>

      <section className="sidebar-section">
        <h2 className="sidebar-heading">
          <Activity size={13} />
          <span>Service Telemetry</span>
        </h2>
        <div className="telemetry-card">
          <div className="telemetry-row">
            <span>Engine Status</span>
            <span className="telemetry-value">
              {statusError || !status ? 'OFFLINE' : status.status.toUpperCase()}
            </span>
          </div>
          <div className="telemetry-row">
            <span>Database &amp; pgvector</span>
            <span className="telemetry-value">
              {status ? `${status.database} · ${status.pgvectorEnabled ? 'HNSW' : 'NO VECTOR'}` : 'N/A'}
            </span>
          </div>
          <div className="telemetry-row">
            <span>Embedding Model</span>
            <span className="telemetry-value">
              {status ? `${status.embeddingModel} (${status.embeddingDimension}D)` : 'e5-small-v2-q (384D)'}
            </span>
          </div>
          <div className="telemetry-row">
            <span>Indexed Documents</span>
            <span className="telemetry-value">{status?.documentsLoaded ?? 0}</span>
          </div>
          <div className="telemetry-row">
            <span>Indexed Segments</span>
            <span className="telemetry-value">{status?.segmentsIndexed ?? 0}</span>
          </div>
        </div>
      </section>

      <section className="sidebar-section">
        <h2 className="sidebar-heading">
          <Cpu size={13} />
          <span>Active Persona</span>
        </h2>
        <div className={`persona-card ${mode === 'analyst' ? 'analyst' : ''}`}>
          <p className="persona-card-title">
            {mode === 'analyst' ? 'Analyst Mode (Technical)' : 'User Mode (Operational)'}
          </p>
          <p className="persona-card-desc">
            {mode === 'analyst'
              ? 'Exposes exact OpenAPI endpoints, HTTP methods, request/response JSON schemas, parameters, and status codes.'
              : 'Delivers clear step-by-step guidance, regulatory explanations, and Mermaid workflow diagrams without raw JSON payloads.'}
          </p>
        </div>
      </section>
    </aside>
  );
}
