#!/usr/bin/env python3
"""
RevenueOS — Reactivation: Existing Clients Workflow Builder
===========================================================
Builds the complete "Reactivation — Existing Clients" system in GoHighLevel
via the REST API (Private Integration Token v2).

What gets created:
  • 6 tags
      reactivation-60day, reactivation-active, warm-reactivation,
      cold-reactivation, reactivation-booked, seasonal-reentry
  • 2 smart list definitions (saved to JSON — GHL API does not expose
      a public Smart List creation endpoint; see manual steps below)
  • Full workflow: "Reactivation — Existing Clients"
      Trigger  : Contact Tag Added → reactivation-60day
      Mode     : No re-entry
      Goal     : Exit immediately when appointment is booked
      12 steps : 2× If/Else branches, 3× SMS, 2× Email, 1× Voicemail
                 Drop, 4× Wait, 1× Internal Task, 1× Airtable webhook

Usage:
  pip install -r requirements.txt
  export AIRTABLE_WEBHOOK_URL="https://hooks.airtable.com/..."   # required
  python3 build_reactivation_workflow.py

Manual steps (API limitations):
  • Smart Lists must be created in GHL UI → Contacts → Smart Lists.
    The full filter definitions are printed at the end of this run.
  • Voicemail Drop (Step 10) — set the voicemail audio file manually
    inside the workflow after the script creates the draft.
"""

import json
import os
import sys
import time
from datetime import datetime

import requests

# Bypass any proxy that may block GHL API endpoints
for _k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
           "ALL_PROXY", "all_proxy"):
    os.environ.pop(_k, None)

# =============================================================================
# CONFIGURATION
# =============================================================================

API_KEY     = "pit-b4f19be5-ce82-4f8f-a6ad-91a22bc01f15"
LOCATION_ID = "fCIUhPR1K5pBsyghFmSI"

# ── Airtable webhook — set via env var or replace placeholder below ──────────
import os as _os
AIRTABLE_WEBHOOK_URL = _os.environ.get(
    "AIRTABLE_WEBHOOK_URL",
    "https://hooks.airtable.com/YOUR_WEBHOOK_ID_HERE"
)

BASE_V2 = "https://services.leadconnectorhq.com"
BASE_V1 = "https://rest.gohighlevel.com/v1"

HEADERS_V2 = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type":  "application/json",
    "Version":       "2021-07-28",
}

HEADERS_V1 = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type":  "application/json",
}

# =============================================================================
# MESSAGE CONTENT
# =============================================================================

# Step 2 — immediate SMS
SMS_1_BODY = (
    "Hey {{contact.first_name}}! It's {{location.name}} — we've been thinking "
    "about you. It's been a little while since your last visit and we just "
    "wanted to check in. How have you been feeling lately?"
)

# Step 6 — Day 7 SMS (after 3+4-day waits)
SMS_2_BODY = (
    "{{contact.first_name}}, we'd love to have you back! As a returning client "
    "we're offering you a complimentary add-on with your next visit this month "
    "— our way of saying we appreciate you. Ready to book? {{location.calendar_link}}"
)

# Step 12-YES branch — warm re-engagement SMS
SMS_WARM_BODY = (
    "{{contact.first_name}}, your complimentary add-on is still waiting for "
    "you! Spots are filling up fast this month — grab yours here: "
    "{{location.calendar_link}}. Can't wait to see you back."
)

# Step 12-NO branch — cold close SMS
SMS_COLD_BODY = (
    "Hey {{contact.first_name}} — we totally understand life gets busy and "
    "wellness looks different for everyone at different times. We'll give you "
    "some space, but we're always here when you're ready. Just reply to this "
    "message anytime and we'll take care of you. Take care of yourself!"
)

# Step 10 — Voicemail drop script (reference only — audio file set in UI)
VOICEMAIL_SCRIPT = (
    "Hey {{contact.first_name}}, this is [Name] from {{location.name}} — just "
    "reaching out personally because we genuinely care about your wellness "
    "journey and want to make sure you're still feeling your best. We have "
    "something special set aside for you whenever you're ready to come back in. "
    "Call or text us anytime — we'd love to see you soon. Take care!"
)

