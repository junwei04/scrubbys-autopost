#!/usr/bin/env python3
"""
Proves the Facebook photo post works with the live token, without showing anything to the public:
uploads a set's slides unpublished, makes an UNPUBLISHED Page post with them, reads it back, then deletes all of it.
Usage: python fb_check.py posts/setN     (also run from the "Facebook check" workflow, which uses the repo secrets)
"""
import glob, os, sys

import requests

import facebook_page as fb

post_dir = sys.argv[1].rstrip("/")
page_id, token = os.environ["PAGE_ID"], os.environ["PAGE_TOKEN"]
repo = os.environ.get("GITHUB_REPOSITORY", "junwei04/scrubbys-autopost")
branch = os.environ.get("GITHUB_REF_NAME", "main")
auth = {"Authorization": f"Bearer {token}"}

with open(f"{post_dir}/caption.txt") as f:
    caption = f.read().strip()
urls = [f"https://raw.githubusercontent.com/{repo}/{branch}/{p}" for p in sorted(glob.glob(f"{post_dir}/slide_*.png"))]
assert urls, f"no slides in {post_dir}"

post_id, photo_ids = None, []
ok = False
try:
    post_id, photo_ids = fb.publish(page_id, token, caption, urls, published=False)
    r = requests.get(f"{fb.GRAPH}/{post_id}", params={"fields": "is_published,message,attachments{subattachments}"}, headers=auth, timeout=60)
    got = r.json()
    pictures = len(((got.get("attachments", {}).get("data") or [{}])[0]).get("subattachments", {}).get("data", []))
    visible = fb.already_posted(page_id, token, caption)
    print(f"made post {post_id}: published={got.get('is_published')} pictures={pictures}/{len(urls)} "
          f"caption_matches={got.get('message') == caption} shows_on_page={visible}")
    ok = got.get("is_published") is False and pictures == len(urls) and got.get("message") == caption and not visible
finally:
    for obj in ([post_id] if post_id else []) + photo_ids:
        # deleting the post takes its photos with it, so only delete what is still there
        if requests.get(f"{fb.GRAPH}/{obj}", params={"fields": "id"}, headers=auth, timeout=60).status_code != 200:
            print(f"  already gone: {obj}")
            continue
        d = requests.delete(f"{fb.GRAPH}/{obj}", headers=auth, timeout=60)
        print(f"  removed {obj}: {d.status_code} {d.text[:120]}")

print("FACEBOOK CHECK PASSED" if ok else "FACEBOOK CHECK FAILED")
sys.exit(0 if ok else 1)
