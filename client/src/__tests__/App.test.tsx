import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';

const MOCK_STATUS = {
  status: 'ready',
  database: 'UP',
  pgvectorEnabled: true,
  embeddingModel: 'e5-small-v2-q',
  embeddingDimension: 384,
  documentsLoaded: 4,
  segmentsIndexed: 19,
};

describe('StatIQ App', () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    vi.stubGlobal('fetch', fetchMock);
    Element.prototype.scrollIntoView = vi.fn();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    fetchMock.mockReset();
  });

  it('switches between User and Analyst roles and dispatches mode in POST /api/chat', async () => {
    fetchMock.mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.endsWith('/api/status')) {
        return new Response(JSON.stringify(MOCK_STATUS), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/api/chat')) {
        const payload = JSON.parse(String(init?.body)) as { mode: string; question: string };
        return new Response(
          JSON.stringify({
            answer:
              payload.mode === 'analyst'
                ? '### Endpoint\n`POST /api/v1/packages/submit`\n\n```json\n{"organizationId":"UUID"}\n```'
                : 'Follow steps 1 to 3.',
            intent: 'API_REQUEST',
            sources: ['reporting-gateway-api.yaml'],
            latencyMs: 42,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      throw new Error(`Unexpected fetch URL: ${url}`);
    });

    const user = userEvent.setup();
    render(<App />);

    expect(await screen.findByText(/Ready · 4 docs \/ 19 segments/i)).toBeInTheDocument();

    const userBtn = screen.getByRole('button', { name: /^User$/i });
    const analystBtn = screen.getByRole('button', { name: /^Analyst$/i });
    expect(userBtn).toHaveAttribute('aria-pressed', 'true');
    expect(analystBtn).toHaveAttribute('aria-pressed', 'false');

    await user.click(analystBtn);
    expect(analystBtn).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getAllByText(/POST \/api\/v1\/packages\/submit schema/i).length).toBeGreaterThan(0);

    const textarea = screen.getByLabelText('Ask StatIQ');
    await user.type(textarea, 'What is the submit endpoint schema?{Enter}');

    await waitFor(() => {
      const chatCall = fetchMock.mock.calls.find(([u]) => String(u).endsWith('/api/chat'));
      expect(chatCall).toBeDefined();
      const sentBody = JSON.parse(String(chatCall?.[1]?.body)) as {
        question: string;
        mode: string;
        messages: unknown[];
      };
      expect(sentBody.mode).toBe('analyst');
      expect(sentBody.question).toBe('What is the submit endpoint schema?');
      expect(sentBody.messages).toEqual([]);
    });

    expect(await screen.findByText('API_REQUEST')).toBeInTheDocument();
    expect(screen.getByText('42 ms')).toBeInTheDocument();
    const citations = await screen.findByLabelText('Source citations');
    expect(within(citations).getByText('reporting-gateway-api.yaml')).toBeInTheDocument();
  });

  it('renders friendly refusal card for [INSUFFICIENT_CONTEXT] and excludes refusal turns from history', async () => {
    let chatTurn = 0;
    fetchMock.mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input.toString();
      if (url.endsWith('/api/status')) {
        return new Response(JSON.stringify(MOCK_STATUS), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/api/chat')) {
        chatTurn += 1;
        if (chatTurn === 1) {
          return new Response(
            JSON.stringify({
              answer: '[INSUFFICIENT_CONTEXT]',
              intent: 'PROCESS_GUIDELINE',
              sources: [],
              latencyMs: 18,
            }),
            { status: 200, headers: { 'Content-Type': 'application/json' } },
          );
        }
        return new Response(
          JSON.stringify({
            answer: 'Remediate **Error 104** under Article 4.2.\n\n📎 Source: [core-regulations.md]',
            intent: 'PROCESS_GUIDELINE',
            sources: ['core-regulations.md'],
            latencyMs: 35,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      throw new Error(`Unexpected fetch URL: ${url}`);
    });

    const user = userEvent.setup();
    render(<App />);

    const textarea = screen.getByLabelText('Ask StatIQ');
    await user.type(textarea, 'What is the espresso recipe?{Enter}');

    const refusalCard = await screen.findByTestId('insufficient-context-card');
    expect(refusalCard).toHaveTextContent(/Insufficient evidence in indexed documents/i);
    expect(screen.queryByText('[INSUFFICIENT_CONTEXT]')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Source citations')).not.toBeInTheDocument();

    await user.type(textarea, 'How do I fix Error 104?{Enter}');

    await waitFor(() => {
      const chatCalls = fetchMock.mock.calls.filter(([u]) => String(u).endsWith('/api/chat'));
      expect(chatCalls).toHaveLength(2);
      const secondPayload = JSON.parse(String(chatCalls[1][1]?.body)) as {
        messages: Array<{ role: string; content: string }>;
      };
      // Turn 1 assistant refusal must be filtered out; only the valid user turn remains, mapped strictly to {role, content}
      expect(secondPayload.messages).toEqual([
        { role: 'user', content: 'What is the espresso recipe?' },
      ]);
    });

    const citations = await screen.findByLabelText('Source citations');
    expect(within(citations).getByText('core-regulations.md')).toBeInTheDocument();
  });
});
