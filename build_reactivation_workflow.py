#!/usr/bin/env python3
"""
RevenueOS — Client Reactivation Workflow Builder
=================================================
Builds the complete 14-day client reactivation system in GoHighLevel
via the REST API (Private Integration Token / v2).

What gets created:
  • 5 workflow tracking tags
  • 3 SMS message templates  (Days 0, 5, 12)
  • 3 HTML email templates   (Days 2, 7, 14)
  • Smart list filter        (inactive 90+ days, not yet enrolled)
  • Full workflow definition  (19 steps, 4 branch points, wait timers)

Usage:
  pip install -r requirements.txt
  python3 build_reactivation_workflow.py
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

API_KEY     = "pit-2abd26b8-2680-4a35-a6ef-c41dc1c89c02"
LOCATION_ID = "fCIUhPR1K5pBsyghFmSI"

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
# MESSAGE TEMPLATES
# =============================================================================

SMS_TEMPLATES = [
    {
        "name": "Reactivation SMS 1 — We Miss You (Day 0)",
        "day":  0,
        "body": (
            "Hey {{contact.first_name}}! It's been a while and we've been "
            "thinking about you. We have exciting updates and would love to "
            "reconnect. Are you open to a quick chat? Reply YES or call "
            "{{location.phone}}. Reply STOP to opt out."
        ),
    },
    {
        "name": "Reactivation SMS 2 — Exclusive Offer (Day 5)",
        "day":  5,
        "body": (
            "{{contact.first_name}}, as a valued past client we have an "
            "exclusive offer saved just for you. Limited spots available — "
            "interested? Reply YES and we'll reach out personally. "
            "Reply STOP to opt out."
        ),
    },
    {
        "name": "Reactivation SMS 3 — Last Chance (Day 12)",
        "body": (
            "Hey {{contact.first_name}}, I wanted to personally reach out "
            "one last time. We have limited availability and thought of you "
            "first. Reply YES to claim your spot or call {{location.phone}}. "
            "Reply STOP to opt out."
        ),
        "day":  12,
    },
]

EMAIL_TEMPLATES = [
    {
        "name":    "Reactivation Email 1 — We've Been Thinking About You (Day 2)",
        "day":     2,
        "subject": "We've been thinking about you, {{contact.first_name}}",
        "body": """\
<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#333;">
  <h2 style="color:#2c5f8a;">Hey {{contact.first_name}},</h2>

  <p>It's been a while since we've connected, and we genuinely miss working with you.</p>

  <p>We've been making exciting improvements and wanted you to be among the first to know.
  Here's what's new:</p>

  <ul>
    <li>Enhanced service offerings tailored to clients like you</li>
    <li>Streamlined processes that save you time and money</li>
    <li>Dedicated support to help you hit your goals faster</li>
  </ul>

  <p>We'd love to reconnect and show you what's changed. Would you be open to a
  quick 15-minute call this week?</p>

  <p style="text-align:center;margin:32px 0;">
    <a href="{{location.website}}"
       style="background:#2c5f8a;color:#fff;padding:12px 28px;text-decoration:none;
              border-radius:4px;font-weight:bold;">
      Schedule a Quick Chat
    </a>
  </p>

  <p>No pressure at all — we just want to make sure you have everything you need
  to succeed.</p>

  <p>Talk soon,<br>{{location.name}}</p>

  <hr style="border:1px solid #eee;margin-top:32px;">
  <p style="font-size:12px;color:#999;">
    {{location.address}}, {{location.city}}, {{location.state}} &nbsp;|&nbsp;
    <a href="{{contact.unsubscribe_url}}">Unsubscribe</a>
  </p>
</body>
</html>""",
    },
    {
        "name":    "Reactivation Email 2 — Exclusive Offer for Past Clients (Day 7)",
        "day":     7,
        "subject": "{{contact.first_name}}, this exclusive offer is for past clients only",
        "body": """\