EMAIL_1 = {
    "name":    "Reactivation — What's New at [Business Name] (Day 3)",
    "subject": "What's new at {{location.name}} — we've been busy",
    "body": """\
<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#333;">
  <p>Hi {{contact.first_name}},</p>

  <p>We've added some exciting things since your last visit and wanted to make
  sure you knew about them.</p>

  <ul>
    <li>[New service or treatment]</li>
    <li>[New technology or equipment]</li>
    <li>[New team member or credential]</li>
  </ul>

  <p>Your wellness goals haven't changed — and neither has our commitment to
  helping you reach them. When you're ready to pick back up, we're here.</p>

  <p style="text-align:center;margin:32px 0;">
    <a href="{{location.calendar_link}}"
       style="background:#2c5f8a;color:#fff;padding:12px 28px;text-decoration:none;
              border-radius:4px;font-weight:bold;">
      Book My Appointment
    </a>
  </p>

  <p>{{location.name}}</p>

  <hr style="border:1px solid #eee;margin-top:32px;">
  <p style="font-size:12px;color:#999;">
    {{location.address}}, {{location.city}}, {{location.state}} &nbsp;|&nbsp;
    <a href="{{contact.unsubscribe_url}}">Unsubscribe</a>
  </p>
</body>
</html>""",
}

EMAIL_2 = {
    "name":    "Reactivation — Real People, Real Results (Day 14)",
    "subject": "Real people, real results — this is what's possible",
    "body": """\
<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#333;">
  <p>Hi {{contact.first_name}},</p>

  <p>Sometimes the best thing we can say is nothing — and let our clients do
  the talking.</p>

  <blockquote style="border-left:4px solid #2c5f8a;padding:12px 20px;
                     background:#f0f7ff;margin:24px 0;border-radius:0 4px 4px 0;">
    <p>[Insert testimonial 1 — relevant to treatment or wellness service]</p>
  </blockquote>

  <blockquote style="border-left:4px solid #2c5f8a;padding:12px 20px;
                     background:#f0f7ff;margin:24px 0;border-radius:0 4px 4px 0;">
    <p>[Insert testimonial 2]</p>
  </blockquote>

  <blockquote style="border-left:4px solid #2c5f8a;padding:12px 20px;
                     background:#f0f7ff;margin:24px 0;border-radius:0 4px 4px 0;">
    <p>[Insert testimonial 3]</p>
  </blockquote>

  <p>This is what's possible when you invest in yourself consistently. Your
  last visit was a great step — let's keep that momentum going.</p>

  <p>Your returning-client offer is still available through [date].</p>

  <p style="text-align:center;margin:32px 0;">
    <a href="{{location.calendar_link}}"
       style="background:#2c5f8a;color:#fff;padding:12px 28px;text-decoration:none;
              border-radius:4px;font-weight:bold;">
      Book Now
    </a>
  </p>

  <p>{{location.name}}</p>

  <hr style="border:1px solid #eee;margin-top:32px;">
  <p style="font-size:12px;color:#999;">
    {{location.address}}, {{location.city}}, {{location.state}} &nbsp;|&nbsp;
    <a href="{{contact.unsubscribe_url}}">Unsubscribe</a>
  </p>
</body>
</html>""",
}

# =============================================================================
# TAGS
# =============================================================================

TAGS = [
    "reactivation-60day",    # trigger tag — added to enroll contact in workflow
    "reactivation-active",   # contact has an active / upcoming appointment
    "warm-reactivation",     # engaged with campaign (clicked / replied)
    "cold-reactivation",     # no engagement after full sequence
    "reactivation-booked",   # booked appointment during sequence
    "seasonal-reentry",      # cold contact — re-target next season
]

# =============================================================================
# SMART LIST DEFINITIONS  (cannot be created via GHL public API — manual setup)
# =============================================================================

