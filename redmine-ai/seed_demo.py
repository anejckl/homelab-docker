#!/usr/bin/env python3
"""Seed a fresh Redmine with realistic demo data (projects, users, issues, wiki).

Usage: REDMINE_URL=http://100.99.62.65:3003 REDMINE_API_KEY=... DEMO_PASSWORD=... python3 seed_demo.py
Idempotence: NOT idempotent - run once against a fresh Redmine.
"""
import os
import sys
import requests

BASE = os.environ.get("REDMINE_URL", "http://100.99.62.65:3003").rstrip("/")
KEY = os.environ["REDMINE_API_KEY"]
DEMO_PASSWORD = os.environ["DEMO_PASSWORD"]  # for the demo users it creates
H = {"X-Redmine-API-Key": KEY, "Content-Type": "application/json"}


def api(method, path, payload=None, ok=(200, 201, 204)):
    r = requests.request(method, f"{BASE}{path}", json=payload, headers=H, timeout=30)
    if r.status_code not in ok:
        sys.exit(f"FAILED {method} {path}: {r.status_code} {r.text[:500]}")
    return r.json() if r.text and r.status_code != 204 else {}


# --- lookups -----------------------------------------------------------------
trackers = {t["name"]: t["id"] for t in api("GET", "/trackers.json")["trackers"]}
statuses = {s["name"]: s["id"] for s in api("GET", "/issue_statuses.json")["issue_statuses"]}
prios = {p["name"]: p["id"] for p in api("GET", "/enumerations/issue_priorities.json")["issue_priorities"]}
roles = {r["name"]: r["id"] for r in api("GET", "/roles.json")["roles"]}
print("trackers:", trackers, "\nstatuses:", statuses, "\npriorities:", prios, "\nroles:", roles)

# --- users -------------------------------------------------------------------
USERS = [
    ("jana", "Jana", "Kovac", "jana@example.test"),
    ("marko", "Marko", "Novak", "marko@example.test"),
    ("tina", "Tina", "Zupan", "tina@example.test"),
]
existing_users = {u["login"]: u["id"] for u in api("GET", "/users.json?limit=100")["users"]}
user_ids = {}
for login, first, last, mail in USERS:
    if login in existing_users:
        user_ids[login] = existing_users[login]
        continue
    u = api("POST", "/users.json", {"user": {
        "login": login, "firstname": first, "lastname": last,
        "mail": mail, "password": DEMO_PASSWORD, "must_change_passwd": False}})
    user_ids[login] = u["user"]["id"]
print("users:", user_ids)

# --- projects ----------------------------------------------------------------
PROJECTS = [
    ("website-redesign", "Website Redesign", "Relaunch of the public company website with a new CMS and design system."),
    ("billing-system", "Billing System", "Internal billing and invoicing platform, including the customer-facing portal."),
]
existing_projects = {p["identifier"]: p["id"] for p in api("GET", "/projects.json?limit=100")["projects"]}
proj_ids = {}
for ident, name, desc in PROJECTS:
    if ident in existing_projects:
        proj_ids[ident] = existing_projects[ident]
        continue
    p = api("POST", "/projects.json", {"project": {
        "identifier": ident, "name": name, "description": desc,
        "is_public": False, "enabled_module_names": ["issue_tracking", "wiki", "time_tracking", "news"]}})
    proj_ids[ident] = p["project"]["id"]
# sub-project of billing-system (parent_id must be the NUMERIC id, not the identifier)
if "customer-portal" in existing_projects:
    proj_ids["customer-portal"] = existing_projects["customer-portal"]
elif True:
    p = api("POST", "/projects.json", {"project": {
        "identifier": "customer-portal", "name": "Customer Portal",
        "description": "Self-service portal where customers view and pay invoices. Sub-project of Billing System.",
        "is_public": False, "parent_id": proj_ids["billing-system"],
        "enabled_module_names": ["issue_tracking", "wiki"]}})
    proj_ids["customer-portal"] = p["project"]["id"]
print("projects:", proj_ids)

# --- memberships ---------------------------------------------------------------
MEMBERS = {
    "website-redesign": [("jana", "Manager"), ("marko", "Developer"), ("tina", "Developer")],
    "billing-system": [("marko", "Manager"), ("jana", "Developer"), ("tina", "Reporter")],
    "customer-portal": [("tina", "Manager"), ("marko", "Developer")],
}
for proj, members in MEMBERS.items():
    for login, role in members:
        api("POST", f"/projects/{proj}/memberships.json",
            {"membership": {"user_id": user_ids[login], "role_ids": [roles[role]]}},
            ok=(200, 201, 204, 422))  # 422 = already a member (resume)
print("memberships created")

# --- versions (milestones) ----------------------------------------------------
versions = {}
for proj, vname, due in [
    ("website-redesign", "Launch v1.0", "2026-09-01"),
    ("website-redesign", "Content freeze", "2026-08-01"),
    ("billing-system", "Q3 release", "2026-09-30"),
    ("customer-portal", "Beta", "2026-08-15"),
]:
    existing_v = {v["name"]: v["id"] for v in api("GET", f"/projects/{proj}/versions.json")["versions"]}
    if vname in existing_v:
        versions[(proj, vname)] = existing_v[vname]
        continue
    v = api("POST", f"/projects/{proj}/versions.json",
            {"version": {"name": vname, "due_date": due, "status": "open"}})
    versions[(proj, vname)] = v["version"]["id"]