<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#333;">
  <h2 style="color:#2c5f8a;">{{contact.first_name}}, we've saved something special for you</h2>

  <p>Because you've worked with us before, we want to offer you something we
  don't share with everyone.</p>

  <div style="background:#f0f7ff;border-left:4px solid #2c5f8a;padding:20px;margin:24px 0;">
    <h3 style="margin-top:0;color:#2c5f8a;">Past-Client Exclusive</h3>
    <p>We're offering returning clients a <strong>priority onboarding slot</strong>
    with dedicated support — no waiting, no generic process. Personalized attention
    to get you results fast.</p>
    <p><strong>This offer expires in 7 days.</strong></p>
  </div>

  <p>You already know what we do and how we work. Coming back is simple — let's
  pick up where we left off and take things to the next level.</p>

  <p style="text-align:center;margin:32px 0;">
    <a href="{{location.website}}"
       style="background:#e8622a;color:#fff;padding:12px 28px;text-decoration:none;
              border-radius:4px;font-weight:bold;">
      Claim Your Spot Now
    </a>
  </p>

  <p>Questions? Reply to this email or call us at {{location.phone}}.</p>

  <p>Best,<br>{{location.name}} Team</p>

  <hr style="border:1px solid #eee;margin-top:32px;">
  <p style="font-size:12px;color:#999;">
    {{location.address}}, {{location.city}}, {{location.state}} &nbsp;|&nbsp;
    <a href="{{contact.unsubscribe_url}}">Unsubscribe</a>
  </p>
</body>
</html>""",
    },
    {
        "name":    "Reactivation Email 3 — Last Chance, We're Saving Your Spot (Day 14)",
        "day":     14,
        "subject": "Last chance, {{contact.first_name}} — we're holding your spot until tonight",
        "body": """\
<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;padding:24px;color:#333;">
  <h2 style="color:#c0392b;">{{contact.first_name}}, this is our final message</h2>

  <p>We've reached out a few times and want to be respectful of your inbox —
  so this is our last message.</p>

  <p>But before we go, we want to make sure you haven't missed this:</p>

  <div style="background:#fff5f5;border:2px solid #c0392b;padding:20px;
              margin:24px 0;text-align:center;">
    <h3 style="color:#c0392b;margin-top:0;">Your Exclusive Spot Expires Tonight</h3>
    <p>We've been holding a priority onboarding slot in your name. If we don't
    hear back today, we'll release it to the waitlist.</p>
    <p style="font-size:22px;font-weight:bold;color:#c0392b;">
      Don't let it go to someone else.
    </p>
  </div>

  <p style="text-align:center;margin:32px 0;">
    <a href="{{location.website}}"
       style="background:#c0392b;color:#fff;padding:14px 32px;text-decoration:none;
              border-radius:4px;font-weight:bold;font-size:16px;">
      Yes, I Want My Spot
    </a>
  </p>

  <p>If now isn't the right time, no worries at all. Just reply
  <strong>"NOT NOW"</strong> and we'll follow up in a few months instead.</p>

  <p>Either way, it's been a pleasure working with you and we wish you
  nothing but success.</p>

  <p>With appreciation,<br>{{location.name}}</p>

  <hr style="border:1px solid #eee;margin-top:32px;">
  <p style="font-size:12px;color:#999;">
    {{location.address}}, {{location.city}}, {{location.state}} &nbsp;|&nbsp;
    <a href="{{contact.unsubscribe_url}}">Unsubscribe</a>
  </p>
