"""AURA Automated Branded Email Bot (Welcome, 3-Day Trial Key Reminder, 3-Day Project Comeback & Update Broadcasts).

Sends strictly from AURA's branded domain (default: `AURA by Liberty <hello@aura-agent.xyz>`) via
Resend HTTPS API (`RESEND_API_KEY`) or Brevo HTTPS API (`BREVO_API_KEY`) — never from any personal Gmail.
All state is persisted per-user inside Turso Cloud DB (`settings.email_bot`) for strict deduplication.
"""
from __future__ import annotations

import html
import json
import os
import smtplib
import time
import urllib.error
import urllib.request
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional, Tuple

import aura_db

APP_URL = "https://www.aura-agent.xyz"
DEFAULT_FROM = "AURA by Liberty <hello@aura-agent.xyz>"
THREE_DAYS_SEC = 72 * 3600


def get_email_bot_config() -> Dict[str, Any]:
    """Returns non-secret provider configuration status for Admin & health checks."""
    resend_key = (os.environ.get("RESEND_API_KEY") or "").strip()
    brevo_key = (os.environ.get("BREVO_API_KEY") or "").strip()
    smtp_user = (os.environ.get("AURA_SMTP_USER") or "").strip()
    smtp_pass = (os.environ.get("AURA_SMTP_PASS") or "").strip()
    sender = (os.environ.get("AURA_EMAIL_FROM") or (f"AURA by Liberty <{smtp_user}>" if smtp_user and not (resend_key or brevo_key) else DEFAULT_FROM)).strip() or DEFAULT_FROM
    provider = "resend" if resend_key else ("brevo" if brevo_key else ("smtp" if (smtp_user and smtp_pass) else "unconfigured"))
    return {
        "configured": bool(resend_key or brevo_key or (smtp_user and smtp_pass)),
        "provider": provider,
        "from_address": sender,
        "app_url": APP_URL,
    }


def _valid_email(addr: str) -> bool:
    s = (addr or "").strip().lower()
    if not s or len(s) > 160 or " " in s or "@" not in s:
        return False
    local, _, domain = s.partition("@")
    return bool(local and "." in domain and not domain.startswith(".") and not domain.endswith("."))


