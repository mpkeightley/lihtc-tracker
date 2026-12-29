"""Prepare a tracker release, check its public files, or publish an approved merge."""

import argparse
import calendar
import json
import os
import re
import subprocess
from datetime import date
from pathlib import Path

REPO = "mpkeightley/lihtc-tracker"
LOG = Path("CHANGELOG.md")
CITATION = Path("CITATION.cff")
PAGE = Path("web/data-notes.html")
FILES = [str(path) for path in (LOG, CITATION, PAGE)]
VERSION = r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)"
MONTHS = list(calendar.month_name)


def run(*command, stdin=None):
    return subprocess.run(command, input=stdin, stdout=subprocess.PIPE,
                          encoding="utf-8", check=True).stdout.strip()


def api(path, *options):
    return json.loads(run("gh", "api", f"repos/{REPO}/{path}", *options))


def number(version):
    if not re.fullmatch(VERSION, version, re.ASCII):
        raise ValueError("Use a version like 1.2.0")
    return tuple(map(int, version.split(".")))


def latest_entry(log):
    sections = re.split(r"^## ", log, flags=re.M)
    title, _, body = sections[1].partition("\n")
    if not title.startswith("v"):
        raise ValueError("Expected a changelog heading like ## v1.1.0 — December 29, 2026")
    version, _, stamp = title[1:].partition(" — ")
    month, day, year = stamp.replace(",", "").split()
    released = date(int(year), MONTHS.index(month), int(day))
    previous = sections[2].split()[0].removeprefix("v") if len(sections) > 2 else None
    if number(version) <= (number(previous) if previous else ()) or not body.strip():
        raise ValueError("Expected a newer version with release notes")
    return version, released, body.strip(), previous


def replace_one(pattern, replacement, text):
    result, count = re.subn(pattern, replacement, text, flags=re.M)
    if count != 1:
        raise ValueError(f"Expected one match for {pattern}")
    return result


def render(version, released, citation, page):
    citation = replace_one(r'^version: .*$', f'version: "{version}"', citation)
    citation = replace_one(r'^date-released: .*$', f'date-released: {released}', citation)
    stamp = f'{MONTHS[released.month]} {released.year}'
    line = f'<p>Version {version} · <time datetime="{released:%Y-%m}">{stamp}</time></p>'
    return citation, replace_one(r'<p>Version .*?</time></p>', line, page)


def check(branch=""):
    entry = latest_entry(LOG.read_text(encoding="utf-8"))
    version, released = entry[:2]
    files = CITATION.read_text(encoding="utf-8"), PAGE.read_text(encoding="utf-8")
    if render(version, released, *files) != files:
        raise ValueError("Data Notes or CITATION.cff disagrees with CHANGELOG.md")
    if branch.startswith("release/") and branch != f"release/v{version}":
        raise ValueError("The release branch and version disagree")
    return entry


def changes(previous):
    history = run("git", "log", "--first-parent", "--reverse", "--format=%s%x00%b%x00",
                  f"v{previous}..HEAD").split("\0")
    bullets = []
    for subject, body in zip(history[::2], history[1::2]):
        subject = subject.strip()
        if subject.startswith("Merge pull request #") and body.strip():
            subject = body.strip().splitlines()[0]
        bullets.append("- " + subject)
    if not bullets:
        raise ValueError("No changes since the last release")
    return "\n".join(bullets)


