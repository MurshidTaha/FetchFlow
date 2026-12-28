"""Bounded website link discovery, file synchronization and release metadata."""
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urldefrag
import hashlib
import os
import requests

from engine import direct_download, direct_info, valid_url, Paused

VERSION = "1.4.0"
RELEASE_API = "https://api.github.com/repos/MurshidTaha/FetchFlow/releases/latest"
DEFAULT_TYPES = ".pdf,.zip,.7z,.docx,.xlsx,.pptx,.jpg,.jpeg,.png,.webp,.mp4,.webm"

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        for key in ("href", "src"):
            if key in attributes and attributes[key]:
                self.urls.append(attributes[key])

def discover(start, extensions, *, max_pages=25, max_depth=2, stop=None):
    """Find matching file links while visiting only pages on the starting origin."""
    if not valid_url(start) or urlsplit(start).scheme not in ('http','https'):
        raise ValueError("Enter an HTTP(S) website URL.")
    origin = urlsplit(start).netloc.lower()
    extensions = {part.strip().lower().lstrip(".") for part in extensions.split(",") if part.strip()}
    pending = deque([(urldefrag(start)[0], 0)])
    visited, files = set(), set()
    with requests.Session() as session:
        while pending and len(visited) < max_pages:
            if stop and stop.is_set():
                raise Paused()
            url, depth = pending.popleft()
            if url in visited:
                continue
            visited.add(url)
            try:
                with session.get(url, stream=True, timeout=(8, 15), allow_redirects=False) as response:
                    if 300 <= response.status_code < 400:
                        target = urljoin(url, response.headers.get("Location", ""))
                        if urlsplit(target).netloc.lower() == origin:
                            pending.append((target, depth))
                        continue
                    response.raise_for_status()
                    if "text/html" not in response.headers.get("Content-Type", "").lower():
                        continue
                    data = bytearray()
                    for chunk in response.iter_content(65536):
                        if stop and stop.is_set():
                            raise Paused()
                        data.extend(chunk)
                        if len(data) > 2_000_000:
                            break
                    parser = Links()
                    parser.feed(data.decode(response.encoding or "utf-8", errors="replace"))
            except requests.RequestException:
                continue
            for link in parser.urls:
                target = urldefrag(urljoin(url, link))[0]
                if not valid_url(target) or urlsplit(target).netloc.lower() != origin:
                    continue
                suffix = Path(urlsplit(target).path).suffix.lower().lstrip(".")
                if suffix in extensions:
                    files.add(target)
                elif depth < max_depth and (not suffix or suffix in {"html", "htm", "php", "aspx"}):
                    pending.append((target, depth + 1))
    return sorted(files)

def synchronize(job, stop, emit):
    """Refresh a previously downloaded file, preserving the last good copy on failure."""
    from credentials import http_auth
    info = direct_info(job["url"],http_auth(job.get('credential')))
    signature = [info["etag"], info["size"]]
    previous = Path(job["output"]) if job.get("output") else None
    if previous and previous.is_file() and info["etag"] and signature == job.get("sync_signature"):
        emit({"sync_signature": signature})
        return str(previous)
    fresh = Path(direct_download(job, stop, emit))
    if previous and previous.is_file() and previous.parent.resolve() == Path(job["folder"]).resolve():
        os.replace(fresh, previous)
        fresh = previous
    emit({"sync_signature": signature})
    return str(fresh)

def release_info(session=requests):
    response = session.get(RELEASE_API, timeout=15)
    response.raise_for_status()
    release = response.json()
    tag = release["tag_name"].lstrip("v")
    if tuple(map(int, tag.split("."))) <= tuple(map(int, VERSION.split("."))):
        return None
    for asset in release.get("assets", []):
        if asset["name"] == "FetchFlow-Setup.exe" and asset.get("digest", "").startswith("sha256:"):
            return {"version": tag, "url": asset["browser_download_url"], "digest": asset["digest"].split(":", 1)[1], "size": asset["size"]}
    return None

def fetch_update(info, directory, session=requests):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / "FetchFlow-Setup.exe"
    partial = output.with_suffix(".partial")
    digest = hashlib.sha256()
    size = 0
    try:
        with session.get(info["url"], stream=True, timeout=(10, 60)) as response:
            response.raise_for_status()
            with partial.open("wb") as file:
                for chunk in response.iter_content(1024 * 1024):
                    file.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        if size != info["size"] or digest.hexdigest() != info["digest"]:
            raise RuntimeError("Update integrity verification failed.")
        os.replace(partial, output)
        return str(output)
    finally:
        partial.unlink(missing_ok=True)
