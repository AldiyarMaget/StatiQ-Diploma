import type { UserMode } from '../types/chat';

export interface QuickPrompt {
  id: string;
  label: string;
  prompt: string;
  tag: string;
}

export interface CorpusDocumentInfo {
  fileName: string;
  docType: string;
  description: string;
}

export const CORPUS_DOCUMENTS: CorpusDocumentInfo[] = [
  {
    fileName: 'core-regulations.md',
    docType: 'REGULATION',
    description: 'Package lifecycle states, Draft 010, Error 104, and Article 4.2 rules',
  },
  {
    fileName: 'ROLES.md',
    docType: 'RBAC MATRIX',
    description: 'Enterprise roles, endpoint access control, and separation of duties',
  },
  {
    fileName: 'reporting-gateway-api.yaml',
    docType: 'OPENAPI 3.0',
    description: 'Submission, status, resubmission, and indicator catalog endpoints',
  },
  {
    fileName: 'enterprise-api-spec.json',
    docType: 'OPENAPI 3.0',
    description: 'Organization registry profiles, reporting periods, and audit logs',
  },
];

export const QUICK_PROMPTS_BY_MODE: Record<UserMode, QuickPrompt[]> = {
  user: [
    {
      id: 'user-error-104',
      label: 'Resolve Error 104 & lifecycle diagram',
      prompt:
        'What are the steps to submit a reporting package from Draft 010, and how do I resolve Error 104? Include a workflow diagram.',
      tag: 'Lifecycle',
    },
    {
      id: 'user-roles-matrix',
      label: 'Operational vs Auditor roles',
      prompt:
        'Which roles are defined in ROLES.md and what are the operational differences between OPERATIONAL_USER and AUDITOR?',
      tag: 'RBAC',
    },
    {
      id: 'user-article-42',
      label: 'Article 4.2 balance indicator rules',
      prompt:
        'What balance indicator formatting, decimal precision, and ISO-4217 currency rules are required under Article 4.2?',
      tag: 'Methodology',
    },
    {
      id: 'user-dry-run',
      label: 'Pre-flight dry-run validation checks',
      prompt:
        'What does the pre-flight dry-run validation check before submitting an annual balance package?',
      tag: 'Procedure',
    },
  ],
  analyst: [
    {
      id: 'analyst-submit-endpoint',
      label: 'POST /api/v1/packages/submit schema',
      prompt:
        'What headers, JSON request body schema, and response codes are defined for POST /api/v1/packages/submit?',
      tag: 'OpenAPI',
    },
    {
      id: 'analyst-status-endpoint',
      label: 'Package status contract & 404 schema',
      prompt:
        'Show the endpoint signature, path parameters, and response JSON schema for GET /api/v1/packages/{packageId}/status.',
      tag: 'OpenAPI',
    },
    {
      id: 'analyst-rbac-endpoints',
      label: 'RBAC endpoint authorization matrix',
      prompt:
        'Compare INTEGRATION_ANALYST and REGISTRY_ADMIN permissions across /api/v1/packages/submit, /api/v1/registries/*, and /api/v1/audit/*.',
      tag: 'RBAC Matrix',
    },
    {
      id: 'analyst-resubmit-104',
      label: 'Error 104 resubmission contract',
      prompt:
        'Which endpoint handles Error 104 package resubmission, what status codes does it return (202 vs 409), and what payload schema is expected?',
      tag: 'Integration',
    },
  ],
};
