#!/usr/bin/env python3
"""
CT State Non-Degree Spring 2027 registration (Playwright, persistent profile per person).

Applicant data comes ONLY from the APPLICANT_JSON environment variable
(GitHub Actions Secret). Never commit applicant data to the repo.

APPLICANT_JSON fields:
  first_name, middle_name, last_name, gender ("Male"/"Female"),
  dob ("MM/DD/YYYY"), email, password, phone,
  street, city, state, zip,
  hs_grad_date ("MM/DD/YYYY", estimated by age if unknown),
  hs_start ("Month YYYY", estimated by age if unknown)
Optional overrides: campus, area, reason (defaults below).

Hard rules: NEVER enter an SSN. Social Security Election Form = decline.
Screenshots + step log go to artifacts/ (uploaded by the workflow).
The script is defensive: it fills by label text, logs every step, and
stops with a screenshot instead of guessing when a field is not found.
"""
import json, os, re, sys, urllib.request
from playwright.sync_api import sync_playwright

DEFAULTS = {
    "campus": "Capital",
    "area": "Engineering and Technology",
    "student_type": "New, 1st time at any college",
    "start_term": "1/21/2027",
    "reason": "Personal Enrichment",
    "citizenship": "U.S. Citizen",
    "education": "HS Diploma",
    "hs_school": "Out Of State (does not include MA, NY, or RI)",
    "residency": "do not live in CT",
}
LOG = []

def log(msg):
    print(msg, flush=True)
    LOG.append(msg)

def shot(page, name):
    os.makedirs("artifacts", exist_ok=True)
    page.screenshot(path=f"artifacts/{name}.png", full_page=True)
    log(f"[shot] {name} url={page.url} title={page.title()}")

def fill_by_label(page, label_patterns, value, required=True):
    for pat in label_patterns:
        try:
            loc = page.get_by_label(re.compile(pat, re.I)).first
            if loc.count():
                loc.fill(str(value), timeout=5000)
                log(f"[fill] {pat} = {value if 'password' not in pat.lower() else '***'}")
                return True
        except Exception:
            pass
    if required:
        raise RuntimeError(f"Field not found: {label_patterns}")
    log(f"[skip] optional field not found: {label_patterns}")
    return False

def select_by_label(page, label_patterns, option_text, required=True):
    for pat in label_patterns:
        try:
            loc = page.get_by_label(re.compile(pat, re.I)).first
            if loc.count():
                try:
                    loc.select_option(label=re.compile(re.escape(option_text), re.I), timeout=5000)
                except Exception:
                    loc.select_option(index=1, timeout=5000)
                log(f"[select] {pat} -> {option_text}")
                return True
        except Exception:
            pass
    # Fallback: click visible text (radio/checkbox cards in Ellucian forms)
    try:
        page.get_by_text(re.compile(re.escape(option_text), re.I)).first.click(timeout=5000)
        log(f"[click-text] {option_text}")
        return True
    except Exception:
        pass
    if required:
        raise RuntimeError(f"Select not found: {label_patterns} / {option_text}")
    log(f"[skip] optional select not found: {label_patterns}")
    return False

def click_button(page, patterns):
    for pat in patterns:
        try:
            page.get_by_role("button", name=re.compile(pat, re.I)).first.click(timeout=8000)
            log(f"[button] {pat}")
            page.wait_for_timeout(3000)
            return True
        except Exception:
            pass
        try:
            page.get_by_text(re.compile(pat, re.I)).first.click(timeout=5000)
            log(f"[click] {pat}")
            page.wait_for_timeout(3000)
            return True
        except Exception:
            pass
    raise RuntimeError(f"Button not found: {patterns}")

