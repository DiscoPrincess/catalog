#!/usr/bin/env python3
"""Import only the two explicitly supplied, publicly playable Treblo recordings."""
import hashlib
import html
import json
import os
import shutil
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "catalog.json"
OUT = ROOT / "assets" / "audio"
MAX_BYTES = 40 * 1024 * 1024
SONGS = {
    "GL-0001": "6774e6d1-06cb-4cf1-898e-59c75e19fce5",
    "GL-0002": "0bbc47a6-2d6d-49ac-936d-62ed37466881",
}

def allowed(url):
    p = urllib.parse.urlparse(url)
    host = p.hostname or ""
    return p.scheme == "https" and not p.username and not p.password and any(host == d or host.endswith("." + d) for d in ("treblo.com", "sonauto.ai"))

def ogg_url(url):
    return allowed(url) and urllib.parse.urlparse(url).path.lower().endswith(".ogg")

def extract_urls(value):
    value = html.unescape(value).replace("\\/", "/").replace("\\u002F", "/").replace("\\u0026", "&")
    return [u for u in re.findall(r'https://[^\s"\'<>\\]+', value) if ogg_url(u)]

def matching_record_urls(obj, sid):
    found = []
    if isinstance(obj, dict):
        if any(isinstance(v, str) and v == sid for k, v in obj.items() if k.lower() in ("id", "uuid", "song_id", "songid", "public_id", "publicid")):
            found += extract_urls(json.dumps(obj))
        for v in obj.values():
            if isinstance(v, (dict, list)):
                found += matching_record_urls(v, sid)
    elif isinstance(obj, list):
        for v in obj:
            found += matching_record_urls(v, sid)
    return found

def distinct(urls):
    return list(dict.fromkeys(u for u in urls if allowed(u)))

def fetch_audio(url, page_url, context, dest):
    if not allowed(url):
        raise ValueError("Non-Treblo audio URL")
    response = context.request.get(url, headers={"Referer": page_url}, timeout=30000)
    if not response.ok or not allowed(response.url):
        raise ValueError("Public audio request unsuccessful")
    data = response.body()
    if not data.startswith(b"OggS") or not 1024 < len(data) <= MAX_BYTES:
        raise ValueError("Response is not a valid-sized OGG")
    temp = dest.with_suffix(".tmp.ogg")
    temp.write_bytes(data)
    return validate_audio(temp, data)

def validate_audio(temp, data):
    if not data.startswith(b"OggS") or not 1024 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid local OGG file")
    try:
        info = subprocess.check_output(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(temp)], text=True, timeout=30)
        metadata = json.loads(info)
        streams = metadata.get("streams", [])
        if not any(s.get("codec_type") == "audio" for s in streams):
            raise ValueError("Missing audio stream")
        duration = float(metadata.get("format", {}).get("duration", 0))
        if duration < 10:
            raise ValueError("Unexpectedly short recording")
        subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(temp), "-f", "null", "-"], check=True, timeout=60, capture_output=True)
        return temp, data, duration
    except Exception:
        temp.unlink(missing_ok=True)
        raise

