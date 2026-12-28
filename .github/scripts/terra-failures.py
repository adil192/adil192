import json
import os
import urllib.request

from typing import List, Optional
from xml.sax.saxutils import escape

API = "https://api.github.com/repos/terrapkg/packages/actions"

# A dictionary mapping a package name to its path
MY_PACKAGES: dict[str, str] = {
    "shatter-shell": "desktops/gnome/gnome-shell-extension-shatter-shell",
}

# HTTP auth headers
HEADERS = {}
GH_TOKEN = os.environ.get('GH_TOKEN')
if GH_TOKEN:
    HEADERS["Authorization"] = f"Bearer {GH_TOKEN}"
else:
    print('Warning: GH_TOKEN not supplied. You may run into rate limits.')

# Returns the json parsed response from an api path
def get(path: str):
    req = urllib.request.Request(API + path, headers=HEADERS)
    with urllib.request.urlopen(req) as r:
        return json.load(r)

entries: List[str] = []
feed_updated: Optional[str] = None

runs = get("/workflows/autobuild.yml/runs?status=failure&per_page=100")
for run in runs["workflow_runs"]:
    # Only watch rawhide, since the others are just duplicates
    run_branch: str = run['head_branch']
    if run_branch != "frawhide":
        continue

    # e.g. "bump: gnome-shell-extension-shatter-shell"
    run_title: str = run['display_title']
    if not any(package in run_title for package in MY_PACKAGES):
        continue

    run_id: int = run['id']
    jobs = get(f"/runs/{run_id}/jobs?per_page=100")

    for job in jobs["jobs"]:
        job_conclusion: str = job["conclusion"]
        if job_conclusion != "failure":
            continue

        # e.g. "build / build (anda/desktops/gnome/gnome-shell-extension-shatter-shell/pkg, aarch64, 43)"
        job_name: str = job["name"]
        if not job_name.startswith("build / build"):
            continue
        if not any(path in job_name for path in MY_PACKAGES.keys()):
            continue

        if feed_updated is None: feed_updated = job['completed_at']

        entries.append(f"""
<entry>
    <id>{job['id']}_{run_id}</id>
    <title>Failed {escape(job_name)}</title>
    <link href="{job['html_url']}" />
    <published>{job['created_at']}</published>
    <updated>{job['completed_at']}</updated>
</entry>
""")


if feed_updated is None: feed_updated = "1970-01-01T00:00:00Z"
xml = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
    <id>urn:adil192-terra-failures</id>
    <title>Terra build failures</title>
    <author><name>adil192</name></author>
    <updated>{feed_updated}</updated>
    {"".join(entries)}
</feed>"""

os.makedirs("public", exist_ok=True)
with open("public/feed.xml", "w") as f:
    f.write(xml)