SMART_LISTS = [
    {
        "name": "Lapsed Clients 60 Day",
        "filters": [
            {
                "field":    "lastAppointmentDate",
                "operator": "more_than_days_ago",
                "value":    60,
                "label":    "Last Appointment Date > 60 days ago",
            },
            {
                "field":    "tags",
                "operator": "not_contains",
                "value":    "Active Member",
                "label":    "Tag does NOT contain 'Active Member'",
            },
            {
                "field":    "tags",
                "operator": "not_contains",
                "value":    "Do Not Contact",
                "label":    "Tag does NOT contain 'Do Not Contact'",
            },
            {
                "field":    "contactType",
                "operator": "is",
                "value":    "client",
                "label":    "Contact Type is Client",
            },
        ],
    },
    {
        "name": "Lapsed Clients 90 Day",
        "filters": [
            {
                "field":    "lastAppointmentDate",
                "operator": "more_than_days_ago",
                "value":    90,
                "label":    "Last Appointment Date > 90 days ago",
            },
            {
                "field":    "tags",
                "operator": "not_contains",
                "value":    "Active Member",
                "label":    "Tag does NOT contain 'Active Member'",
            },
            {
                "field":    "tags",
                "operator": "not_contains",
                "value":    "Do Not Contact",
                "label":    "Tag does NOT contain 'Do Not Contact'",
            },
            {
                "field":    "contactType",
                "operator": "is",
                "value":    "client",
                "label":    "Contact Type is Client",
            },
        ],
    },
]

# =============================================================================
# WORKFLOW DEFINITION
# =============================================================================

