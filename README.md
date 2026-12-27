# CT State registration tool — GitHub Actions (US runner)

Repo is public ONLY because private Actions is billing-blocked on this account; applicant data lives solely in encrypted Secrets and register artifacts are uploaded AES-256 encrypted. Runs Playwright/Chromium on `ubuntu-latest` (GitHub-hosted,
usually US) to reach the CT State portal from a US IP.

## Workflows
- **probe-us-ip-ctstate** (`workflow_dispatch`): measures exit IP
  (api.ipify.org + geo), opens the CT State login page, records HTTP
  status/title, screenshots → artifact `probe-artifacts`.
- **register-ctstate** (`workflow_dispatch`): runs `scripts/register.py`.
  Applicant data comes ONLY from the `APPLICANT_JSON` Actions Secret.
  Never commit applicant data, never pass it as workflow input.

## APPLICANT_JSON secret format
```json
{
  "first_name": "...", "middle_name": "...", "last_name": "...",
  "gender": "Male", "dob": "MM/DD/YYYY",
  "email": "name@example.com", "password": "...",
  "phone": "000-000-0000",
  "street": "...", "city": "...", "state": "TX", "zip": "00000",
  "hs_grad_date": "06/01/YYYY", "hs_start": "September YYYY"
}
```
Set it: repo → Settings → Secrets and variables → Actions →
New repository secret → name `APPLICANT_JSON`.

## Defaults baked into register.py
Campus Capital · Engineering and Technology · New, 1st time at any
college · start 1/21/2027 Full Semester · Personal Enrichment ·
U.S. Citizen · **SSN never entered** (Social Security Election Form =
decline) · HS Diploma · Out Of State school · residency "do not live
in CT" · Disability No · discipline No · F-1 No · SMS Do Not Allow ·
Self Attestation Yes. Submits main application + both supplemental
forms (Non-Degree Information Request, Social Security Election Form).
One persistent browser profile per applicant (`profiles/<slug>/`).

## Run
Actions tab → choose workflow → Run workflow. Download artifacts
(screenshots + log) from the finished run to verify.
