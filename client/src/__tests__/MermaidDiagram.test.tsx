import { render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { initializeMock, renderMock } = vi.hoisted(() => ({
  initializeMock: vi.fn(),
  renderMock: vi.fn(),
}));

vi.mock('mermaid', () => ({
  default: {
    initialize: initializeMock,
    render: renderMock,
  },
}));

import { MermaidDiagram } from '../components/MermaidDiagram';

describe('MermaidDiagram', () => {
  beforeEach(() => {
    initializeMock.mockClear();
    renderMock.mockReset();
  });

  it('renders valid Mermaid SVG with startOnLoad=false and a colon-free DOM ID', async () => {
    renderMock.mockResolvedValueOnce({
      svg: '<svg data-testid="rendered-svg"><text>Draft 010</text></svg>',
    });

    render(<MermaidDiagram code={'graph TD\n    A[Draft 010] --> B[Approved 020]'} />);

    await waitFor(() => {
      expect(renderMock).toHaveBeenCalledTimes(1);
    });

    expect(initializeMock).toHaveBeenCalledWith(
      expect.objectContaining({
        startOnLoad: false,
      }),
    );

    const [renderId] = renderMock.mock.calls[0] as [string, string];
    expect(renderId).not.toContain(':');
    expect(renderId).toMatch(/^[a-zA-Z0-9_-]+$/);

    const svgStage = await screen.findByTestId('mermaid-svg-container');
    expect(svgStage.innerHTML).toContain('Draft 010');
  });

  it('falls back gracefully to displaying source code when Mermaid parsing fails', async () => {
    renderMock.mockRejectedValueOnce(new Error('Syntax error in text'));

    const brokenDiagram = 'graph TD\n    A[Broken -->';
    render(<MermaidDiagram code={brokenDiagram} />);

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/Diagram syntax could not be rendered/i);
    expect(screen.getByText(/A\[Broken -->/)).toBeInTheDocument();
    expect(screen.queryByTestId('mermaid-svg-container')).not.toBeInTheDocument();
  });
});