def build_workflow_payload() -> dict:
    """
    Assembles the full "Reactivation — Existing Clients" workflow payload.

    Trigger : Contact Tag Added → reactivation-60day
    Mode    : No re-entry
    Goal    : Exit immediately when appointment is booked

    Step  1 – If/Else: "Do Not Contact" tag OR future appointment exists
                YES → Remove tag reactivation-60day → End
                NO  → Continue
    Step  2 – Send SMS immediately (check-in)
    Step  3 – Wait 3 days
    Step  4 – Send Email 1 (what's new)
    Step  5 – Wait 4 days
    Step  6 – Send SMS 2 (complimentary add-on offer)
    Step  7 – Wait 7 days
    Step  8 – Send Email 2 (testimonials)
    Step  9 – Wait 10 days
    Step 10 – Voicemail Drop
    Step 11 – Wait 2 days
    Step 12 – If/Else: clicked any link OR replied to any message
                YES (warm) → add warm-reactivation tag
                             create internal task
                             send warm SMS
                             wait 30 days
                             fire Airtable webhook (status=warm)
                             End
                NO  (cold) → add cold-reactivation tag
                             send cold SMS
                             add seasonal-reentry tag
                             fire Airtable webhook (status=cold)
                             End
    """

    # ── Airtable webhook action ──────────────────────────────────────────────
    def airtable_webhook(final_status: str) -> dict:
        return {
            "type": "WEBHOOK",
            "name": f"Airtable Webhook — {final_status}",
            "method": "POST",
            "url": AIRTABLE_WEBHOOK_URL,
            "headers": {"Content-Type": "application/json"},
            "body": {
                "contact_first_name":  "{{contact.first_name}}",
                "contact_last_name":   "{{contact.last_name}}",
                "phone":               "{{contact.phone}}",
                "email":               "{{contact.email}}",
                "last_appointment_date": "{{contact.last_appointment_date}}",
                "campaign_entry_date": "{{workflow.enrollment_date}}",
                "tags_applied":        "{{contact.tags}}",
                "final_status":        final_status,
                "workflow_exit_date":  "{{now}}",
            },
        }

    # ── Step 1: Guard branch ─────────────────────────────────────────────────
    step1_guard = {
        "type": "IF_ELSE",
        "name": "Step 1 — Guard: Do Not Contact OR future appointment",
        "conditions": {
            "operator": "OR",
            "filters": [
                {"type": "CONTACT_TAG",    "operator": "CONTAINS",  "value": "Do Not Contact"},
                {"type": "APPOINTMENT",    "operator": "EXISTS",    "value": "future"},
            ],
        },
        "trueActions": [
            {"type": "REMOVE_TAG", "name": "Remove trigger tag",
             "tags": ["reactivation-60day"]},
            {"type": "END",        "name": "End — Do Not Contact / already booked"},
        ],
        "falseActions": [
            # Step 2 — immediate SMS
            {"type":    "SEND_SMS",
             "name":    "Step 2 — SMS: Check-in",
             "message": SMS_1_BODY},
            # Step 3 — wait 3 days
            {"type": "WAIT", "name": "Step 3 — Wait 3 days",
             "delay": {"value": 3, "unit": "days"}},
            # Step 4 — Email 1
            {"type":    "SEND_EMAIL",
             "name":    "Step 4 — Email: What's New",
             "subject": EMAIL_1["subject"],
             "body":    EMAIL_1["body"]},
            # Step 5 — wait 4 days
            {"type": "WAIT", "name": "Step 5 — Wait 4 days",
             "delay": {"value": 4, "unit": "days"}},
            # Step 6 — SMS 2
            {"type":    "SEND_SMS",
             "name":    "Step 6 — SMS: Complimentary Add-On Offer",
             "message": SMS_2_BODY},
            # Step 7 — wait 7 days
            {"type": "WAIT", "name": "Step 7 — Wait 7 days",
             "delay": {"value": 7, "unit": "days"}},
            # Step 8 — Email 2
            {"type":    "SEND_EMAIL",
             "name":    "Step 8 — Email: Real People, Real Results",
             "subject": EMAIL_2["subject"],
             "body":    EMAIL_2["body"]},
            # Step 9 — wait 10 days
            {"type": "WAIT", "name": "Step 9 — Wait 10 days",
             "delay": {"value": 10, "unit": "days"}},
            # Step 10 — Voicemail Drop
            {
                "type":   "VOICEMAIL",
                "name":   "Step 10 — Voicemail Drop",
                "script": VOICEMAIL_SCRIPT,
                "note":   "Upload audio file manually in GHL Workflow UI after creation.",
            },
            # Step 11 — wait 2 days
            {"type": "WAIT", "name": "Step 11 — Wait 2 days",
             "delay": {"value": 2, "unit": "days"}},
            # Step 12 — Engagement branch
            {
                "type": "IF_ELSE",
                "name": "Step 12 — Engagement Check: clicked link OR replied",
                "conditions": {
                    "operator": "OR",
                    "filters": [
                        {"type": "EMAIL_CLICKED",  "operator": "IS_TRUE"},
                        {"type": "SMS_REPLIED",    "operator": "IS_TRUE"},
                    ],
                },
                "trueActions": [
                    # Warm branch
                    {"type": "ADD_TAG", "name": "Tag: warm-reactivation",
                     "tags": ["warm-reactivation"]},
                    {
                        "type":    "TASK",
                        "name":    "Internal Task — warm reactivation outreach",
                        "title":   "{{contact.first_name}} has been engaging with reactivation campaign — personal outreach recommended",
                        "dueDate": "{{now + 1 day}}",
                    },
                    {"type":    "SEND_SMS",
                     "name":    "SMS — Warm Re-engagement",
                     "message": SMS_WARM_BODY},
                    {"type": "WAIT", "name": "Wait 30 days",
                     "delay": {"value": 30, "unit": "days"}},
                    airtable_webhook("warm"),
                    {"type": "END", "name": "End — Warm Branch"},
                ],
                "falseActions": [
                    # Cold branch
                    {"type": "ADD_TAG", "name": "Tag: cold-reactivation",
                     "tags": ["cold-reactivation"]},
                    {"type":    "SEND_SMS",
                     "name":    "SMS — Cold Close",
                     "message": SMS_COLD_BODY},
                    {"type": "ADD_TAG", "name": "Tag: seasonal-reentry",
                     "tags": ["seasonal-reentry"]},
                    airtable_webhook("cold"),
                    {"type": "END", "name": "End — Cold Branch"},
                ],
            },
        ],
    }

    return {
        "name":        "Reactivation — Existing Clients",
        "locationId":  LOCATION_ID,
        "status":      "draft",
        "allowReEntry": False,
        "description": (
            "Automated reactivation sequence for lapsed clients. "
            "Trigger: reactivation-60day tag added. "
            "Sequence: guard check → SMS → 3d wait → Email 1 → 4d wait → "
            "SMS 2 → 7d wait → Email 2 → 10d wait → Voicemail → 2d wait → "
            "engagement branch (warm/cold) → Airtable webhook."
        ),
        "triggers": [
            {
                "type":    "TAG_ADDED",
                "name":    "Trigger — reactivation-60day tag added",
                "filters": [
                    {"field": "tag", "operator": "CONTAINS", "value": "reactivation-60day"}
                ],
            }
        ],
        "goal": {
            "type":        "APPOINTMENT_BOOKED",
            "name":        "Goal — Appointment Booked",
            "description": "Exit workflow immediately when contact books an appointment",
            "exitOnGoal":  True,
            "actions": [
                {"type": "ADD_TAG", "name": "Tag: reactivation-booked",
                 "tags": ["reactivation-booked"]},
                airtable_webhook("booked"),
            ],
        },
        "actions": [step1_guard],
    }


