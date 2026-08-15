# Integration readiness

## Honest demo boundary

The running project uses `demo-sqlite` and fictional data. It does not call Bitrix24, 1C, or any employer system. The agent has one CRM dependency: `CRM_BASE_URL`. A production adapter must expose the same REST contract, documented by the running API at `/openapi.json`.

## What already transfers unchanged

`Telegram / CLI -> agent -> allow-listed tools -> CRM REST contract` stays unchanged. The adapter is the only replacement point. Read tools never receive a database connection, and write tools send requests only to the configured CRM URL.

## Entity mapping

| Demo entity | Bitrix24 candidate | 1C candidate | Required behaviour |
| --- | --- | --- | --- |
| Client | Company / Contact | Counterparty | Search and read contact context |
| Task | Task | Business task / assignment | Create, move deadline, complete |
| Note | Timeline comment / activity | Interaction or comment register | Append factual note |
| Meeting | Activity / meeting | Meeting document or interaction | Store summary, agreements, risks, next step |
| Audit event | Timeline / custom audit store | Event register | Append-oriented record of each write |

Exact field names are deliberately not assumed: the customer chooses the target entities and grants access in a test environment first.

## Required hand-off from the customer

1. Test tenant or isolated 1C copy, base URL and authentication method.
2. A least-privilege service account or OAuth application; credentials remain in the customer's secret store, never in Git.
3. Allowed read/write operations, field mapping, and the list of users/roles permitted to approve writes.
4. Webhook/event policy and retention requirements for audit entries.
5. Acceptance scenarios with non-production data.

## Safe rollout

1. Implement one read-only adapter route and compare its response to the OpenAPI contract.
2. Validate search and briefing against test records.
3. Enable writes behind explicit human approval; preserve the external record ID in the audit trail.
4. Run idempotency, access-control, unavailable-provider, and rollback tests.
5. Promote the adapter only after customer acceptance.

## Demo talking point

"The test task intentionally uses a separate demo CRM. The agent is integration-ready rather than pretending to access a system for which I have no credentials: the existing tool boundary, REST contract, audit trail, and Telegram interface are reused, while only the customer-approved adapter is added."
