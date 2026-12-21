import os
import csv
from datetime import datetime
import hmac
from html import escape
from flask import Flask, request, redirect, send_file, send_from_directory, abort, Response

# Put this file in the SAME folder as your website files
# (treasury-transformation.html, styles/, logo2.png, ttr.pdf ...)
SITE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_PATH = os.path.join(SITE_DIR, "ttr.pdf")

# Downloadable guides. The form sends a hidden "guide" field; anything
# unknown falls back to the Treasury Transformation Readiness PDF.
GUIDES = {
    "readiness": (PDF_PATH, "Treasury-Transformation-Readiness.pdf"),
    "uae-treasury-review": (os.path.join(SITE_DIR, "uae-treasury-review-2027.pdf"),
                            "The-UAE-Treasury-Review-2027.pdf"),
}
LEADS_FILE = os.path.join(SITE_DIR, "leads.csv")

app = Flask(__name__, static_folder=None)


# ---------- the form posts here: save email, then download the PDF ----------
@app.post("/get-guide")
def get_guide():
    email = request.form.get("email", "").strip()
    guide = request.form.get("guide", "readiness")
    if guide not in GUIDES:
        guide = "readiness"
    path, download_name = GUIDES[guide]

    if "@" not in email or "." not in email:
        back = (request.referrer or "/treasury-transformation").split("?")[0].split("#")[0]
        return redirect(back + "?sent=error&guide=" + guide + "#dl-" + guide)

    # save the lead
    new_file = not os.path.exists(LEADS_FILE)
    with open(LEADS_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "email", "guide"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), email, guide])

    print("New lead:", email, guide)

    # download the PDF
    return send_file(path, as_attachment=True, download_name=download_name)


# ---------- leads page: /leads  (password = LEADS_PASSWORD env var) ----------
GUIDE_LABELS = {
    "readiness": "Treasury Transformation Readiness",
    "uae-treasury-review": "The UAE Treasury Review 2027",
}


def _authorised():
    """Browser's login box: any username, password must match LEADS_PASSWORD."""
    wanted = os.environ.get("LEADS_PASSWORD", "")
    if not wanted:          # no password set -> page stays locked
        return False
    auth = request.authorization
    given = (auth.password or "") if auth else ""
    return hmac.compare_digest(given.encode(), wanted.encode())


def _locked():
    return Response("Password needed.", 401,
                    {"WWW-Authenticate": 'Basic realm="Merzaai leads"'})


def _read_leads():
    """Return [(date, email, guide)], newest first. Old rows have no guide."""
    rows = []
    if os.path.exists(LEADS_FILE):
        with open(LEADS_FILE, newline="") as f:
            for r in csv.reader(f):
                if len(r) < 2 or r[0].strip().lower() == "date":
                    continue
                guide = r[2].strip() if len(r) > 2 and r[2].strip() else "readiness"
                rows.append((r[0].strip(), r[1].strip(), guide))
    rows.reverse()
    return rows


@app.get("/leads")
def leads():
    if not _authorised():
        return _locked()

    rows = _read_leads()
    pick = request.args.get("guide", "")
    if pick in GUIDE_LABELS:
        rows = [r for r in rows if r[2] == pick]

    counts = {k: sum(1 for r in _read_leads() if r[2] == k) for k in GUIDE_LABELS}

    tabs = ['<a href="/leads"%s>All (%d)</a>' % (
        "" if pick in GUIDE_LABELS else ' class="on"', sum(counts.values()))]
    for k, label in GUIDE_LABELS.items():
        tabs.append('<a href="/leads?guide=%s"%s>%s (%d)</a>' % (
            k, ' class="on"' if pick == k else "", escape(label), counts[k]))

    body = "".join(
        "<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            escape(d), escape(e), escape(GUIDE_LABELS.get(g, g)))
        for d, e, g in rows
    ) or '<tr><td colspan="3" class="empty">No leads yet.</td></tr>'

    page = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>Leads | Merzaai</title>
<style>
body{margin:0;background:#F6F4E8;color:#263F4A;font:15px/1.5 "DM Sans",system-ui,sans-serif}
main{max-width:980px;margin:0 auto;padding:40px 20px}
h1{margin:0 0 4px;font-size:28px;letter-spacing:-.03em}
p.sub{margin:0 0 22px;color:#5B7077}
nav{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}
nav a{padding:8px 14px;border-radius:99px;border:1px solid rgba(38,63,74,.2);color:#263F4A;text-decoration:none;font-weight:600;font-size:13px}
nav a.on{background:#263F4A;color:#F6F4E8}
.card{background:#fff;border-radius:16px;overflow:auto;box-shadow:0 4px 14px rgba(38,63,74,.08)}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:12px 16px;border-bottom:1px solid rgba(38,63,74,.1)}
th{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:#365B6D}
tr:last-child td{border-bottom:0}
.empty{text-align:center;color:#5B7077;padding:30px}
a.dl{display:inline-block;margin-top:16px;color:#365B6D;font-weight:600}
</style></head><body><main>
<h1>Leads</h1><p class="sub">@@COUNT@@ shown &middot; newest first</p>
<nav>@@TABS@@</nav>
<div class="card"><table><thead><tr><th>Date</th><th>Email</th><th>Downloaded</th></tr></thead>
<tbody>@@BODY@@</tbody></table></div>
<a class="dl" href="/leads.csv">Download as CSV</a>
</main></body></html>"""
    page = (page.replace("@@COUNT@@", str(len(rows)))
                .replace("@@TABS@@", "".join(tabs))
                .replace("@@BODY@@", body))

    return Response(page, mimetype="text/html",
                    headers={"Cache-Control": "no-store"})


@app.get("/leads.csv")
def leads_csv():
    if not _authorised():
        return _locked()
    if not os.path.exists(LEADS_FILE):
        abort(404)
    return send_file(LEADS_FILE, as_attachment=True, download_name="leads.csv",
                     mimetype="text/csv", max_age=0)


# ---------- serve the website pages (for local testing) ----------
@app.get("/")
@app.get("/<path:page>")
def site(page="index"):
    if page.endswith("/"):
        page += "index"
    # "treasury-transformation" -> "treasury-transformation.html"
    if "." not in os.path.basename(page) and os.path.exists(os.path.join(SITE_DIR, page + ".html")):
        page += ".html"
    if not os.path.isfile(os.path.join(SITE_DIR, page)) or page.endswith((".py", ".csv")):
        abort(404)
    return send_from_directory(SITE_DIR, page)


if __name__ == "__main__":
    app.run(debug=True, port=5050)