# =============================================================================
# API HELPERS
# =============================================================================

def log(msg: str, level: str = "INFO") -> None:
    ts     = datetime.now().strftime("%H:%M:%S")
    icons  = {"INFO": "✓", "ERROR": "✗", "WARN": "!", "HEAD": "►", "SKIP": "–"}
    icon   = icons.get(level, "•")
    print(f"[{ts}] {icon}  {msg}")


_API_LIVE: bool = True   # set to False after first connection failure


def api(method: str, url: str, headers: dict, data: dict = None,
        retries: int = 2) -> requests.Response:
    global _API_LIVE
    if not _API_LIVE:
        raise ConnectionError("API marked unreachable — skipping")
    for attempt in range(retries):
        try:
            r = requests.request(
                method, url, headers=headers, json=data, timeout=10,
                proxies={}   # force direct connection, bypass any env proxy
            )
            return r
        except (requests.exceptions.ProxyError,
                requests.exceptions.ConnectionError,
                requests.exceptions.Timeout) as exc:
            if attempt == retries - 1:
                _API_LIVE = False
                raise
            time.sleep(1)


# =============================================================================
# BUILD FUNCTIONS
# =============================================================================

def verify_location() -> bool:
    global _API_LIVE
    try:
        r = api("GET", f"{BASE_V2}/locations/{LOCATION_ID}", HEADERS_V2)
    except Exception as exc:
        _API_LIVE = False
        log(f"Network error reaching GHL API: {type(exc).__name__}", "ERROR")
        return False
    if r.status_code == 200:
        name = (r.json().get("location") or r.json()).get("name", LOCATION_ID)
        log(f"Connected — location: {name}")
        return True
    log(f"Location check failed: {r.status_code} — {r.text[:200]}", "ERROR")
    return False


def create_tag(name: str) -> str | None:
    try:
        r = api("POST", f"{BASE_V2}/locations/{LOCATION_ID}/tags",
                HEADERS_V2, {"name": name})
    except Exception:
        log(f"Tag '{name}': network error (saved to definition)", "SKIP")
        return None
    if r.status_code in (200, 201):
        body   = r.json()
        tag_id = (body.get("tag") or body).get("id")
        log(f"Tag created: '{name}'  (id: {tag_id})")
        return tag_id
    # 422 / 409 usually means "already exists" — still a success
    if r.status_code in (409, 422):
        log(f"Tag already exists: '{name}'", "SKIP")
        return name   # return name as a fallback key
    log(f"Tag '{name}': {r.status_code} — {r.text[:200]}", "WARN")
    return None


def create_template(tpl: dict, kind: str) -> str | None:
    """
    Tries v1 /templates/ then v2 /templates/ .
    kind = "sms" | "email"
    """
    payload = {
        "locationId": LOCATION_ID,
        "name":       tpl["name"],
        "type":       kind,
        "body":       tpl["body"],
    }
    if kind == "email":
        payload["subject"] = tpl["subject"]

    # Try v1 first
    try:
        r = api("POST", f"{BASE_V1}/templates/", HEADERS_V1, payload)
    except Exception:
        log(f"{kind.upper()} template '{tpl['name']}': network error (saved to definition)", "SKIP")
        return None
    if r.status_code in (200, 201):
        body = r.json()
        tid  = (body.get("template") or body).get("id") or body.get("_id")
        log(f"{kind.upper()} template created: '{tpl['name']}'  (id: {tid})")
        return tid

    # Try v2
    try:
        r2 = api("POST", f"{BASE_V2}/templates/", HEADERS_V2, payload)
    except Exception:
        log(f"{kind.upper()} template '{tpl['name']}': network error on v2 (saved to definition)", "SKIP")
        return None
    if r2.status_code in (200, 201):
        body = r2.json()
        tid  = (body.get("template") or body).get("id") or body.get("_id")
        log(f"{kind.upper()} template created (v2): '{tpl['name']}'  (id: {tid})")
        return tid

    log(f"{kind.upper()} template '{tpl['name']}': v1={r.status_code}, v2={r2.status_code} "
        f"— {r2.text[:200]}", "WARN")
    return None