def resolve_track(browser, track, sid):
    page_url = track["preview"]["url"]
    if page_url != "https://treblo.com/song/" + sid:
        raise ValueError("Unexpected source page")
    context = browser.new_context(accept_downloads=False)
    page = context.new_page()
    strong = []
    played = []
    after_click = False
    def response_handler(res):
        try:
            u = res.url
            if not allowed(u) or not res.ok:
                return
            ct = res.headers.get("content-type", "").lower()
            if ogg_url(u) and sid in u:
                strong.append(u)
            if (ogg_url(u) or "audio/ogg" in ct) and after_click:
                played.append(u)
            if "json" in ct and res.request.resource_type in ("xhr", "fetch"):
                if int(res.headers.get("content-length", "0") or "0") > 2000000:
                    return
                try:
                    obj = res.json()
                    strong.extend(matching_record_urls(obj, sid))
                    if sid in u:
                        found = distinct(extract_urls(json.dumps(obj)))
                        if len(found) == 1:
                            strong.extend(found)
                except Exception:
                    pass
        except Exception:
            pass
    page.on("response", response_handler)
    try:
        direct = os.environ.get(track["id"].replace("-", "_") + "_URL", "").strip()
        if direct:
            if not ogg_url(direct):
                raise ValueError("Provide a public Treblo or Sonauto HTTPS .ogg URL")
            dest = OUT / (track["id"] + ".ogg")
            temp, data, duration = fetch_audio(direct, page_url, context, dest)
            return temp, dest, hashlib.sha256(data).hexdigest(), round(duration, 2), len(data)
        res = page.goto(page_url, wait_until="domcontentloaded", timeout=25000)
        if res is None or res.status >= 400 or not allowed(page.url):
            raise ValueError("Song page inaccessible (HTTP " + str(res.status if res else "unknown") + ")")
        page.wait_for_timeout(2000)
        markup = page.content()
        strong.extend(u for u in extract_urls(markup) if sid in u)
        for tag in page.locator("meta[property='og:audio'],meta[property='og:audio:url'],meta[property='og:audio:secure_url'],meta[name='twitter:player:stream']").all():
            u = tag.get_attribute("content") or ""
            if allowed(u):
                strong.append(u)
        for tag in page.locator("script[type='application/json'],script[type='application/ld+json']").all():
            try:
                strong.extend(matching_record_urls(json.loads(tag.text_content() or "{}"), sid))
            except Exception:
                pass
        urls = distinct(strong)
        if not urls:
            # One isolated public song page. Click its explicit play control only if unambiguous.
            controls = page.get_by_role("button", name=re.compile(r"^play(?:\s+(?:song|track|preview|audio))?$", re.I))
            if controls.count() == 1:
                after_click = True
                controls.first.click(timeout=5000)
                page.wait_for_timeout(4000)
            sources = page.locator("audio").evaluate_all("(els)=>els.flatMap(e=>[e.currentSrc,e.getAttribute('src'),...Array.from(e.querySelectorAll('source')).map(s=>s.src)]).filter(Boolean)")
            urls = distinct(strong)
            if not urls:
                public_sources = distinct(u for u in sources if ogg_url(u))
                clicked_sources = distinct(played)
                if len(public_sources) == 1 and (after_click or len(sources) == 1):
                    urls = public_sources
                elif after_click and len(clicked_sources) == 1:
                    urls = clicked_sources
        if not urls:
            raise ValueError("No unambiguous public OGG playback URL found")
        if len(urls) > 1:
            keyed = [u for u in urls if sid in u]
            if len(keyed) == 1:
                urls = keyed
            else:
                raise ValueError("Multiple audio candidates; refusing to import an unrelated song")
        dest = OUT / (track["id"] + ".ogg")
        temp, data, duration = fetch_audio(urls[0], page_url, context, dest)
        # Keep public source page, not possibly expiring media signatures.
        return temp, dest, hashlib.sha256(data).hexdigest(), round(duration, 2), len(data)
    finally:
        context.close()

def main():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for track in catalog["tracks"]:
                    tid = track["id"]
                    if tid not in SONGS:
                        continue
                    dest = OUT / (tid + ".ogg")
                    if dest.exists() and track["preview"].get("verified") and track["preview"].get("local_audio") == "assets/audio/" + tid + ".ogg":
                        print(tid + ": existing verified local audio retained")
                        continue
                    if dest.exists():
                        temp = dest.with_suffix(".tmp.ogg")
                        shutil.copyfile(dest, temp)
                        temp, data, duration = validate_audio(temp, temp.read_bytes())
                        result = (temp, dest, hashlib.sha256(data).hexdigest(), round(duration, 2), len(data))
                    else:
                        result = resolve_track(browser, track, SONGS[tid])
                    results.append((track, result))
                    print(tid + ": public OGG validated, " + str(result[4]) + " bytes; " + str(result[3]) + " seconds")
            finally:
                browser.close()
        existing_hashes = {hashlib.sha256((OUT / (t["id"] + ".ogg")).read_bytes()).hexdigest() for t in catalog["tracks"] if t["id"] in SONGS and (OUT / (t["id"] + ".ogg")).exists() and t["preview"].get("verified")}
        new_hashes = [r[2] for _,r in results]
        if len(new_hashes) != len(set(new_hashes)) or any(h in existing_hashes for h in new_hashes):
            raise ValueError("Both songs resolved to the same audio; import aborted")
        for track, (temp, dest, sha, duration, size) in results:
            temp.replace(dest)
            track["duration_seconds"] = duration
            track["preview"].update(local_audio=dest.relative_to(ROOT).as_posix(), verified=True, playback="local-ogg", format="ogg", import_status="imported", sha256=sha, size_bytes=size)
        if results:
            CATALOG.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    finally:
        for path in OUT.glob("*.tmp.ogg"):
            path.unlink(missing_ok=True)
    return 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        # Do not log full URLs or expiring download tokens.
        message = re.sub(r"https?://\S+", "[URL omitted]", str(e).split("\n")[0])[:200]
        print("Import incomplete:", type(e).__name__, message, file=sys.stderr)
        sys.exit(1)
