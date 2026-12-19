"""Shared page renderer for the NetBox Discovery DirectAdmin plugin (stdlib only)."""
import html, os, sys
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import frameworks

def esc(v):
    return html.escape(str(v), quote=True)

def _table(headers, rows):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="list"><tr>{head}</tr>{body or "<tr><td colspan=%d>None found</td></tr>" % len(headers)}</table>'

def platform_rows():
    found = {p["source"]: p for p in frameworks.detect_platforms()}
    rows = []
    for key, label in (("directadmin", "DirectAdmin"), ("docker", "Docker"), ("podman", "Podman")):
        p = found.get(key)
        rows.append([label, "Detected" if p else "Not installed", p["version"] if p else "", p["status"] if p else ""])
    return rows

def render(level, user=None):
    """level: admin | reseller | user. Non-admin levels only scan the calling account."""
    users = None if level == "admin" else {user}
    sites = frameworks.scan_directadmin("/home", users) if frameworks.DA_ROOT.exists() or level == "user" else []
    print("<h2>NetBox Discovery</h2>")
    if level == "admin":
        print("<h3>Hosting platform</h3>")
        print(_table(["Component", "Status", "Version", "Service"], platform_rows()))
    print("<h3>Detected frameworks</h3>")
    print(_table(["Framework", "Version", "Account", "Domain", "Path"],
                 [[s["metadata"]["framework"], s["version"] or "unknown", s["metadata"]["da_user"],
                   s["metadata"]["domain"], s["metadata"]["path"]] for s in sites]))
    print(f"<p>{len(sites)} installation(s) found. Detection is read-only; no site code is executed.</p>")
