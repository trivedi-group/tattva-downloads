"""
Writes the What's new list of a release on its page. Run by .github/workflows/release-notes.yml when a release is published.

The list is the file whats_new.json that is packed in every Tattvā app. It is read from the first app file of the release that holds it. Text
that is already on the page is kept, and only the What's new part at its end is written again. The app files are never changed.
"""
import json
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

NAME = "whats_new.json"
HEAD = "## What's new"
PARTS = (("features", "New features"), ("fixes", "Bug fixes"))
NOTE = "Tattvā needs a licence file from the Trivedi Lab before it will run. It contains no readable source code."
KINDS = (".zip", ".tar.gz", ".dmg")            # the quickest to open first


def packed(path):
    """The list inside one app file, or None when it holds none."""
    path = str(path)
    if path.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.rsplit("/", 1)[-1] == NAME:
                    return json.loads(z.read(n).decode("utf-8"))
    elif path.endswith(".tar.gz"):
        with tarfile.open(path) as t:
            for m in t:
                if m.isfile() and m.name.rsplit("/", 1)[-1] == NAME:
                    return json.loads(t.extractfile(m).read().decode("utf-8"))
    elif path.endswith(".dmg"):
        # The app also holds a link with the same name in another folder, so the full path is asked for.
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(["7z", "e", "-y", "-o" + d, path, "Tattva/Tattva.app/Contents/Resources/" + NAME], stdout=subprocess.DEVNULL)
            f = Path(d) / NAME
            if f.is_file():
                return json.loads(f.read_text(encoding="utf-8"))
    return None


def section(notes, version):
    """The What's new part for this version, or an empty text when the list has no line for it."""
    rel = next((r for r in notes.get("releases", []) if r["version"] == version), None)
    out = []
    for part, title in PARTS:
        if rel and rel.get(part):
            out += ["", "### " + title, ""] + ["* " + x["text"] for x in rel[part]]
    return "\n".join([HEAD + " in Tattvā " + version] + out) if out else ""


def page(body, part, version):
    """The whole text of the page. What the owner wrote stays, an older What's new part is replaced."""
    kept = (body or "").replace("\r\n", "\n").split(HEAD)[0].strip()
    return (kept or ("This is a beta release. " if "beta" in version else "") + NOTE) + "\n\n" + part + "\n"


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def main(tag):
    version = tag.removeprefix("v")
    rel = json.loads(gh("release", "view", tag, "--json", "body,assets"))
    names = sorted((a["name"] for a in rel["assets"] if a["name"].endswith(KINDS)), key=lambda n: next(i for i, k in enumerate(KINDS) if n.endswith(k)))
    for n in names:
        with tempfile.TemporaryDirectory() as d:
            gh("release", "download", tag, "--pattern", n, "--dir", d)
            notes = packed(Path(d) / n)
        part = section(notes, version) if notes else ""
        if part:
            with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8") as f:
                f.write(page(rel["body"], part, version))
                f.flush()
                gh("release", "edit", tag, "--notes-file", f.name)
            print("The What's new list of " + version + " is on the release page, read from " + n + ".")
            return 0
        print(n + " holds no What's new list for " + version + ".")
    print("::error::No app file of this release holds a What's new list for " + version + ", so the page was left as it is. Add the app files and run this again from the Actions tab.")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