print("versions:", versions)

# --- issues --------------------------------------------------------------------
# (project, tracker, subject, description, status, priority, assignee, due, version, notes[])
ISSUES = [
    ("website-redesign", "Feature", "Design system component library",
     "Build the shared component library (buttons, forms, cards) in Figma and export tokens.",
     "In Progress", "High", "tina", None, "Launch v1.0",
     ["Figma library started, ~40% of components done.",
      "Design tokens exported to JSON, handed to dev."]),
    ("website-redesign", "Feature", "CMS evaluation and selection",
     "Compare Strapi, Directus and Payload. Criteria: self-hosting, i18n, editorial workflow.",
     "Closed", "High", "jana", "2026-06-15", "Launch v1.0",
     ["Shortlist: Strapi vs Directus.", "Decision: Directus - better i18n and simpler upgrade story."]),
    ("website-redesign", "Bug", "Navigation menu overlaps logo on tablet breakpoints",
     "Between 768px and 1024px the main nav wraps and covers the logo. Repro: resize to 800px.",
     "New", "Normal", "marko", "2026-07-10", "Launch v1.0", []),
    ("website-redesign", "Bug", "Contact form submits twice on double-click",
     "The submit button is not disabled after first click; two enquiries are created.",
     "In Progress", "Urgent", "marko", "2026-07-04", "Launch v1.0",
     ["Confirmed - missing debounce. Fix in progress on branch fix/contact-double-submit."]),
    ("website-redesign", "Support", "Editors need training on the new CMS",
     "Marketing team (5 people) needs a 2h onboarding session for Directus before content freeze.",
     "New", "Low", "jana", "2026-07-25", "Content freeze", []),
    ("website-redesign", "Feature", "Migrate legacy news articles",
     "~300 articles from the old site must be imported with correct dates, authors and images.",
     "New", "Normal", None, "2026-07-28", "Content freeze", []),
    ("website-redesign", "Bug", "Hero images not lazy-loaded, LCP over 4s",
     "Lighthouse shows LCP 4.2s on 4G. Hero images ship as full-size PNGs.",
     "Resolved", "High", "marko", None, "Launch v1.0",
     ["Switched to responsive WebP with loading=lazy below the fold. LCP now 1.9s."]),

    ("billing-system", "Bug", "VAT rounding error on invoices with multiple line items",
     "Invoices with 3+ line items occasionally show a 0.01 EUR discrepancy between line VAT sum and total VAT. Suspected per-line rounding instead of per-invoice.",
     "In Progress", "Urgent", "jana", "2026-07-08", "Q3 release",
     ["Reproduced with invoice #INV-2024-0331.",
      "Root cause confirmed: per-line rounding. Fix: round only at invoice total, keep 4 decimals internally."]),
    ("billing-system", "Feature", "SEPA direct debit export",
     "Generate pain.008 XML for monthly direct debit batches, compatible with our bank.",
     "New", "High", "jana", "2026-08-20", "Q3 release", []),
    ("billing-system", "Bug", "PDF invoice generation times out for customers with 200+ positions",
     "wkhtmltopdf takes >30s and the job times out. Affects 3 large customers every month.",
     "New", "High", None, "2026-07-15", "Q3 release", []),
    ("billing-system", "Support", "Finance asks for 2025 revenue report re-run",
     "Finance needs the yearly revenue report regenerated after the March corrections.",
     "Closed", "Normal", "marko", "2026-06-20", None,
     ["Re-ran the report, sent to finance. Closing."]),
    ("billing-system", "Feature", "Dunning process automation (payment reminders)",
     "Three-stage reminder flow (7/14/30 days overdue) with configurable templates.",
     "New", "Normal", "marko", None, "Q3 release", []),
    ("billing-system", "Bug", "Currency conversion uses stale ECB rates on Mondays",
     "The ECB rate fetch job does not run on weekends and Monday invoices use Friday's cached rate without flagging it.",
     "Feedback", "Normal", "jana", None, "Q3 release",
     ["Is this actually wrong? ECB publishes no weekend rates. Asked finance what behaviour they expect."]),

    ("customer-portal", "Feature", "Customer login via OIDC",
     "Allow customers to sign in with company SSO (OIDC). Fallback to email+password stays.",
     "In Progress", "High", "marko", "2026-08-01", "Beta",
     ["Keycloak test realm set up. Redirect flow works, token refresh still failing."]),
    ("customer-portal", "Feature", "Invoice list with PDF download",
     "Paginated invoice list per customer with status badges and PDF download links.",
     "New", "High", "marko", "2026-08-10", "Beta", []),
    ("customer-portal", "Bug", "Session expires silently, form data lost",
     "After 30 min idle the API returns 401 but the SPA shows no message and drops the payment form input.",
     "New", "Normal", None, None, "Beta", []),
    ("customer-portal", "Support", "Pilot customer list for beta",
     "Sales to provide 5 pilot customers for the beta phase. Blocked on account manager input.",
     "New", "Low", "tina", "2026-07-20", "Beta", []),
]

