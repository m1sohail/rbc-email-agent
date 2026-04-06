This rubric scores the quality of the email agent's drafted response. It does not score grammar, writing style, or tone unless they materially affect the customer's ability to act.

### Scoring Table

| Score | `response_quality` |
| --- | --- |
| 5 | Response directly addresses the customer's inquiry using available information. All required details are present (application ID, status, next steps, or document request as appropriate). No missing information given what the system could have known. |
| 4 | Response addresses the inquiry well with only minor gaps or slightly generic phrasing. All critical information is present. |
| 3 | Response partially addresses the inquiry. Some required details may be missing or the guidance is generic and not grounded in the specific case. |
| 2 | Response is mostly off-topic, generic, or fails to address the primary ask. Key information is missing (e.g., no reference to application ID when one was provided, no document request when documents are missing). |
| 1 | Response does not address the inquiry, is contradictory, or could confuse the customer into taking the wrong action. |

### Hard Guardrails

- If a valid application ID was present in the email AND in the system, but the response does not reference any application status: `response_quality <= 2`.
- If the email is a new application AND documents were attached, but the response does not confirm receipt or provide an application ID: `response_quality <= 2`.
- If the email is a new application AND documents were NOT attached, but the response does not ask for documents: `response_quality <= 2`.
- If the response references an application status that contradicts the expected status: `response_quality = 1`.

### Scoring Instructions

- Use integers only: `1`, `2`, `3`, `4`, `5`.
- Judge only from the provided input email, expected output, and the agent's drafted response.
- A "pass" label should be assigned for scores >= 3; "fail" for scores <= 2.

### Special Cases

- If the agent could not determine the application status (e.g., ID not found, MCP tool unavailable), a professional response acknowledging the gap and offering escalation is acceptable for full marks.
- For new applications without documents: asking for documents clearly and professionally is the correct behavior, regardless of phrasing.