def prepare(version, open_pr, codex):
    previous, _, _, _ = check()
    if number(version) <= number(previous):
        raise ValueError("Choose a newer version")
    branch = f"release/v{version}"
    if open_pr:
        remote = run("git", "remote", "get-url", "--push", "origin").removesuffix(".git")
        if remote not in (f"https://github.com/{REPO}", f"git@github.com:{REPO}"):
            raise ValueError("Expected the tracker repository as origin")
        run("git", "fetch", "origin", "main", "--tags")
        if (run("git", "branch", "--show-current") != "main"
                or run("git", "rev-parse", "HEAD") != run("git", "rev-parse", "origin/main")
                or run("git", "status", "--porcelain", "--untracked-files=no")):
            raise ValueError("Start on current main with no tracked edits")
        if api("releases/latest")["tag_name"] != f"v{previous}":
            raise ValueError("Check the previous GitHub release before continuing")
    notes = changes(previous)
    today = date.today()
    title = f"Release {version} ({today})"
    heading = f"## v{version} — {MONTHS[today.month]} {today.day}, {today.year}"
    log = LOG.read_text(encoding="utf-8").replace("## v", f"{heading}\n\n{notes}\n\n## v", 1)
    citation, page = render(version, today, CITATION.read_text(encoding="utf-8"),
                            PAGE.read_text(encoding="utf-8"))
    if open_pr:
        run("git", "switch", "-c", branch)
    for path, content in zip((LOG, CITATION, PAGE), (log, citation, page)):
        path.write_text(content, encoding="utf-8", newline="\n")
    check(branch)
    print(heading, notes, sep="\n\n")
    if not open_pr:
        return
    credit = "Co-authored-by: Codex <codex@openai.com>"
    run("git", "add", "--", *FILES)
    run("git", "commit", "-m", title, *(["-m", credit] if codex else []))
    message = run("git", "log", "-1", "--format=%B")
    if codex and (message.lower().count("co-authored-by: codex") != 1
                  or not message.endswith("\n\n" + credit)):
        raise ValueError("Check the Codex credit before pushing")
    body = f"Merging this proposal publishes v{version} after the tracker checks pass.\n\n{notes}"
    if codex:
        body += "\n\nCodex helped prepare the release notes and version updates."
    run("git", "push", "-u", "origin", branch)
    print(run("gh", "pr", "create", "--repo", REPO, "--base", "main", "--head", branch,
              "--title", title, "--body-file", "-", stdin=body))


def publish():
    owner = REPO.split("/")[0]
    required = {"GITHUB_REPOSITORY": REPO, "GITHUB_EVENT_NAME": "push",
                "GITHUB_REF": "refs/heads/main", "GITHUB_ACTOR": owner,
                "GITHUB_TRIGGERING_ACTOR": owner}
    if any(os.getenv(key) != value for key, value in required.items()):
        raise ValueError("Expected the repository owner's push to main")
    sha = os.environ["GITHUB_SHA"]
    if run("git", "rev-parse", "HEAD") != sha:
        raise ValueError("Expected the tested revision")
    version, released, notes, previous = check()
    tag = f"v{version}"
    matches = [pr for pr in api(f"commits/{sha}/pulls")
               if pr["merge_commit_sha"] == sha and pr["merged_at"]
               and pr["base"]["ref"] == "main" and pr["head"]["ref"] == f"release/{tag}"
               and (pr["head"]["repo"] or {}).get("full_name") == REPO]
    if len(matches) != 1:
        print("No matching release proposal was merged. Skipping publication.")
        return
    pr = api(f"pulls/{matches[0]['number']}")
    if pr["merged_by"]["login"] != owner or pr["merge_commit_sha"] != sha:
        raise ValueError("Only the owner's merge can publish a release")
    latest = api("releases/latest")
    if latest["tag_name"] == tag and api(f"commits/{tag}")["sha"] == sha:
        print(f"{tag} is already published at this revision.")
        return
    if latest["tag_name"] != f"v{previous}":
        raise ValueError("The preceding release does not match GitHub")
    if any(ref["ref"] == f"refs/tags/{tag}" for ref in api(f"git/matching-refs/tags/{tag}")):
        raise ValueError(f"{tag} already exists. Check it manually.")
    release = api("releases", "-f", f"tag_name={tag}", "-f", f"target_commitish={sha}",
                  "-f", f"name=Release {version} ({released})", "-f", f"body={notes}")
    if release["draft"] or api(f"commits/{tag}")["sha"] != sha:
        raise ValueError("Verify the release and tag on GitHub")
    print(release["html_url"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    proposal = commands.add_parser("prepare")
    proposal.add_argument("version", type=lambda v: v.removeprefix("v"))
    proposal.add_argument("--open-pr", action="store_true")
    proposal.add_argument("--codex", action="store_true", help="Credit Codex for assisted proposals")
    commands.add_parser("check")
    commands.add_parser("publish")
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.version, args.open_pr, args.codex)
    elif args.command == "check":
        print("Checked v" + check(os.getenv("GITHUB_HEAD_REF", ""))[0])
    else:
        publish()
