import os
import csv
from datetime import datetime
from flask import Flask, request, redirect, send_file, send_from_directory, abort

# Put this file in the SAME folder as your website files
# (treasury-transformation.html, styles/, logo2.png, ttr.pdf ...)
SITE_DIR = os.path.dirname(os.path.abspath(__file__))
PDF_PATH = os.path.join(SITE_DIR, "ttr.pdf")
LEADS_FILE = os.path.join(SITE_DIR, "leads.csv")

app = Flask(__name__, static_folder=None)


# ---------- the form posts here: save email, then download the PDF ----------
@app.post("/get-guide")
def get_guide():
    email = request.form.get("email", "").strip()

    if "@" not in email or "." not in email:
        back = (request.referrer or "/treasury-transformation").split("?")[0].split("#")[0]
        return redirect(back + "?sent=error#download")

    # save the lead
    new_file = not os.path.exists(LEADS_FILE)
    with open(LEADS_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["date", "email"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), email])

    print("New lead:", email)

    # download the PDF
    return send_file(PDF_PATH, as_attachment=True,
                     download_name="Treasury-Transformation-Readiness.pdf")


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