# Patient profile (PAT-01 / S2-26)

`/api/patients/me/profile/` uses the [Django session](auth.md) of the signed-in
Patient. The server selects the owner from the session. Query parameters cannot
select a different account. Send JSON and the current `X-CSRFToken` on writes.

| Method | Behavior | Success |
| --- | --- | --- |
| GET | Read the profile. Before the first save, return the account name, null birth date and age, and empty strings for other fields. No row is created. | 200 |
| PATCH | Save one or more fields. Create the linked row on first save. Omitted fields remain unchanged. | 200 |
| PUT | Same partial-save behavior as PATCH, following the doctor profile API. | 200 |

## Fields

| Key | Rules |
| --- | --- |
| `full_name` | Trimmed string, 1–150 characters when supplied. Stored on `User` (D-015). Legacy accounts can initially have `""`. |
| `date_of_birth` | ISO date (`YYYY-MM-DD`), today or earlier. Send `null` to clear. |
| `age` | Read-only completed years on the server's local date, or `null` without a birth date. |
| `gender` | `female`, `male`, `other`, `undisclosed`, or `""` to clear. |
| `phone` | Trimmed string up to 30 characters, 7–15 digits, optional leading `+`, spaces, hyphens and parentheses; end with a digit. `""` clears it. No carrier or ownership verification. |
| `city` | Trimmed string up to 80 characters. `""` clears it. |

Example first PATCH:

```json
{
  "full_name": "Pat Example",
  "date_of_birth": "2000-04-18",
  "gender": "undisclosed",
  "phone": "+1 202-555-0147",
  "city": "Lahore"
}
```

Example response for all three methods (as of 2026-12-21):

```json
{
  "patient": {
    "full_name": "Pat Example",
    "date_of_birth": "2000-04-18",
    "age": 26,
    "gender": "undisclosed",
    "phone": "+1 202-555-0147",
    "city": "Lahore"
  }
}
```

A later `PATCH` with `{"city":"Multan"}` returns the full profile with the new city.
Use `GET /api/auth/me/` for the account email. Profile writes reject email, IDs,
role, permissions, password, verification flags and all other unlisted keys.

## Errors

Validation failures reject the entire write. For example, `{"age":26}` returns
`400`:

```json
{
  "code": "validation_error",
  "message": "This field cannot be edited.",
  "fields": {"age": ["This field cannot be edited."]}
}
```

An empty object produces `fields.non_field_errors`. Session and permission errors
return `code` and `message`: `401 not_authenticated` for missing or expired
sessions, `403 forbidden` for other roles or failed CSRF checks, and
`403 password_change_required` when the existing first-login gate applies.
Malformed JSON (`400`) and unsupported methods such as POST or DELETE (`405`)
use DRF's `detail` response.
