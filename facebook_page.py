#!/usr/bin/env python3
"""
Facebook Page side of the photo posts, shared by post_carousel.py, watchdog.py and fb_check.py.

Approved by Jun Wei 2026-12-27: photo posts go to the Page from Set 68 on. Older sets stay off Facebook.
The token is sent in a header so it can never appear in a URL, a log line or an error message.
"""
import json, os

import requests

GRAPH = "https://graph.facebook.com/v21.0"
FB_FROM_UTC = "2026-12-28T00:00:00"
CAPTION_MATCH_LEN = 60
REPO_DIR = os.path.dirname(os.path.abspath(__file__))


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def wanted(post_dir, manifest_path=None):
    """True only for a photo set booked in the manifest from FB_FROM_UTC on. Anything not in the manifest gets False,
    so an old set that is run again by hand (or by a yearly cron) can never be dumped on the Page."""
    with open(manifest_path or os.path.join(REPO_DIR, "schedule_manifest.json")) as f:
        entries = json.load(f)
    return any(e["dir"].rstrip("/") == post_dir.rstrip("/") and e["script"] == "post_carousel.py"
               and e["scheduled_utc"] >= FB_FROM_UTC for e in entries)


def already_posted(page_id, token, caption):
    """Raises if the Page cannot be read: not knowing is not the same as not posted."""
    r = requests.get(f"{GRAPH}/{page_id}/posts", params={"fields": "message", "limit": 25}, headers=_auth(token), timeout=60)
    if r.status_code != 200:
        raise RuntimeError(f"could not read the Page: {r.status_code} {r.text[:200]}")
    needle = caption[:CAPTION_MATCH_LEN]
    return any((p.get("message") or "").startswith(needle) for p in r.json().get("data", []))


def publish(page_id, token, caption, image_urls, published=True):
    """Upload every slide unpublished, then make ONE Page post that carries them all. Returns (post_id, photo_ids).
    published=False leaves the post invisible to the public (used by fb_check.py to prove the permission works)."""
    photo_ids = []
    for i, url in enumerate(image_urls, 1):
        r = requests.post(f"{GRAPH}/{page_id}/photos", data={"url": url, "published": "false"}, headers=_auth(token), timeout=120)
        if r.status_code != 200:
            raise RuntimeError(f"slide {i} upload: {r.status_code} {r.text[:300]}")
        photo_ids.append(r.json()["id"])
    data = {"message": caption}
    if not published:
        data["published"] = "false"
    for i, photo_id in enumerate(photo_ids):
        data[f"attached_media[{i}]"] = json.dumps({"media_fbid": photo_id})
    r = requests.post(f"{GRAPH}/{page_id}/feed", data=data, headers=_auth(token), timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"page post: {r.status_code} {r.text[:300]}")
    return r.json()["id"], photo_ids
