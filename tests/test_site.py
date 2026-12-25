"""Page de présentation (site/) : ce dont Google a besoin pour la trouver et la comprendre."""
import json
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
BASE = "https://aselophe.github.io/filotheque/"
PAGES = {"fr": ("index.html", BASE), "en": ("en/index.html", BASE + "en/")}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags, self.text = [], {}
        self._open = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag in ("title", "h1", "script"):
            self._open = tag
            self.text.setdefault(tag, []).append("")

    def handle_endtag(self, tag):
        if tag == self._open:
            self._open = None

    def handle_data(self, data):
        if self._open:
            self.text[self._open][-1] += data

    def all(self, tag, **attrs):
        return [a for t, a in self.tags if t == tag and all(a.get(k) == v for k, v in attrs.items())]


@pytest.fixture(params=PAGES)
def page(request):
    path, url = PAGES[request.param]
    p = Page((SITE / path).read_text(encoding="utf-8"))
    p.lang, p.url = request.param, url
    return p


def local_file(url):
    path = url.removeprefix(BASE).split("#")[0]
    return SITE / (path + "index.html" if path == "" or path.endswith("/") else path)


def test_title_and_description(page):
    title = page.text["title"][0]
    assert "Filothèque" in title and "Home Assistant" in title
    assert len(title) <= 65
    [description] = page.all("meta", name="description")
    assert 70 <= len(description["content"]) <= 160
    assert len(page.text["h1"]) == 1
    assert page.all("html")[0]["lang"] == page.lang


def test_canonical_and_languages(page):
    assert page.all("link", rel="canonical")[0]["href"] == page.url
    links = {a["hreflang"]: a["href"] for a in page.all("link", rel="alternate")}
    assert links == {"fr": PAGES["fr"][1], "en": PAGES["en"][1], "x-default": PAGES["en"][1]}
    assert not any("noindex" in a.get("content", "") for a in page.all("meta", name="robots"))


def test_local_files_and_anchors_exist(page):
    ids = {a["id"] for _, a in page.tags if "id" in a}
    refs = [a.get("href") or a.get("src") for t, a in page.tags if a.get("href") or a.get("src")]
    refs += [a["content"] for a in page.all("meta", property="og:image")]
    for ref in refs:
        if ref.startswith("#"):
            assert ref[1:] in ids, ref
        url = urljoin(page.url, ref)
        if url.startswith(BASE):
            assert local_file(url).is_file(), ref


def test_nothing_loaded_from_elsewhere(page):
    loaded = [a["src"] for _, a in page.tags if "src" in a]
    loaded += [a["href"] for a in page.all("link") if a["rel"] in ("stylesheet", "icon", "preload")]
    assert loaded and not [u for u in loaded if urlparse(u).netloc]
    assert not re.search(r"url\(['\"]?(https?:)?//", (SITE / "style.css").read_text(encoding="utf-8"))


def test_images_described_and_sized(page):
    images = page.all("img")
    assert images
    for img in images:
        assert "alt" in img and img.get("width") and img.get("height"), img["src"]


def test_structured_data(page):
    [raw] = page.text["script"]
    data = json.loads(raw)
    assert data["@type"] == "SoftwareApplication"
    assert data["name"] == "Filothèque" and data["url"] == page.url
    assert "aggregateRating" not in data  # jamais d'avis inventés


def test_sitemap_lists_every_page():
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = {e.text for e in ET.parse(SITE / "sitemap.xml").iterfind("s:url/s:loc", ns)}
    assert locs == {url for _, url in PAGES.values()}


def test_google_can_verify_the_home_page():
    """Google relit cette balise régulièrement : sans elle, la Search Console perd l'accès au site."""
    page = Page((SITE / "index.html").read_text(encoding="utf-8"))
    assert [a["content"] for a in page.all("meta", name="google-site-verification")] == [
        "NZAHI93TqUc7TbTp_yO8hvkoMpL7pgRXKue_Gdu6z9I"]
