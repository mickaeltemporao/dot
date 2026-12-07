#!/usr/bin/env python3
import sys
import email
import base64
import re
import urllib.parse
import tempfile
import subprocess
import os
import datetime
import icalendar

def notify(title, msg):
    # In-tmux status bar notification (center display, cross-platform Linux & macOS)
    try:
        text = f"{title}: {msg}"
        subprocess.run(["tmux", "set", "-g", "@notification", text], capture_output=True, check=False)
        subprocess.run(["tmux", "refresh-client", "-S"], capture_output=True, check=False)
        subprocess.run(["tmux", "run-shell", "-b", "sleep 5 && tmux set -gu @notification && tmux refresh-client -S"], capture_output=True, check=False)
    except Exception:
        pass

def open_target(target):
    cmd = 'open' if sys.platform == 'darwin' else 'xdg-open'
    subprocess.run([cmd, target])

def decode_part_text(part):
    payload = part.get_payload(decode=True) or b""
    charset = part.get_content_charset()
    candidates = []
    if charset:
        candidates.append(charset.strip().lower().strip("\"'"))
    candidates.extend(["utf-8", "windows-1252", "iso-8859-15"])
    for enc in candidates:
        try:
            return payload.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return payload.decode("utf-8", errors="replace")


def process_html(msg):
    html_part = None
    cid_map = {}

    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype == "text/html" and html_part is None:
            html_part = part
        cid = part.get("Content-ID")
        if cid:
            clean_cid = cid.strip().strip("<>")
            payload = part.get_payload(decode=True)
            if clean_cid and payload:
                b64 = base64.b64encode(payload).decode("ascii")
                data_uri = f"data:{ctype};base64,{b64}"
                cid_map[clean_cid] = data_uri
                cid_map[urllib.parse.quote(clean_cid, safe="")] = data_uri

    if html_part is None:
        notify("NeoMutt HTML", "No HTML part found in this email.")
        return

    html_text = decode_part_text(html_part)

    # Inline all cid: references so embedded images render in the browser
    if cid_map:
        def _replace_cid(match):
            key = match.group(1)
            return cid_map.get(key) or cid_map.get(urllib.parse.unquote(key)) or match.group(0)

        html_text = re.sub(
            r"""cid:([^\s"'<>)]+)""",
            _replace_cid,
            html_text,
            flags=re.IGNORECASE,
        )

    # Ensure browser decodes our UTF-8 temp file properly
    if not re.search(r"<meta[^>]+charset=", html_text, re.IGNORECASE):
        if re.search(r"<head[^>]*>", html_text, re.IGNORECASE):
            html_text = re.sub(
                r"(<head[^>]*>)",
                r'\1<meta charset="utf-8">',
                html_text,
                count=1,
                flags=re.IGNORECASE,
            )
        else:
            html_text = '<meta charset="utf-8">\n' + html_text

    with tempfile.NamedTemporaryFile(delete=False, suffix=".html", mode="wb") as f:
        f.write(html_text.encode("utf-8", errors="replace"))
        temp_path = f.name
    open_target(temp_path)

def format_gcal_datetime(dt_obj):
    if dt_obj is None:
        return ""
    dt = dt_obj.dt if hasattr(dt_obj, 'dt') else dt_obj
    if isinstance(dt, datetime.datetime):
        if dt.tzinfo is not None:
            # Convert timezone aware to UTC
            dt_utc = dt.astimezone(datetime.timezone.utc)
            return dt_utc.strftime("%Y%m%dT%H%M%SZ")
        else:
            return dt.strftime("%Y%m%dT%H%M%S")
    elif isinstance(dt, datetime.date):
        return dt.strftime("%Y%m%d")
    return ""

def process_gcal(raw_email):
    msg = email.message_from_bytes(raw_email)
    ics_content = None

    for part in msg.walk():
        content_type = part.get_content_type()
        if content_type in ['text/calendar', 'application/ics']:
            payload = part.get_payload(decode=True)
            if payload:
                ics_content = payload
                break

    if not ics_content:
        # Fallback if raw email contains calendar directly
        if b"BEGIN:VCALENDAR" in raw_email:
            start_idx = raw_email.find(b"BEGIN:VCALENDAR")
            end_idx = raw_email.find(b"END:VCALENDAR")
            if start_idx != -1 and end_idx != -1:
                ics_content = raw_email[start_idx:end_idx + len(b"END:VCALENDAR")]

    if not ics_content:
        print("[!] No calendar invite (.ics) found in this email.")
        notify("NeoMutt Calendar", "No .ics calendar invite found in this email.")
        return

    try:
        cal = icalendar.Calendar.from_ical(ics_content)
    except Exception as e:
        print(f"[!] Failed to parse calendar invite: {e}")
        return

    event = None
    for comp in cal.walk('VEVENT'):
        event = comp
        break

    if not event:
        print("[!] No event (VEVENT) found in calendar invite.")
        return

    summary = str(event.get('summary', 'New Event'))
    location = str(event.get('location', '')).strip()
    description = str(event.get('description', '')).strip()
    
    dtstart = event.get('dtstart')
    dtend = event.get('dtend')

    start_str = format_gcal_datetime(dtstart)
    end_str = format_gcal_datetime(dtend)

    if start_str and not end_str:
        # Default to 1 hour duration if end time is missing
        dt = dtstart.dt if hasattr(dtstart, 'dt') else dtstart
        if isinstance(dt, datetime.datetime):
            end_dt = dt + datetime.timedelta(hours=1)
            end_str = format_gcal_datetime(end_dt)
        elif isinstance(dt, datetime.date):
            end_str = start_str

    dates_param = f"{start_str}/{end_str}" if (start_str and end_str) else start_str

    params = {
        'action': 'TEMPLATE',
        'text': summary,
    }
    if dates_param:
        params['dates'] = dates_param
    if location:
        params['location'] = location
    if description:
        # Limit description to 2000 characters to keep URL valid across browsers
        params['details'] = description[:2000]

    gcal_url = "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(params)
    open_target(gcal_url)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(1)

    mode = sys.argv[1]
    raw_email = sys.stdin.buffer.read()

    if mode == '--html':
        msg = email.message_from_bytes(raw_email)
        process_html(msg)
        sys.exit(0)
    elif mode == '--gcal':
        process_gcal(raw_email)
        sys.exit(0)
