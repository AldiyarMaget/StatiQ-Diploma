import { useEffect, useId, useRef, useState } from 'react';
import mermaid from 'mermaid';
import { AlertTriangle, Check, Copy, GitBranch } from 'lucide-react';

let mermaidInitialized = false;

function ensureMermaidInitialized(): void {
  if (mermaidInitialized) {
    return;
  }
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: 'strict',
    theme: 'base',
    themeVariables: {
      fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif',
      fontSize: '13px',
      primaryColor: '#ECFDF5',
      primaryTextColor: '#0F172A',
      primaryBorderColor: '#059669',
      lineColor: '#059669',
      secondaryColor: '#F0FDFA',
      secondaryBorderColor: '#0F766E',
      secondaryTextColor: '#0F172A',
      tertiaryColor: '#FFFFFF',
      tertiaryBorderColor: '#A7F3D0',
      tertiaryTextColor: '#0F172A',
      mainBkg: '#ECFDF5',
      nodeBorder: '#059669',
      clusterBkg: '#F8FAFC',
      clusterBorder: '#A7F3D0',
      edgeLabelBackground: '#FFFFFF',
      actorBkg: '#ECFDF5',
      actorBorder: '#059669',
      actorTextColor: '#0F172A',
      signalColor: '#059669',
      signalTextColor: '#0F172A',
    },
  });
  mermaidInitialized = true;
}

interface MermaidDiagramProps {
  code: string;
}

export function MermaidDiagram({ code }: MermaidDiagramProps) {
  const reactId = useId();
  const renderCounterRef = useRef(0);
  const [svgMarkup, setSvgMarkup] = useState<string>('');
  const [renderError, setRenderError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<'diagram' | 'source'>('diagram');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const trimmedCode = code.trim();

    if (!trimmedCode) {
      setSvgMarkup('');
      setRenderError('Empty Mermaid diagram block.');
      return;
    }

    ensureMermaidInitialized();
    renderCounterRef.current += 1;
    const safePrefix = reactId.replace(/[^a-zA-Z0-9_-]/g, '') || 'statiq';
    const renderId = `mermaid-${safePrefix}-${renderCounterRef.current}`;

    setRenderError(null);
    mermaid
      .render(renderId, trimmedCode)
      .then((result) => {
        if (!cancelled) {
          setSvgMarkup(result.svg);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          const message = err instanceof Error ? err.message : 'Unable to parse Mermaid diagram syntax.';
          setSvgMarkup('');
          setRenderError(message);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [code, reactId]);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  };

  const showSource = Boolean(renderError) || viewMode === 'source';

  return (
    <div className="mermaid-card" data-testid="mermaid-diagram-card">
      <div className="mermaid-toolbar">
        <span className="mermaid-title">
          <GitBranch size={14} />
          <span>Workflow Diagram</span>
        </span>
        <div className="mermaid-actions">
          {!renderError && (
            <>
              <button
                type="button"
                className={`mermaid-tab-btn ${viewMode === 'diagram' ? 'active' : ''}`}
                onClick={() => setViewMode('diagram')}
              >
                Diagram
              </button>
              <button
                type="button"
                className={`mermaid-tab-btn ${viewMode === 'source' ? 'active' : ''}`}
                onClick={() => setViewMode('source')}
              >
                Source
              </button>
            </>
          )}
          <button type="button" className="code-copy-btn" onClick={handleCopy}>
            {copied ? <Check size={12} /> : <Copy size={12} />}
            <span>{copied ? 'Copied' : 'Copy'}</span>
          </button>
        </div>
      </div>

      {renderError && (
        <div className="mermaid-fallback-banner" role="alert">
          <AlertTriangle size={14} />
          <span>Diagram syntax could not be rendered — showing Mermaid source.</span>
        </div>
      )}

      {showSource ? (
        <pre className="code-block-pre">
          <code>{code}</code>
        </pre>
      ) : (
        <div
          className="mermaid-svg-stage"
          data-testid="mermaid-svg-container"
          dangerouslySetInnerHTML={{ __html: svgMarkup }}
        />
      )}
    </div>
  );
}
