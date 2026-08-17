# Customer evidence (≥1 real person)

Devpost requires **one named customer** with contact details and proof they used the product.

## Minimum fields to collect

| Field | Example | Source |
|-------|---------|--------|
| Full name | Jane Doe | Signup `users.name` |
| Email | jane@example.com | Signup `users.email` |
| Phone | +1 555-0100 | Ask directly (not stored in app today) |
| Testimonial | One sentence | Email reply, DM, or feedback form |

## Fastest path

1. Recruit one finance-curious friend (not a founder alias account).
2. Send them the **public** URL: `https://YOUR-WEB-URL/v3/onboarding`
3. Walk through:
   - Sign up → role → portfolio name
   - Upload CSV (10–15 symbols) or skip broker link for speed
   - Wait for first evaluation on dashboard
4. Ask for one sentence of feedback by email or text.
5. Record their phone number in this file for submission (do not commit PII to git).

## Evidence to capture

- [ ] Screenshot: signup confirmation or dashboard with their portfolio name
- [ ] Screenshot or API: completed snapshot (`portfolio_snapshots.status = done`)
- [ ] Screenshot: position with AI bias/headline from their eval
- [ ] Copy of testimonial (email/DM)
- [ ] Contact row filled below (keep a redacted copy for public repo if needed)

## Customer record (fill in — do not commit real PII)

```
Name:
Email:
Phone:
Signup date:
Portfolio name:
Eval completed (Y/N):
Testimonial:
Evidence files: docs/hackathon-submission/evidence/customer-*.png
```

Store screenshots under `docs/hackathon-submission/evidence/` (add `customer-*.png` to `.gitignore` if they contain PII).

## Optional: admin feedback entry

After eval, add testimonial via admin API (admin session required):

```bash
curl -X POST "$API_URL/admin/feedback" \
  -H "Cookie: session=..." \
  -H "Content-Type: application/json" \
  -d '{"author_name":"Jane D.","content":"The overnight brief saved me an hour of scrolling headlines."}'
```

Visible on `/v3/admin/evidence`.
