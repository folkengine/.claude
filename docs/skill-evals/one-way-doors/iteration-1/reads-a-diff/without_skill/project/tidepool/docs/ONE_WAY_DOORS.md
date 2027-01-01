# One-way doors

| ID | Action | Class | Undo | Gate today | Who decides |
|---|---|---|---|---|---|
| W-1 | `make publish` | One-way | None; yank only hides it | prose only | Maintainer |
| W-2 | `scripts/newsletter.py` mails 60,000 people | One-way | None | dry run by default, `scripts/newsletter.py:4` | Editor |
| W-3 | `scripts/db_reset.sh` drops the schema | One-way | None without a backup | deny rule on `make db-reset` only | Maintainer |
| W-4 | `scripts/refund.py` | Costly | Charge the customer again, with consent | none | Shop owner |