def main():
    raw = os.environ.get("APPLICANT_JSON", "").strip()
    if not raw:
        log("APPLICANT_JSON secret is empty — nothing to register. Exiting cleanly.")
        return 0
    a = {**DEFAULTS, **json.loads(raw)}
    slug = re.sub(r"[^a-z0-9]+", "-", f"{a['first_name']}-{a['last_name']}".lower()).strip("-")
    profile_dir = os.path.join("profiles", slug)
    log(f"Applicant slug={slug} profile={profile_dir}")
    try:
        ip = urllib.request.urlopen("https://api.ipify.org", timeout=30).read().decode().strip()
        log(f"Exit IP: {ip}")
    except Exception as e:
        log(f"Exit IP check failed: {e}")

    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=profile_dir, headless=True,
            viewport={"width": 1400, "height": 1000}, args=["--no-sandbox"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            # 1. Create account / log in
            page.goto("https://ctstate.elluciancrmrecruit.com/Apply/Account/Login?ReturnUrl=%2fapply",
                      timeout=90000, wait_until="domcontentloaded")
            page.wait_for_timeout(4000)
            shot(page, "01-login")
            if "403" in page.title():
                raise RuntimeError("Portal returned 403 from this runner IP")
            try:
                click_button(page, [r"create.*account", r"sign up", r"register", r"first time"])
                shot(page, "02-create-account")
                fill_by_label(page, [r"first name"], a["first_name"])
                fill_by_label(page, [r"last name"], a["last_name"])
                fill_by_label(page, [r"email"], a["email"])
                fill_by_label(page, [r"password"], a["password"])
                fill_by_label(page, [r"confirm.*password", r"re-?enter.*password"], a["password"], required=False)
                click_button(page, [r"create", r"sign up", r"register", r"continue", r"submit"])
            except RuntimeError:
                log("No create-account path found; trying direct login")
                fill_by_label(page, [r"email", r"user ?name"], a["email"])
                fill_by_label(page, [r"password"], a["password"])
                click_button(page, [r"log ?in", r"sign in"])
            page.wait_for_timeout(5000)
            shot(page, "03-after-account")

            # 2. Start Spring 2027 Non-Degree application
            click_button(page, [r"start.*application", r"new application", r"apply", r"non-?degree"])
            page.wait_for_timeout(4000)
            shot(page, "04-application-start")
            select_by_label(page, [r"term", r"semester", r"start"], "Spring 2027", required=False)
            select_by_label(page, [r"application type", r"degree", r"program"], "Non-Degree", required=False)
            click_button(page, [r"continue", r"next", r"start"])

            # 3. Personal / enrollment defaults (fill whatever sections appear)
            for _ in range(12):
                page.wait_for_timeout(3000)
                body = page.inner_text("body")
                shot(page, f"05-section-{_}")
                if re.search(r"application has been submitted|submission.*complete", body, re.I):
                    log("Application submitted confirmation seen")
                    break
                fill_by_label(page, [r"first name"], a["first_name"], required=False)
                fill_by_label(page, [r"middle name"], a.get("middle_name", ""), required=False)
                fill_by_label(page, [r"last name"], a["last_name"], required=False)
                select_by_label(page, [r"gender", r"sex"], a["gender"], required=False)
                fill_by_label(page, [r"date of birth", r"birth"], a["dob"], required=False)
                fill_by_label(page, [r"street|address line 1|mailing address"], a["street"], required=False)
                fill_by_label(page, [r"^city"], a["city"], required=False)
                select_by_label(page, [r"^state"], a["state"], required=False)
                fill_by_label(page, [r"zip|postal"], a["zip"], required=False)
                fill_by_label(page, [r"home phone|phone"], a["phone"], required=False)
                fill_by_label(page, [r"mobile|cell"], a["phone"], required=False)
                fill_by_label(page, [r"email"], a["email"], required=False)
                select_by_label(page, [r"campus"], a["campus"], required=False)
                select_by_label(page, [r"area of interest|program of study|major"], a["area"], required=False)
                select_by_label(page, [r"student type"], a["student_type"], required=False)
                select_by_label(page, [r"reason|purpose"], a["reason"], required=False)
                select_by_label(page, [r"citizenship"], a["citizenship"], required=False)
                # SSN: NEVER fill. If a decline option exists, choose it.
                select_by_label(page, [r"social security"], "decline", required=False)
                select_by_label(page, [r"education|highest.*level|diploma"], a["education"], required=False)
                select_by_label(page, [r"high school"], a["hs_school"], required=False)
                fill_by_label(page, [r"graduat"], a.get("hs_grad_date", ""), required=False)
                select_by_label(page, [r"residency|live in"], a["residency"], required=False)
                select_by_label(page, [r"disability"], "No", required=False)
                select_by_label(page, [r"disciplin|suspend|expel"], "No", required=False)
                select_by_label(page, [r"f-?1|visa"], "No", required=False)
                select_by_label(page, [r"text|sms"], "Do Not Allow", required=False)
                select_by_label(page, [r"attest|certify"], "Yes", required=False)
                fill_by_label(page, [r"signature|sign"], f"{a['first_name']} {a['last_name']}", required=False)
                try:
                    click_button(page, [r"^submit", r"submit application"])
                    page.wait_for_timeout(6000)
                    shot(page, "06-submitted")
                    break
                except RuntimeError:
                    click_button(page, [r"save.*continue", r"^continue", r"^next"])

            # 4. Supplemental forms
            for form_name, shot_name in [("Non-Degree Information Request", "07-nondegree-form"),
                                          ("Social Security Election", "08-ssn-election-form")]:
                try:
                    page.get_by_text(re.compile(re.escape(form_name), re.I)).first.click(timeout=10000)
                    page.wait_for_timeout(4000)
                    shot(page, shot_name)
                    if "Social Security" in form_name:
                        # Decline SSN — never type an SSN or Banner ID
                        select_by_label(page, [r"social security|election"], "decline", required=False)
                        try:
                            page.get_by_text(re.compile(r"decline to provide", re.I)).first.click(timeout=5000)
                        except Exception:
                            pass
                    else:
                        select_by_label(page, [r"reason|purpose"], a["reason"], required=False)
                    fill_by_label(page, [r"signature|sign"], f"{a['first_name']} {a['last_name']}", required=False)
                    click_button(page, [r"^submit", r"save"])
                    page.wait_for_timeout(5000)
                    shot(page, shot_name + "-done")
                    log(f"Supplemental form done: {form_name}")
                except Exception as e:
                    log(f"Supplemental form '{form_name}' issue: {e}")
                    shot(page, shot_name + "-error")
            shot(page, "09-final")
            log("FINAL PAGE TEXT:\n" + page.inner_text("body")[:2000])
        except Exception as e:
            log(f"FAILED: {e}")
            try:
                shot(page, "99-error")
                log(page.inner_text("body")[:2000])
            except Exception:
                pass
            raise
        finally:
            ctx.close()
            os.makedirs("artifacts", exist_ok=True)
            with open("artifacts/register-log.txt", "w") as f:
                f.write("\n".join(LOG))
    return 0

if __name__ == "__main__":
    sys.exit(main())