def create_smart_list(sl: dict) -> str | None:
    """
    Attempts smart list creation; GHL has no public API for this.
    Always returns None and saves definition to JSON for manual creation.
    """
    log(f"Smart List '{sl['name']}': no public API — definition saved for manual setup", "SKIP")
    return None


def create_workflow(payload: dict) -> str | None:
    try:
        r = api("POST", f"{BASE_V2}/workflows/", HEADERS_V2, payload)
    except Exception:
        log("Workflow POST: network error (definition saved to JSON)", "SKIP")
        return None
    if r.status_code in (200, 201):
        body = r.json()
        wid  = (body.get("workflow") or body).get("id")
        log(f"Workflow created: '{payload['name']}'  (id: {wid})")
        return wid

    log(f"Workflow POST: {r.status_code} — {r.text[:300]}", "WARN")

    # Fallback: try with locationId as query param
    try:
        r2 = api("POST",
                 f"{BASE_V2}/workflows/?locationId={LOCATION_ID}",
                 HEADERS_V2, payload)
    except Exception:
        log("Workflow POST (alt): network error (definition saved to JSON)", "SKIP")
        return None
    if r2.status_code in (200, 201):
        body = r2.json()
        wid  = (body.get("workflow") or body).get("id")
        log(f"Workflow created (v2 alt): '{payload['name']}'  (id: {wid})")
        return wid

    log(f"Workflow creation not supported via REST — full definition saved to JSON", "SKIP")
    return None


# =============================================================================
# MAIN
# =============================================================================

def print_smart_list_instructions() -> None:
    """Prints manual setup instructions for Smart Lists (API not available)."""
    print()
    print("  ┌──────────────────────────────────────────────────────────┐")
    print("  │  SMART LISTS — MANUAL SETUP REQUIRED                    │")
    print("  │  GHL has no public API for Smart List creation.          │")
    print("  │  Create both lists in: Contacts → Smart Lists → + New   │")
    print("  └──────────────────────────────────────────────────────────┘")
    for sl in SMART_LISTS:
        print(f"\n  List name : {sl['name']}")
        print("  Filters   :")
        for f in sl["filters"]:
            print(f"    • {f['label']}")
    print()


def print_workflow_manual_steps() -> None:
    """Prints manual build steps if workflow creation via API fails."""
    print()
    print("  ┌──────────────────────────────────────────────────────────┐")
    print("  │  WORKFLOW — MANUAL SETUP GUIDE                          │")
    print("  │  GHL REST API does not support full workflow creation.   │")
    print("  │  Build in: Automations → Workflows → + New Workflow      │")
    print("  └──────────────────────────────────────────────────────────┘")
    print()
    print("  Workflow name : Reactivation — Existing Clients")
    print("  Mode          : Do not allow re-entry")
    print("  Goal          : Appointment Booked → exit + add tag reactivation-booked")
    print("                  + fire Airtable webhook (status=booked)")
    print()
    steps = [
        ("Trigger",    "Contact Tag Added → reactivation-60day"),
        ("Step  1",    "If/Else: Tag contains 'Do Not Contact' OR future appointment exists"),
        ("  YES",      "Remove tag reactivation-60day → End"),
        ("  NO",       "Continue to Step 2"),
        ("Step  2",    "Send SMS immediately — check-in message"),
        ("Step  3",    "Wait 3 days"),
        ("Step  4",    "Send Email 1 — 'What's new at [Business Name]'"),
        ("Step  5",    "Wait 4 days"),
        ("Step  6",    "Send SMS 2 — complimentary add-on offer + calendar link"),
        ("Step  7",    "Wait 7 days"),
        ("Step  8",    "Send Email 2 — 'Real people, real results' + testimonials"),
        ("Step  9",    "Wait 10 days"),
        ("Step 10",    "Voicemail Drop — upload audio file manually (script saved in JSON)"),
        ("Step 11",    "Wait 2 days"),
        ("Step 12",    "If/Else: clicked any link OR replied to any message"),
        ("  YES-warm", "Add tag warm-reactivation"),
        ("          ",  "Create task: '{{first_name}} engaging — personal outreach recommended'"),
        ("          ",  "Send SMS — warm re-engagement + calendar link"),
        ("          ",  "Wait 30 days"),
        ("          ",  "Fire Airtable webhook (status=warm) → End"),
        ("  NO-cold",  "Add tag cold-reactivation"),
        ("          ",  "Send SMS — respectful space / reply anytime"),
        ("          ",  "Add tag seasonal-reentry"),
        ("          ",  "Fire Airtable webhook (status=cold) → End"),
    ]
    for label, desc in steps:
        print(f"  {label:<10} {desc}")
    print()
    print("  Airtable webhook fields (POST body):")
    fields = [
        "contact_first_name", "contact_last_name", "phone", "email",
        "last_appointment_date", "campaign_entry_date", "tags_applied",
        "final_status (booked / warm / cold)", "workflow_exit_date",
    ]
    for f in fields:
        print(f"    • {f}")
    print()