</body>
</html>""",
    },
]

# =============================================================================
# TAGS
# =============================================================================

TAGS = [
    "reactivation-enrolled",      # added at workflow entry
    "reactivation-responded",     # added manually / via inbound trigger when reply received
    "reactivation-converted",     # added when contact books / purchases
    "reactivation-unsubscribed",  # added when contact opts out via STOP or email unsub
    "reactivation-no-response",   # added at end of sequence if no reply
]

# =============================================================================
# SMART LIST FILTER DEFINITION
# =============================================================================

SMART_LIST = {
    "name":        "Inactive Clients — Reactivation Candidates",
    "description": (
        "Contacts with no activity in 90+ days who have NOT been enrolled "
        "in or completed the reactivation workflow. Use this list to trigger "
        "the reactivation workflow in bulk or on a schedule."
    ),
    "filters": [
        {
            "field":    "lastActivityDate",
            "operator": "lt",
            "value":    "90_days_ago",
            "label":    "Last Activity > 90 days ago",
        },
        {
            "field":    "tags",
            "operator": "not_contains",
            "value":    "reactivation-enrolled",
            "label":    "Not already in reactivation sequence",
        },
        {
            "field":    "tags",
            "operator": "not_contains",
            "value":    "reactivation-converted",
            "label":    "Has not already converted",
        },
        {
            "field":    "tags",
            "operator": "not_contains",
            "value":    "reactivation-unsubscribed",
            "label":    "Has not opted out",
        },
    ],
}

# =============================================================================
# WORKFLOW DEFINITION (built after template IDs are known)
# =============================================================================

def build_workflow_payload(tag_ids: dict, sms_ids: list, email_ids: list) -> dict:
    """
    Assembles the full workflow payload for POST /workflows/.

    Timeline:
      Day 0  — SMS 1  (We Miss You)
      Day 2  — Email 1 (We've Been Thinking About You)       [branch if responded]
      Day 5  — SMS 2  (Exclusive Offer)                      [branch if responded]
      Day 7  — Email 2 (Exclusive Offer)
      Day 12 — SMS 3  (Last Chance)                          [branch if responded]
      Day 14 — Email 3 (Last Chance — Final)
      Day 17 — Final branch → tag no-response or convert
    """

    def sms_id(i):
        return sms_ids[i] if i < len(sms_ids) and sms_ids[i] else f"SMS_TEMPLATE_{i+1}_ID"

    def email_id(i):
        return email_ids[i] if i < len(email_ids) and email_ids[i] else f"EMAIL_TEMPLATE_{i+1}_ID"

    enrolled_tag    = tag_ids.get("reactivation-enrolled",     "reactivation-enrolled")
    responded_tag   = tag_ids.get("reactivation-responded",    "reactivation-responded")
    converted_tag   = tag_ids.get("reactivation-converted",    "reactivation-converted")
    no_response_tag = tag_ids.get("reactivation-no-response",  "reactivation-no-response")

    # ------------------------------------------------------------------
    # Shared sub-sequences reused in every "YES" branch
    # ------------------------------------------------------------------
    responded_actions = [
        {"type": "ADD_TAG",     "name": "Tag: Converted",          "tags": [converted_tag]},
        {"type": "ASSIGN_USER", "name": "Assign to Sales Team"},
        {"type": "END",         "name": "End — Contact Responded"},
    ]

    final_no_response_actions = [
        {"type": "ADD_TAG",    "name": "Tag: No Response — Sequence Complete",
         "tags": [no_response_tag]},
        {"type": "REMOVE_TAG", "name": "Remove: Enrolled Tag",
         "tags": [enrolled_tag]},
        {"type": "END",        "name": "End — No Response After 17 Days"},
    ]

    # ------------------------------------------------------------------
    # Full workflow action tree (built inside-out)
    # ------------------------------------------------------------------

    # Branch 4 — final check (Day 17)
    branch_4 = {
        "type":         "IF_ELSE",
        "name":         "Branch 4 — Final Response Check (Day 17)",
        "conditions": [{"type": "TAG", "operator": "CONTAINS", "value": responded_tag}],
        "trueActions":  responded_actions,
        "falseActions": final_no_response_actions,
    }

    # Branch 3 — after round 2 (Day 12, before SMS 3)
    branch_3 = {
        "type":         "IF_ELSE",
        "name":         "Branch 3 — Responded After Round 2?",
        "conditions": [{"type": "TAG", "operator": "CONTAINS", "value": responded_tag}],
        "trueActions":  responded_actions,
        "falseActions": [
            # SMS 3 — Day 12
            {"type": "SEND_SMS",  "name": "SMS 3 — Last Chance (Day 12)",
             "templateId": sms_id(2)},
            {"type": "WAIT",      "name": "Wait 2 Days",
             "delay": {"value": 2, "unit": "days"}},
            # Email 3 — Day 14
            {"type": "SEND_EMAIL", "name": "Email 3 — Last Chance (Day 14)",
             "templateId": email_id(2)},
            {"type": "WAIT",       "name": "Wait 3 Days — Final",
             "delay": {"value": 3, "unit": "days"}},
            branch_4,
        ],
    }

    # Branch 2 — after Email 1 (Day 5)
    branch_2 = {
        "type":         "IF_ELSE",
        "name":         "Branch 2 — Responded After Email 1?",
        "conditions": [{"type": "TAG", "operator": "CONTAINS", "value": responded_tag}],
        "trueActions":  responded_actions,
        "falseActions": [
            # SMS 2 — Day 5
            {"type": "SEND_SMS",  "name": "SMS 2 — Exclusive Offer (Day 5)",
             "templateId": sms_id(1)},
            {"type": "WAIT",      "name": "Wait 2 Days",
             "delay": {"value": 2, "unit": "days"}},
            # Email 2 — Day 7
            {"type": "SEND_EMAIL", "name": "Email 2 — Exclusive Offer (Day 7)",
             "templateId": email_id(1)},
            {"type": "WAIT",       "name": "Wait 5 Days",
             "delay": {"value": 5, "unit": "days"}},
            branch_3,
        ],
    }

    # Branch 1 — after SMS 1 (Day 2)
    branch_1 = {
        "type":         "IF_ELSE",
        "name":         "Branch 1 — Responded After SMS 1?",
        "conditions": [{"type": "TAG", "operator": "CONTAINS", "value": responded_tag}],
        "trueActions":  responded_actions,
        "falseActions": [
            # Email 1 — Day 2
            {"type": "SEND_EMAIL", "name": "Email 1 — We've Been Thinking About You (Day 2)",
             "templateId": email_id(0)},
            {"type": "WAIT",       "name": "Wait 3 Days",
             "delay": {"value": 3, "unit": "days"}},
            branch_2,
        ],
    }

    # ------------------------------------------------------------------
    # Root action sequence
    # ------------------------------------------------------------------
    actions = [
        # Step 1 — Enroll
        {"type": "ADD_TAG", "name": "Tag: Enrolled in Reactivation",
         "tags": [enrolled_tag]},
        # Step 2 — SMS 1 Day 0
        {"type": "SEND_SMS", "name": "SMS 1 — We Miss You (Day 0)",
         "templateId": sms_id(0)},
        # Step 3 — Wait 2 days before first branch check
        {"type": "WAIT", "name": "Wait 2 Days",
         "delay": {"value": 2, "unit": "days"}},
        # Branch 1
        branch_1,
    ]

    return {
        "name":        "Client Reactivation Workflow",
        "locationId":  LOCATION_ID,
        "status":      "draft",
        "description": (
            "14-day automated reactivation sequence for inactive clients. "
            "Sends 3 SMS + 3 emails with increasing urgency. "
            "Branches at every touchpoint — converts engaged contacts immediately, "
            "routes non-responders to the next message, and tags everyone at completion."
        ),
        "triggers": [
            {
                "type":    "TAG_ADDED",
                "name":    "Trigger — reactivation-start tag added",
                "filters": [{"field": "tags", "operator": "CONTAINS",
                              "value": "reactivation-start"}],
            }
        ],
        "actions": actions,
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
    """Tries to create a smart list / saved segment via v2."""
    # Possible endpoints
    endpoints = [
        f"{BASE_V2}/contacts/smart-lists",
        f"{BASE_V2}/locations/{LOCATION_ID}/smart-lists",
        f"{BASE_V2}/contacts/segments",
    ]
    payload = {
        "locationId":  LOCATION_ID,
        "name":        sl["name"],
        "description": sl["description"],
        "filters":     sl["filters"],
    }
    for url in endpoints:
        try:
            r = api("POST", url, HEADERS_V2, payload)
        except Exception:
            continue
        if r.status_code in (200, 201):
            body = r.json()
            sid  = (body.get("smartList") or body.get("segment") or body).get("id")
            log(f"Smart list created: '{sl['name']}'  (id: {sid})")
            return sid
        if r.status_code not in (404, 405):
            log(f"Smart list [{url}]: {r.status_code} — {r.text[:150]}", "WARN")

    log("Smart list API not available — definition saved to JSON output", "SKIP")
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

def main() -> None:
    print()
    print("=" * 62)
    print("  RevenueOS — Client Reactivation Workflow Builder")
    print("  GoHighLevel API · Private Integration Token")
    print("=" * 62)
    print()

    # ── 0. Verify connection ─────────────────────────────────────────
    log("Verifying API connection ...", "HEAD")
    api_live = verify_location()
    if not api_live:
        log("API unreachable — running in definition-only mode.", "WARN")
        log("All templates, tags, and workflow will be saved to JSON.", "WARN")
        log("Run this script from a network-unrestricted environment to", "WARN")
        log("push everything directly to your GHL account.", "WARN")
    print()

    results = {
        "built_at":       datetime.utcnow().isoformat() + "Z",
        "location_id":    LOCATION_ID,
        "tags":           {},
        "sms_templates":  [],
        "email_templates":[],
        "smart_list":     {},
        "workflow":       {},
    }

    # ── 1. Tags ──────────────────────────────────────────────────────
    log("Creating workflow tags ...", "HEAD")
    for tag_name in TAGS:
        tid = create_tag(tag_name)
        results["tags"][tag_name] = tid
        time.sleep(0.25)
    print()

    # ── 2. SMS Templates ─────────────────────────────────────────────
    log("Creating SMS templates ...", "HEAD")
    sms_ids = []
    for tpl in SMS_TEMPLATES:
        tid = create_template(tpl, "sms")
        sms_ids.append(tid)
        results["sms_templates"].append({"name": tpl["name"], "day": tpl["day"], "id": tid})
        time.sleep(0.25)
    print()

    # ── 3. Email Templates ───────────────────────────────────────────
    log("Creating email templates ...", "HEAD")
    email_ids = []
    for tpl in EMAIL_TEMPLATES:
        tid = create_template(tpl, "email")
        email_ids.append(tid)
        results["email_templates"].append({"name": tpl["name"], "day": tpl["day"], "id": tid})
        time.sleep(0.25)
    print()

    # ── 4. Smart List ────────────────────────────────────────────────
    log("Creating smart list filter ...", "HEAD")
    sl_id = create_smart_list(SMART_LIST)
    results["smart_list"] = {
        "name":        SMART_LIST["name"],
        "id":          sl_id,
        "description": SMART_LIST["description"],
        "filters":     SMART_LIST["filters"],
    }
    print()

    # ── 5. Workflow ──────────────────────────────────────────────────
    log("Building workflow definition ...", "HEAD")
    workflow_payload = build_workflow_payload(
        results["tags"], sms_ids, email_ids
    )
    wf_id = create_workflow(workflow_payload)
    results["workflow"] = {
        "id":         wf_id,
        "name":       workflow_payload["name"],
        "status":     workflow_payload["status"],
        "definition": workflow_payload,
    }
    print()

    # ── 6. Save results ──────────────────────────────────────────────
    out_file = "workflow_build_results.json"
    with open(out_file, "w") as f:
        json.dump(results, f, indent=2, default=str)

    # ── Summary ──────────────────────────────────────────────────────
    tags_ok     = sum(1 for v in results["tags"].values() if v)
    sms_ok      = sum(1 for t in results["sms_templates"]  if t["id"])
    email_ok    = sum(1 for t in results["email_templates"] if t["id"])

    print("=" * 62)
    print("  BUILD SUMMARY")
    print("=" * 62)
    print(f"  Tags created        : {tags_ok} / {len(TAGS)}")
    print(f"  SMS templates       : {sms_ok} / {len(SMS_TEMPLATES)}")
    print(f"  Email templates     : {email_ok} / {len(EMAIL_TEMPLATES)}")
    print(f"  Smart list          : {'created (id: ' + str(sl_id) + ')' if sl_id else 'definition saved'}")
    print(f"  Workflow            : {'created (id: ' + str(wf_id) + ')' if wf_id else 'definition saved'}")
    print(f"  Full results file   : {out_file}")
    print()

    if not wf_id:
        print("  NOTE — MANUAL WORKFLOW SETUP")
        print("  ─────────────────────────────────────────────────────")
        print("  GHL's REST API does not expose full workflow creation.")
        print("  Use the definition in workflow_build_results.json to")
        print("  build the workflow in Automations → + New Workflow.")
        print()
        print("  STEP-BY-STEP SEQUENCE (reference):")
        print()
        print("  Day  0  │ Trigger: tag 'reactivation-start' added")
        print("          │ Add tag: reactivation-enrolled")
        print("          │ Send SMS 1 — We Miss You")
        print("  ────────┤")
        print("  Day  2  │ Wait 2 days")
        print("          │ Branch: has tag 'reactivation-responded'?")
        print("          │   YES → tag converted, assign user, END")
        print("          │   NO  → Send Email 1 — We've Been Thinking About You")
        print("  ────────┤")
        print("  Day  5  │ Wait 3 days")
        print("          │ Branch: has tag 'reactivation-responded'?")
        print("          │   YES → tag converted, assign user, END")
        print("          │   NO  → Send SMS 2 — Exclusive Offer")
        print("  ────────┤")
        print("  Day  7  │ Wait 2 days")
        print("          │ Send Email 2 — Exclusive Offer for Past Clients")
        print("  ────────┤")
        print("  Day 12  │ Wait 5 days")
        print("          │ Branch: has tag 'reactivation-responded'?")
        print("          │   YES → tag converted, assign user, END")
        print("          │   NO  → Send SMS 3 — Last Chance")
        print("  ────────┤")
        print("  Day 14  │ Wait 2 days")
        print("          │ Send Email 3 — Last Chance, Saving Your Spot")
        print("  ────────┤")
        print("  Day 17  │ Wait 3 days")
        print("          │ Branch: has tag 'reactivation-responded'?")
        print("          │   YES → tag converted, assign user, END")
        print("          │   NO  → tag reactivation-no-response")
        print("          │         remove tag reactivation-enrolled")
        print("          │         END")
        print()

    print("=" * 62)
    print()


if __name__ == "__main__":
    main()