def _render_aura_html(
    eyebrow: str,
    headline: str,
    greeting: str,
    body_paragraphs: List[str],
    bullets: Optional[List[str]] = None,
    cta_label: str = "Open AURA Workspace",
    cta_url: str = APP_URL,
    secondary_cta: Optional[Tuple[str, str]] = None,
) -> str:
    """Renders a sleek, luxury obsidian-and-gold responsive English HTML email."""
    e_eye = html.escape(eyebrow)
    e_head = html.escape(headline)
    e_greet = html.escape(greeting)
    p_html = "".join(
        f'<p style="margin:0 0 14px;color:#d4d4d8;font-size:15px;line-height:1.65;">{html.escape(p)}</p>'
        for p in body_paragraphs
        if p
    )
    b_html = ""
    if bullets:
        items = "".join(
            f'<li style="margin:0 0 8px;color:#e4e4e7;font-size:14px;line-height:1.55;">{html.escape(b)}</li>'
            for b in bullets
            if b
        )
        b_html = (
            '<ul style="margin:0 0 18px;padding:14px 18px 14px 32px;background:#14151c;'
            'border:1px solid #27272f;border-radius:12px;">'
            f"{items}</ul>"
        )
    sec_btn = ""
    if secondary_cta and secondary_cta[0] and secondary_cta[1]:
        sec_btn = (
            f'<a href="{html.escape(secondary_cta[1])}" '
            'style="display:inline-block;margin-left:10px;margin-top:8px;padding:12px 20px;'
            'border-radius:10px;border:1px solid #3f3f46;color:#f4f4f5;text-decoration:none;'
            'font-size:14px;font-weight:600;">'
            f"{html.escape(secondary_cta[0])}</a>"
        )
    return (
        "<!DOCTYPE html><html><body style=\"margin:0;padding:0;background:#09090b;"
        "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Inter,Roboto,sans-serif;\">"
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#09090b;padding:28px 14px;">'
        '<tr><td align="center">'
        '<table role="presentation" width="100%" cellspacing="0" cellpadding="0" '
        'style="max-width:580px;background:#101118;border:1px solid #27272f;border-radius:18px;overflow:hidden;">'
        '<tr><td style="padding:24px 28px 18px;border-bottom:1px solid #1f2029;">'
        '<table role="presentation" cellspacing="0" cellpadding="0" style="margin-bottom:14px;"><tr>'
        f'<td style="padding-right:12px;vertical-align:middle;"><img src="{APP_URL}/api/pwa/icon-192.png" alt="AURA" width="40" height="40" style="display:block;width:40px;height:40px;border-radius:10px;border:1px solid #2e2f3a;"></td>'
        '<td style="vertical-align:middle;">'
        '<div style="font-size:15px;font-weight:800;letter-spacing:0.08em;color:#ffffff;">AURA</div>'
        f'<div style="font-size:10.5px;font-weight:700;letter-spacing:0.12em;text-transform:uppercase;color:#e5c17b;margin-top:2px;">{e_eye}</div>'
        '</td></tr></table>'
        f'<h1 style="margin:4px 0 0;font-size:22px;font-weight:700;color:#ffffff;line-height:1.3;">{e_head}</h1>'
        "</td></tr>"
        '<tr><td style="padding:24px 28px 28px;">'
        f'<p style="margin:0 0 14px;color:#f4f4f5;font-size:15px;font-weight:600;">{e_greet}</p>'
        f"{p_html}{b_html}"
        '<div style="margin-top:20px;">'
        f'<a href="{html.escape(cta_url)}" style="display:inline-block;padding:12px 24px;'
        'border-radius:10px;background:#f4f4f5;color:#09090b;text-decoration:none;'
        f'font-size:14px;font-weight:700;">{html.escape(cta_label)}</a>'
        f"{sec_btn}</div>"
        "</td></tr>"
        '<tr><td style="padding:16px 28px;background:#0c0d12;border-top:1px solid #1f2029;'
        'font-size:11.5px;color:#71717a;line-height:1.5;">'
        "Sent automatically by <strong style=\"color:#a1a1aa;\">AURA by Liberty</strong> · "
        f'<a href="{APP_URL}" style="color:#a1a1aa;text-decoration:underline;">www.aura-agent.xyz</a><br>'
        "You can manage email updates anytime inside AURA Settings &rarr; Profile."
        "</td></tr></table></td></tr></table></body></html>"
    )


