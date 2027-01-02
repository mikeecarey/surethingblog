"""The Sunday email: turn the latest Weighing the Week post into a draft in Kit (kit.com).

  python3 weekly_email.py site/data                       make this week's draft, if there isn't one yet
  python3 weekly_email.py site/data --note "Two lines."   make it again with Mike's note at the top
  python3 weekly_email.py site/data --html out.html       only write the email to a file, to look at it

It never sends anything: Mike reads the draft in Kit and presses send there.
Needs KIT_API_KEY in the environment (a V4 key: Kit > Settings > Developer), except with --html.
"""
import argparse, datetime as dt, html, json, os, re, sys, urllib.error, urllib.request
from zoneinfo import ZoneInfo

SITE = "https://surethingblog.com"
API = "https://api.kit.com/v4"

def rich(t):
    """Post text to HTML; **bold** is the only markup in a post."""
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(t, quote=False))

def latest(out):
    with open(os.path.join(out, "posts.json")) as f:
        return next((p for p in json.load(f)["rows"] if p["id"].endswith("-weighing")), None)

def compose(post, note):
    day = dt.date.fromisoformat(post["day"])
    date = f"{day:%B} {day.day}"
    link = f"{SITE}/#{post['id']}"
    p = lambda t: f'<p style="margin:0 0 16px">{t}</p>'
    def items(title, color, xs):
        return (f'<h2 style="margin:24px 0 8px;font-size:18px;color:{color}">{title}</h2>'
                f'<ul style="margin:0 0 16px;padding-left:20px">' + "".join(f'<li style="margin:0 0 6px">{rich(x)}</li>' for x in xs) + "</ul>")
    # A blank line in the note starts a new paragraph
    said = "".join(p(rich(x.strip())) for x in re.split(r"\n\s*\n", note or "") if x.strip())
    if said:
        said += p("Mike") + '<hr style="border:0;border-top:1px solid #dfe2e7;margin:24px 0">'
    texts = [x for x in post["body"] if isinstance(x, str)]
    body = (said + p(rich(texts[0])) + items("The good", "#1a7f4b", post["good"]) + items("The bad", "#c0392b", post["bad"]) +
            "".join(p(rich(x)) for x in texts[1:]) +
            p(f'<a href="{link}">See the graph and the full indicator list</a>') +
            '<p style="margin:24px 0 0;font-size:13px;color:#5d636e">Sure Thing is by Mike Carey, Chicago real estate broker at Fulton Grace Realty. '
            'The list is written automatically from public data; small moves are left out as noise. Nothing here is investment advice. '
            '<a href="{{ unsubscribe_url }}" style="color:#5d636e">Unsubscribe</a></p>')
    return dict(subject=f"The good and the bad, {date}", preview_text=texts[0],
                content=f'<div style="font-family:Georgia,serif;font-size:17px;line-height:1.55;max-width:600px">{body}</div>')

def kit(method, path, data=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(data).encode() if data else None,
                                 headers={"X-Kit-Api-Key": os.environ["KIT_API_KEY"], "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"Kit refused {method} {path}: {e.code} {e.read().decode()[:500]}")

def main():
    a = argparse.ArgumentParser()
    a.add_argument("out"); a.add_argument("--note", default=""); a.add_argument("--html")
    a = a.parse_args()
    post = latest(a.out)
    if not post:
        return print("no Weighing the Week post yet")
    mail = compose(post, a.note)
    if a.html:
        with open(a.html, "w") as f:
            f.write(f'<!DOCTYPE html><meta charset="utf-8"><title>{html.escape(mail["subject"])}</title>{mail["content"]}')
        return print("wrote", a.html, "|", mail["subject"])
    today = dt.datetime.now(ZoneInfo("America/Chicago")).date()
    if (today - dt.date.fromisoformat(post["day"])).days > 2:
        return print("this week's post isn't out yet")
    # The description marks which week a draft is for, so a rerun never makes a second one
    mark = f"Sure Thing weekly {post['day']}"
    old = next((b for b in kit("GET", "/broadcasts?per_page=100")["broadcasts"] if b.get("description") == mark), None)
    if old and not a.note:
        return print("already drafted:", mail["subject"])
    if old and (old.get("send_at") or old.get("status", "draft") != "draft"):
        raise SystemExit("This week's email is already scheduled or sent, so the note was not added.")
    data = dict(mail, description=mark, public=False, send_at=None, published_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), subscriber_filter=[])
    kit("PUT", f"/broadcasts/{old['id']}", data) if old else kit("POST", "/broadcasts", data)
    print("draft updated:" if old else "draft made:", mail["subject"])

main()