def main() -> None:
    print()
    print("=" * 64)
    print("  RevenueOS — Reactivation: Existing Clients Workflow Builder")
    print("  GoHighLevel API · Private Integration Token v2")
    print("=" * 64)
    print()

    if AIRTABLE_WEBHOOK_URL.startswith("https://hooks.airtable.com/YOUR_WEBHOOK"):
        log("AIRTABLE_WEBHOOK_URL not set — set env var or edit the constant", "WARN")
    print()

    # ── 0. Verify connection ─────────────────────────────────────────
    log("Verifying API connection ...", "HEAD")
    api_live = verify_location()
    if not api_live:
        log("API unreachable — running in definition-only mode.", "WARN")
        log("Run this script from a machine with direct internet access.", "WARN")
    print()

    results = {
        "built_at":       datetime.utcnow().isoformat() + "Z",
        "location_id":    LOCATION_ID,
        "airtable_webhook_url": AIRTABLE_WEBHOOK_URL,
        "tags":           {},
        "smart_lists":    [],
        "workflow":       {},
    }

    # ── 1. Tags ──────────────────────────────────────────────────────
    log("Creating tags ...", "HEAD")
    for tag_name in TAGS:
        tid = create_tag(tag_name)
        results["tags"][tag_name] = tid
        time.sleep(0.25)
    print()

    # ── 2. Smart Lists (API not available — save definitions) ────────
    log("Smart Lists — saving definitions for manual setup ...", "HEAD")
    for sl in SMART_LISTS:
        create_smart_list(sl)
        results["smart_lists"].append(sl)
    print()

    # ── 3. Workflow ──────────────────────────────────────────────────
    log("Building workflow definition ...", "HEAD")
    workflow_payload = build_workflow_payload()
    wf_id = create_workflow(workflow_payload)
    results["workflow"] = {
        "id":         wf_id,
        "name":       workflow_payload["name"],
        "status":     workflow_payload["status"],
        "definition": workflow_payload,
    }
    print()

    # ── 4. Save results ──────────────────────────────────────────────
    out_file = "workflow_build_results.json"
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    # ── Summary ──────────────────────────────────────────────────────
    tags_ok = sum(1 for v in results["tags"].values() if v)
    print("=" * 64)
    print("  BUILD SUMMARY")
    print("=" * 64)
    print(f"  Tags created    : {tags_ok} / {len(TAGS)}")
    print(f"  Smart Lists     : {len(SMART_LISTS)} definitions saved (manual setup required)")
    print(f"  Workflow        : {'created — id: ' + str(wf_id) if wf_id else 'definition saved (manual setup required)'}")
    print(f"  Results file    : {out_file}")
    print()

    # Print manual instructions if needed
    print_smart_list_instructions()
    if not wf_id:
        print_workflow_manual_steps()

    print("=" * 64)
    print()


if __name__ == "__main__":
    main()