existing_subjects = set()
for proj in ("website-redesign", "billing-system", "customer-portal"):
    for i in api("GET", f"/issues.json?project_id={proj}&status_id=*&limit=100")["issues"]:
        existing_subjects.add(i["subject"])

created = []
for proj, tracker, subject, desc, status, prio, assignee, due, vname, notes in ISSUES:
    if subject in existing_subjects:
        continue
    payload = {"issue": {
        "project_id": proj, "tracker_id": trackers[tracker], "subject": subject,
        "description": desc, "status_id": statuses[status], "priority_id": prios[prio],
        "start_date": "2026-06-01"}}
    if assignee:
        payload["issue"]["assigned_to_id"] = user_ids[assignee]
    if due:
        payload["issue"]["due_date"] = due
    if vname:
        payload["issue"]["fixed_version_id"] = versions[(proj, vname)]
    iss = api("POST", "/issues.json", payload)
    iid = iss["issue"]["id"]
    created.append((iid, proj, subject, status))
    # status can only be set on update in some configs; enforce it + add notes
    api("PUT", f"/issues/{iid}.json", {"issue": {"status_id": statuses[status]}})
    for note in notes:
        api("PUT", f"/issues/{iid}.json", {"issue": {"notes": note}})
print(f"issues created: {len(created)}")

# --- wiki pages ------------------------------------------------------------------
WIKI = {
    "website-redesign": [
        ("Wiki", "h1. Website Redesign\n\nRelaunch of the public site.\n\n* [[Deployment]] - how staging/production deploys work\n* [[Content_Guidelines]] - tone of voice, image rules\n* [[Meeting_Notes]] - weekly sync notes"),
        ("Deployment", "h1. Deployment\n\nStaging deploys automatically from branch @develop@ via CI. Production deploys are manual: tag a release @v*@ and approve the pipeline. Rollback = re-deploy previous tag. Directus schema migrations run in the pipeline before the app starts."),
        ("Content_Guidelines", "h1. Content Guidelines\n\nTone: professional but plain - no marketing fluff. Images: WebP only, max 300 KB, alt text mandatory. Every page needs a meta description under 155 characters."),
        ("Meeting_Notes", "h1. Meeting Notes\n\nh2. 2026-07-01\n\n* LCP fix verified on staging (1.9s)\n* Directus chosen as CMS - see closed evaluation ticket\n* Risk: content migration effort underestimated, needs an owner"),
    ],
    "billing-system": [
        ("Wiki", "h1. Billing System\n\nInternal invoicing platform.\n\n* [[Architecture]] - services and data flow\n* [[VAT_Rules]] - tax handling reference\n* [[Runbook]] - on-call procedures"),
        ("Architecture", "h1. Architecture\n\nThree services: @billing-core@ (Rails, invoice domain), @billing-pdf@ (PDF rendering worker), @billing-portal-api@ (customer portal backend). Postgres is the single source of truth; Redis only for job queues. ECB exchange rates are fetched daily at 16:05 CET."),
        ("VAT_Rules", "h1. VAT Rules\n\nVAT is computed per invoice total, not per line (see the rounding bug ticket). Reduced rate 9.5% applies to product category B. Reverse charge for EU B2B customers with a valid VAT ID - validated against VIES weekly."),
        ("Runbook", "h1. Runbook\n\nh2. PDF worker stuck\n\nCheck the @billing-pdf@ queue depth in Grafana. Restart the worker; jobs are idempotent.\n\nh2. ECB rate fetch failed\n\nRe-run the @rates:fetch@ task manually before 17:00 CET, otherwise Monday invoices use stale rates."),
    ],
    "customer-portal": [
        ("Wiki", "h1. Customer Portal\n\nSelf-service portal for invoices.\n\n* [[Beta_Plan]] - beta scope and pilot customers"),
        ("Beta_Plan", "h1. Beta Plan\n\nBeta (due 2026-08-15) scope: OIDC login, invoice list with PDF download, payment status. Out of scope: online payment, multi-user accounts. 5 pilot customers to be named by sales."),
    ],
}
wiki_count = 0
for proj, pages in WIKI.items():
    for title, text in pages:
        api("PUT", f"/projects/{proj}/wiki/{title}.json", {"wiki_page": {"text": text}})
        wiki_count += 1
print(f"wiki pages created: {wiki_count}")

# --- ground truth summary ----------------------------------------------------------
print("\n=== GROUND TRUTH ===")
for ident, name, _ in PROJECTS + [("customer-portal", "Customer Portal", "")]:
    open_i = api("GET", f"/issues.json?project_id={ident}&status_id=open&limit=1")["total_count"]
    all_i = api("GET", f"/issues.json?project_id={ident}&status_id=*&limit=1")["total_count"]
    print(f"{name}: {all_i} issues total, {open_i} open")
for iid, proj, subject, status in created:
    print(f"  #{iid} [{proj}] {status}: {subject}")
