import html
import io
import json
import os
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup


_LINKEDIN_ACCESS_ERROR = (
    "LinkedIn blocked automated access for this URL—please paste the post text directly."
)


def fetch_linkedin_post(url: str) -> str:
    """Fetch a public LinkedIn post's text from its page metadata or JSON-LD."""
    invalid_url_error = "Please provide a valid LinkedIn post URL (linkedin.com or lnkd.in)."
    try:
        parsed_url = urlparse(url.strip())
        hostname = (parsed_url.hostname or "").lower()
    except ValueError as exc:
        raise ValueError(invalid_url_error) from exc

    if (
        parsed_url.scheme not in {"http", "https"}
        or not (
            hostname == "linkedin.com"
            or hostname.endswith(".linkedin.com")
            or hostname == "lnkd.in"
            or hostname.endswith(".lnkd.in")
        )
    ):
        raise ValueError(invalid_url_error)

    response = requests.get(
        url.strip(),
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        },
        timeout=10,
        allow_redirects=True,
    )
    try:
        final_hostname = (urlparse(response.url).hostname or "").lower()
    except ValueError:
        final_hostname = ""
    if not (
        final_hostname == "linkedin.com"
        or final_hostname.endswith(".linkedin.com")
    ):
        raise ValueError("Short link did not resolve to a LinkedIn post.")

    final_url = response.url.lower()
    if (
        response.status_code != 200
        or "authwall" in final_url
        or "login" in final_url
    ):
        raise ValueError(_LINKEDIN_ACCESS_ERROR)

    soup = BeautifulSoup(response.text, "html.parser")
    description = soup.find("meta", attrs={"property": "og:description"})
    if not description:
        description = soup.find("meta", attrs={"name": "description"})
    description_text = description.get("content") if description else None
    if isinstance(description_text, str) and description_text.strip():
        return html.unescape(description_text).strip()

    def find_post_text(value: object) -> str:
        if isinstance(value, dict):
            for key in ("articleBody", "text"):
                candidate = value.get(key)
                if isinstance(candidate, str) and candidate.strip():
                    return candidate.strip()
            for child in value.values():
                found = find_post_text(child)
                if found:
                    return found
        elif isinstance(value, list):
            for child in value:
                found = find_post_text(child)
                if found:
                    return found
        return ""

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or script.get_text())
        except (json.JSONDecodeError, TypeError):
            continue
        post_text = find_post_text(data)
        if post_text:
            return html.unescape(post_text).strip()

    raise ValueError(_LINKEDIN_ACCESS_ERROR)


def parse_file(filename: str, file_bytes: bytes) -> str:
    """Dynamically parses .xlsx, .xls, .csv, .exr, XML, JSON, or text files."""
    ext = os.path.splitext(filename)[1].lower()

    if ext in [".xlsx", ".xls"]:
        df = pd.read_excel(io.BytesIO(file_bytes))
        records = df.dropna(how="all").to_dict(orient="records")
        return json.dumps(records, indent=2, default=str)

    if ext == ".csv":
        df = pd.read_csv(io.BytesIO(file_bytes))
        records = df.dropna(how="all").to_dict(orient="records")
        return json.dumps(records, indent=2, default=str)

    raw_text = file_bytes.decode("utf-8", errors="replace").strip()

    # Handle XML-formatted .exr or export files
    if raw_text.startswith("<"):
        try:
            root = ET.fromstring(raw_text)
            extracted = []
            for elem in root:
                item = {child.tag: (child.text or "").strip() for child in elem}
                extracted.append(item if item else {elem.tag: (elem.text or "").strip()})
            return json.dumps(extracted, indent=2)
        except ET.ParseError:
            pass

    return raw_text[:6000]