def send_transactional_email(to_email: str, subject: str, html_body: str, text_body: str) -> Dict[str, Any]:
    """Delivers a single email via Resend or Brevo HTTPS API (never uses personal Gmail)."""
    if not _valid_email(to_email):
        return {"sent": False, "reason": "invalid_recipient"}

    resend_key = (os.environ.get("RESEND_API_KEY") or "").strip()
    brevo_key = (os.environ.get("BREVO_API_KEY") or "").strip()
    from_addr = (os.environ.get("AURA_EMAIL_FROM") or DEFAULT_FROM).strip() or DEFAULT_FROM

    if resend_key:
        payload = json.dumps(
            {
                "from": from_addr,
                "to": [to_email.strip().lower()],
                "subject": subject[:160],
                "html": html_body,
                "text": text_body,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=payload,
            method="POST",
            headers={
                "Authorization": f"Bearer {resend_key}",
                "Content-Type": "application/json",
                "User-Agent": "AURA-Email-Bot/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:  # nosec B310 - hardcoded HTTPS provider API
                data = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
                return {"sent": True, "provider": "resend", "id": data.get("id", "")}
        except urllib.error.HTTPError as exc:
            err_txt = exc.read().decode("utf-8", errors="replace")[:200]
            return {"sent": False, "provider": "resend", "reason": f"http_{exc.code}", "detail": err_txt}
        except Exception as exc:
            return {"sent": False, "provider": "resend", "reason": str(exc)[:180]}

    if brevo_key:
        sender_name = "AURA by Liberty"
        sender_email = from_addr
        if "<" in from_addr and ">" in from_addr:
            sender_name = from_addr.split("<", 1)[0].strip().strip('"') or sender_name
            sender_email = from_addr.split("<", 1)[1].split(">", 1)[0].strip()
        payload = json.dumps(
            {
                "sender": {"name": sender_name, "email": sender_email},
                "to": [{"email": to_email.strip().lower()}],
                "subject": subject[:160],
                "htmlContent": html_body,
                "textContent": text_body,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.brevo.com/v3/smtp/email",
            data=payload,
            method="POST",
            headers={
                "api-key": brevo_key,
                "Content-Type": "application/json",
                "User-Agent": "AURA-Email-Bot/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:  # nosec B310 - hardcoded HTTPS provider API
                data = json.loads(resp.read().decode("utf-8", errors="replace") or "{}")
                return {"sent": True, "provider": "brevo", "id": data.get("messageId", "")}
        except urllib.error.HTTPError as exc:
            err_txt = exc.read().decode("utf-8", errors="replace")[:200]
            return {"sent": False, "provider": "brevo", "reason": f"http_{exc.code}", "detail": err_txt}
        except Exception as exc:
            return {"sent": False, "provider": "brevo", "reason": str(exc)[:180]}

    smtp_user = (os.environ.get("AURA_SMTP_USER") or "").strip()
    smtp_pass = (os.environ.get("AURA_SMTP_PASS") or "").strip()
    if smtp_user and smtp_pass:
        smtp_host = (os.environ.get("AURA_SMTP_HOST") or "smtp.gmail.com").strip()
        smtp_port = int(os.environ.get("AURA_SMTP_PORT") or "465")
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject[:160]
        msg["From"] = (os.environ.get("AURA_EMAIL_FROM") or f"AURA by Liberty <{smtp_user}>").strip()
        msg["To"] = to_email.strip().lower()
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
        msg.attach(MIMEText(html_body, "html", "utf-8"))
        try:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as srv:
                srv.login(smtp_user, smtp_pass)
                srv.sendmail(smtp_user, [to_email.strip().lower()], msg.as_string())
            return {"sent": True, "provider": "smtp", "id": f"smtp_{int(time.time())}"}
        except Exception as exc:
            return {"sent": False, "provider": "smtp", "reason": str(exc)[:180]}

    return {"sent": False, "reason": "not_configured"}


def _mark_email_bot_state(user_id: int, settings: Dict[str, Any], field: str, extra: Optional[Dict[str, Any]] = None) -> None:
    st = dict(settings or {})
    eb = dict(st.get("email_bot") or {})
    eb[field] = int(time.time())
    eb["total_sent"] = int(eb.get("total_sent") or 0) + 1
    if extra:
        eb.update(extra)
    st["email_bot"] = eb
    aura_db.save_user_settings(int(user_id), st)


def _get_user_record(user_id: int) -> Optional[Dict[str, Any]]:
    conn = aura_db.get_connection()
    c = conn.cursor()
    try:
        c.execute("SELECT id, username, display_name, settings_json FROM users WHERE id = ?", (int(user_id),))
        row = c.fetchone()
        if not row:
            return None
        try:
            st = json.loads(row["settings_json"] or "{}")
            if not isinstance(st, dict):
                st = {}
        except Exception:
            st = {}
        return {
            "id": int(row["id"]),
            "username": str(row["username"] or ""),
            "display_name": str(row["display_name"] or ""),
            "settings": st,
        }
    finally:
        conn.close()


def maybe_send_welcome_email(user_id: int, email: str, display_name: str = "") -> Dict[str, Any]:
    """Sends a one-time branded English Welcome email on first sign-in or first email save."""
    if not _valid_email(email):
        return {"sent": False, "reason": "invalid_email"}
    user = _get_user_record(int(user_id))
    if not user:
        return {"sent": False, "reason": "user_not_found"}
    settings = user.get("settings") if isinstance(user.get("settings"), dict) else {}
    eb = settings.get("email_bot") if isinstance(settings.get("email_bot"), dict) else {}
    if eb.get("welcome_sent_at"):
        return {"sent": False, "reason": "already_sent"}

    name = (display_name or user.get("display_name") or user.get("username") or "Builder").strip()
    subject = "Welcome to AURA — Your Autonomous AI Workspace is Live"
    paragraphs = [
        "Your AURA workspace is officially active and synced to our encrypted cloud vault.",
        "You have a full 3-Day (72-hour) Free Trial unlocked across AURA 2.0, AURA 2.3, and our flagship AURA 2.6 Coder.",
    ]
    bullets = [
        "AURA 2.6 Flagship Coder — 5-stage engineering, live interactive HTML previews, and security audits.",
        "10 Signature Themes & 71 Living Wallpapers — synced permanently to your account.",
        "Free Unlimited Mode Anytime — attach your own free Google Gemini, Groq, or OpenRouter API key inside Settings.",
    ]
    html_body = _render_aura_html(
        eyebrow="AURA BY LIBERTY · WELCOME",
        headline="Welcome to AURA Workspace",
        greeting=f"Hi {name},",
        body_paragraphs=paragraphs,
        bullets=bullets,
        cta_label="Start Building in AURA",
        cta_url=APP_URL,
    )
    text_body = (
        f"Hi {name},\n\n"
        "Welcome to AURA by Liberty! Your workspace is active with a 3-Day (72-hour) Free Trial across AURA 2.0, 2.3, and Flagship 2.6 Coder.\n\n"
        f"Open AURA: {APP_URL}\n"
    )
    res = send_transactional_email(email, subject, html_body, text_body)
    if res.get("sent"):
        _mark_email_bot_state(int(user_id), settings, "welcome_sent_at", {"welcome_email": email.strip().lower()})
    return res


def send_trial_key_reminder_email(user_id: int, settings: Dict[str, Any], email: str, name: str, hours_left: float) -> Dict[str, Any]:
    """Sends a one-time English email when the user's 3-day free trial is ending or has ended."""
    ended = hours_left <= 0
    subject = (
        "Action Required: Your 3-Day AURA Free Trial Has Ended — Add Your Free API Key"
        if ended
        else "Your 3-Day AURA Free Trial Ends Soon — Attach Your Free Personal API Key"
    )
    paragraphs = [
        (
            "Your 3-day (72-hour) shared-key free trial in AURA has ended."
            if ended
            else f"You have about {max(1, int(round(hours_left)))} hour(s) left in your 3-day AURA free trial."
        ),
        "To keep building with unlimited speed and zero shared limits, connect your own $0 free personal API key from Google AI Studio or Groq. Your key is encrypted privately to your account only.",
    ]
    bullets = [
        "100% Free Tier: Get an instant API key from Google AI Studio (Gemini) or Groq Cloud.",
        "Zero Shared Limits: Your chats run directly on your own isolated key.",
        "Takes 30 Seconds: Open AURA -> Settings -> API Keys -> Paste & Encrypt.",
    ]
    html_body = _render_aura_html(
        eyebrow="AURA BY LIBERTY · 3-DAY TRIAL REMINDER",
        headline="Attach Your Free Personal API Key",
        greeting=f"Hi {name},",
        body_paragraphs=paragraphs,
        bullets=bullets,
        cta_label="Attach Key in AURA",
        cta_url=APP_URL,
        secondary_cta=("Get Free Gemini Key", "https://aistudio.google.com/app/apikey"),
    )
    text_body = (
        f"Hi {name},\n\n"
        "Your 3-day AURA free trial is ending. Connect your own free Google Gemini (https://aistudio.google.com/app/apikey) or Groq API key inside AURA to continue unlimited.\n\n"
        f"Open AURA: {APP_URL}\n"
    )
    res = send_transactional_email(email, subject, html_body, text_body)
    if res.get("sent"):
        _mark_email_bot_state(int(user_id), settings, "trial_3day_sent_at")
    return res


def send_project_comeback_email(user_id: int, settings: Dict[str, Any], email: str, name: str, project_title: str) -> Dict[str, Any]:
    """Sends a personalized English every-3-days comeback reminder referencing the user's active project."""
    clean_proj = (project_title or "your AURA workspace project").strip()[:80]
    subject = f"Continue building: {clean_proj} in AURA"
    paragraphs = [
        f"You were making great progress on \"{clean_proj}\" inside AURA — your entire chat history, code artifacts, and workspace theme are saved and waiting right where you left off.",
        "Jump back in and let AURA 2.6 Flagship Coder help you finish, audit, and ship it.",
    ]
    html_body = _render_aura_html(
        eyebrow="AURA BY LIBERTY · PROJECT REMINDER",
        headline="Come Back & Keep Building",
        greeting=f"Hi {name},",
        body_paragraphs=paragraphs,
        bullets=[
            f"Active Project: {clean_proj}",
            "All your threads, checkpoints, and custom settings are permanently saved in your account.",
        ],
        cta_label="Resume Your Project",
        cta_url=APP_URL,
    )
    text_body = (
        f"Hi {name},\n\n"
        f"You were building \"{clean_proj}\" in AURA. Come back and finish it — your workspace is saved and ready.\n\n"
        f"Resume now: {APP_URL}\n"
    )
    res = send_transactional_email(email, subject, html_body, text_body)
    if res.get("sent"):
        _mark_email_bot_state(int(user_id), settings, "last_comeback_sent_at", {"last_comeback_project": clean_proj})
    return res


def run_scheduled_email_bot(max_sends: int = 40) -> Dict[str, Any]:
    """Autonomous bot sweep: Welcome (if missed) -> 3-Day Trial Key Reminder -> Every-3-Day Project Comeback."""
    cfg = get_email_bot_config()
    now_ts = time.time()
    users = aura_db.list_all_users_for_admin(limit=500)
    summary = {
        "configured": cfg["configured"],
        "provider": cfg["provider"],
        "from_address": cfg["from_address"],
        "scanned": 0,
        "welcome_sent": 0,
        "trial_key_sent": 0,
        "comeback_sent": 0,
        "skipped": 0,
        "errors": [],
    }
    if not cfg["configured"]:
        summary["note"] = "Set RESEND_API_KEY (free at resend.com) and AURA_EMAIL_FROM in Vercel env vars to activate live email delivery."
        return summary

    total_sent_run = 0
    for row in users:
        if total_sent_run >= max_sends:
            break
        if row.get("is_banned"):
            continue
        uid = int(row.get("id") or 0)
        if not uid:
            continue
        summary["scanned"] += 1
        try:
            settings = json.loads(row.get("settings_json") or "{}")
            if not isinstance(settings, dict):
                settings = {}
        except Exception:
            settings = {}
        prof = settings.get("profile") if isinstance(settings.get("profile"), dict) else {}
        email = str(prof.get("email") or "").strip().lower()
        if not _valid_email(email) or not bool(prof.get("email_updates_opt_in", True)):
            summary["skipped"] += 1
            continue

        eb = settings.get("email_bot") if isinstance(settings.get("email_bot"), dict) else {}
        name = str(prof.get("display_name") or row.get("display_name") or row.get("username") or "Builder").strip()

        # 1. Missed Welcome Email
        if not eb.get("welcome_sent_at"):
            r = maybe_send_welcome_email(uid, email, name)
            if r.get("sent"):
                summary["welcome_sent"] += 1
                total_sent_run += 1
            elif r.get("reason") not in ("already_sent", "not_configured"):
                summary["errors"].append({"user_id": uid, "type": "welcome", "reason": r.get("reason")})
            continue

        # 2. 3-Day Free Trial Key Reminder (once when <= 6h left or expired, and no personal key)
        has_personal_key = bool(settings.get("byok_keys"))
        trial_started = float(settings.get("trial_started_at") or 0)
        if trial_started > 0 and not has_personal_key and not eb.get("trial_3day_sent_at"):
            elapsed = now_ts - trial_started
            hours_left = (THREE_DAYS_SEC - elapsed) / 3600.0
            if hours_left <= 6.0:
                r = send_trial_key_reminder_email(uid, settings, email, name, hours_left)
                if r.get("sent"):
                    summary["trial_key_sent"] += 1
                    total_sent_run += 1
                else:
                    summary["errors"].append({"user_id": uid, "type": "trial_3day", "reason": r.get("reason")})
                continue

        # 3. Every-3-Days Project Comeback Email
        last_touch = float(eb.get("last_comeback_sent_at") or eb.get("welcome_sent_at") or 0)
        if (now_ts - last_touch) >= THREE_DAYS_SEC:
            threads = aura_db.get_user_threads(uid)
            if threads:
                latest_title = str(threads[0].get("title") or "your AURA project").strip()
                r = send_project_comeback_email(uid, settings, email, name, latest_title)
                if r.get("sent"):
                    summary["comeback_sent"] += 1
                    total_sent_run += 1
                else:
                    summary["errors"].append({"user_id": uid, "type": "comeback", "reason": r.get("reason")})
            else:
                summary["skipped"] += 1
        else:
            summary["skipped"] += 1

    return summary


def send_product_update_broadcast(
    title: str,
    summary_text: str,
    highlights: Optional[List[str]] = None,
    max_sends: int = 100,
) -> Dict[str, Any]:
    """Sends a branded English 'New AURA Update Live' email to all opted-in users."""
    cfg = get_email_bot_config()
    clean_title = (title or "").strip()[:120]
    clean_summary = (summary_text or "").strip()[:800]
    if not clean_title or not clean_summary:
        return {"success": False, "error": "Title and update summary are required."}
    if not cfg["configured"]:
        return {
            "success": False,
            "configured": False,
            "error": "Email provider not configured yet. Add RESEND_API_KEY in Vercel Environment Variables to send live emails.",
        }

    clean_hl = [str(x).strip()[:160] for x in (highlights or []) if str(x).strip()][:5]
    users = aura_db.list_all_users_for_admin(limit=500)
    sent = 0
    failed = 0
    seen_emails = set()

    for row in users:
        if sent >= max_sends:
            break
        if row.get("is_banned"):
            continue
        try:
            settings = json.loads(row.get("settings_json") or "{}")
            if not isinstance(settings, dict):
                settings = {}
        except Exception:
            settings = {}
        prof = settings.get("profile") if isinstance(settings.get("profile"), dict) else {}
        email = str(prof.get("email") or "").strip().lower()
        if not _valid_email(email) or email in seen_emails or not bool(prof.get("email_updates_opt_in", True)):
            continue
        seen_emails.add(email)
        name = str(prof.get("display_name") or row.get("display_name") or row.get("username") or "Builder").strip()
        subject = f"New AURA Update: {clean_title}"
        html_body = _render_aura_html(
            eyebrow="AURA BY LIBERTY · PRODUCT UPDATE",
            headline=clean_title,
            greeting=f"Hi {name},",
            body_paragraphs=[clean_summary, "Open AURA now to try the new upgrade live in your workspace."],
            bullets=clean_hl or None,
            cta_label="Check Out the Update",
            cta_url=APP_URL,
        )
        text_body = f"Hi {name},\n\nNew AURA Update: {clean_title}\n\n{clean_summary}\n\nCheck it out: {APP_URL}\n"
        r = send_transactional_email(email, subject, html_body, text_body)
        if r.get("sent"):
            sent += 1
        else:
            failed += 1

    return {
        "success": True,
        "configured": True,
        "provider": cfg["provider"],
        "from_address": cfg["from_address"],
        "sent": sent,
        "failed": failed,
    }


def get_email_bot_admin_summary() -> Dict[str, Any]:
    """Returns Email Bot status and opted-in audience metrics for /admin."""
    cfg = get_email_bot_config()
    users = aura_db.list_all_users_for_admin(limit=500)
    opted_in = 0
    welcome_total = 0
    total_sent = 0
    for row in users:
        if row.get("is_banned"):
            continue
        try:
            settings = json.loads(row.get("settings_json") or "{}")
            if not isinstance(settings, dict):
                settings = {}
        except Exception:
            settings = {}
        prof = settings.get("profile") if isinstance(settings.get("profile"), dict) else {}
        eb = settings.get("email_bot") if isinstance(settings.get("email_bot"), dict) else {}
        if _valid_email(str(prof.get("email") or "")) and bool(prof.get("email_updates_opt_in", True)):
            opted_in += 1
        if eb.get("welcome_sent_at"):
            welcome_total += 1
        total_sent += int(eb.get("total_sent") or 0)
    return {
        "success": True,
        "configured": cfg["configured"],
        "provider": cfg["provider"],
        "from_address": cfg["from_address"],
        "opted_in_users": opted_in,
        "welcome_emails_sent": welcome_total,
        "total_emails_sent": total_sent,
    }
