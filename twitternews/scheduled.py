"""
Publish the prepared data posts in scheduled/ on their date, to X and Instagram.

Each post is a folder scheduled/YYYY-MM-DD-slug/ with its images (JPEG, 1080x1350) and post.json:
  {
    "date": "2026-12-16",                    publish on or after this day (Colombia time)
    "images": ["1.jpg", "2.jpg"],            1 image = single post; 2-10 = Instagram carousel
    "x_text": "...",                         X post, no links: X charges $0.20 instead of $0.015
    "instagram_caption": "..."
  }

GitHub runs scheduled workflows late or not at all, so the workflow calls this several times a
day: each run publishes the oldest post that is due and not yet published on a platform, and
records it in scheduled_history.json. Posts more than MAX_DELAY_DAYS late are skipped and reported.

Instagram fetches the images itself from their public URL in this (public) repository, pinned to
the commit being run (GITHUB_SHA).
"""
import json
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

import requests

from twitternews.instagram_publish import GRAPH_URL, _check, publish_container, wait_until_ready
from twitternews.twitter_utils import post_with_images

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUEUE = os.path.join(ROOT, "scheduled")
HISTORY = os.path.join(ROOT, "scheduled_history.json")
COLOMBIA = timezone(timedelta(hours=-5))
MAX_DELAY_DAYS = 2


def today() -> date:
    return datetime.now(COLOMBIA).date()


def load_history() -> Dict[str, Dict[str, str]]:
    try:
        with open(HISTORY, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_history(history: Dict[str, Dict[str, str]]) -> None:
    with open(HISTORY, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


def load_posts() -> List[dict]:
    posts = []
    for slug in sorted(os.listdir(QUEUE)) if os.path.isdir(QUEUE) else []:
        path = os.path.join(QUEUE, slug, "post.json")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            post = json.load(f)
        post["slug"] = slug
        post["date"] = date.fromisoformat(post["date"])
        post["paths"] = [os.path.join(QUEUE, slug, name) for name in post["images"]]
        missing = [p for p in post["paths"] if not os.path.isfile(p)]
        if missing:
            raise FileNotFoundError(f"{slug}: missing images {missing}")
        if not 1 <= len(post["paths"]) <= 10:
            raise ValueError(f"{slug}: needs 1 to 10 images")
        posts.append(post)
    return posts


def image_url(post: dict, name: str) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY", "AldeaAI/TwitterNews")
    ref = os.environ.get("GITHUB_SHA", "main")
    return f"https://raw.githubusercontent.com/{repo}/{ref}/scheduled/{post['slug']}/{name}"


def instagram_post(user_id: str, token: str, urls: List[str], caption: str) -> str:
    """One image, or a carousel of 2-10. Returns the Instagram media id."""
    if len(urls) == 1:
        resp = requests.post(f"{GRAPH_URL}/{user_id}/media",
                             data={"image_url": urls[0], "caption": caption, "access_token": token}, timeout=30)
        _check(resp)
        container = resp.json()["id"]
    else:
        children = []
        for url in urls:
            resp = requests.post(f"{GRAPH_URL}/{user_id}/media",
                                 data={"image_url": url, "is_carousel_item": "true", "access_token": token}, timeout=30)
            _check(resp)
            children.append(resp.json()["id"])
        for child in children:
            wait_until_ready(child, token)
        resp = requests.post(f"{GRAPH_URL}/{user_id}/media",
                             data={"media_type": "CAROUSEL", "children": ",".join(children),
                                   "caption": caption, "access_token": token}, timeout=30)
        _check(resp)
        container = resp.json()["id"]
    wait_until_ready(container, token)
    return publish_container(user_id, token, container)


LINK = re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(co|com|org|net|gov)\b", re.IGNORECASE)


def publish_x(post: dict) -> str:
    # No links on X: a post with a link costs $0.20 instead of $0.015
    if LINK.search(post["x_text"]):
        raise ValueError("x_text contains a link; X posts are published without links")
    return post_with_images(post["x_text"], post["paths"])


def publish_instagram(post: dict) -> Optional[str]:
    user_id, token = os.environ.get("INSTAGRAM_USER_ID"), os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    if not user_id or not token:
        raise RuntimeError("INSTAGRAM_USER_ID or INSTAGRAM_ACCESS_TOKEN not set")
    return instagram_post(user_id, token, [image_url(post, n) for n in post["images"]], post["instagram_caption"])


PLATFORMS = {"x": publish_x, "instagram": publish_instagram}


def check_instagram() -> int:
    """Check the Instagram token without publishing: prints the account it belongs to, or why it fails."""
    user_id, token = os.environ.get("INSTAGRAM_USER_ID"), os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    if not user_id or not token:
        print("[instagram] INSTAGRAM_USER_ID or INSTAGRAM_ACCESS_TOKEN not set")
        return 1
    resp = requests.get(f"{GRAPH_URL}/me", params={"fields": "user_id,username", "access_token": token}, timeout=30)
    if not resp.ok:
        print(f"[instagram] token NOT valid: {resp.status_code} {resp.text}")
        return 1
    me = resp.json()
    match = str(me.get("user_id")) == str(user_id) or str(me.get("id")) == str(user_id)
    print(f"[instagram] token valid for @{me.get('username')}; INSTAGRAM_USER_ID {'matches' if match else 'does NOT match ' + str(me)}")
    return 0 if match else 1


def run(dry_run: bool = False) -> int:
    """Per platform, publish the oldest post that is due and not yet published there. Platforms
    advance independently, so one that fails (an expired token) does not hold back the other."""
    history, now, failed = load_history(), today(), False
    posts = load_posts()
    for platform, publish in PLATFORMS.items():
        due = [p for p in posts if p["date"] <= now and platform not in history.get(p["slug"], {})]
        for post in due:
            late = (now - post["date"]).days
            if late > MAX_DELAY_DAYS:
                print(f"[scheduled] {post['slug']}: {late} days late, not published on {platform}")
                continue
            if dry_run:
                print(f"[scheduled] would publish {post['slug']} on {platform}")
                break
            try:
                history.setdefault(post["slug"], {})[platform] = publish(post)
                save_history(history)
                print(f"[scheduled] {post['slug']} published on {platform}")
            except Exception as e:
                print(f"[scheduled] {post['slug']} failed on {platform}: {e}")
                failed = True
            break  # one post per platform per run
        else:
            print(f"[scheduled] nothing due on {platform}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(check_instagram() if "--check-instagram" in sys.argv else run(dry_run="--dry-run" in sys.argv))
