"""Read a private EPUB in spine order. Store only inert text and local raster figures."""
import hashlib
import json
import posixpath
import re
import zipfile
from contextlib import ExitStack
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

from retrieval import build_profiles


def member(base, href):
    url = urlsplit(href)
    path = posixpath.normpath(posixpath.join(posixpath.dirname(base), unquote(url.path)))
    if url.scheme or url.netloc or path.startswith(("/", "../")) or path in (".", "..") or "\\" in path:
        raise ValueError("Expected a relative EPUB resource")
    return path


def read_book(db, path, tokenize):
    with ExitStack() as stack:
        if path.is_dir():
            root = path.resolve()

            def read(name):
                resource = (root / name).resolve()
                if root not in resource.parents or resource.stat().st_size > 20_000_000:
                    raise ValueError("Invalid EPUB resource")
                return resource.read_bytes()
        else:
            archive = stack.enter_context(zipfile.ZipFile(path))

            def read(name):
                if archive.getinfo(name).file_size > 20_000_000:
                    raise ValueError("EPUB resource too large")
                return archive.read(name)
        try:
            return import_package(db, read, tokenize)
        except (ET.ParseError, KeyError, zipfile.BadZipFile) as error:
            raise ValueError("Unreadable or incomplete EPUB package") from error


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS sections
        (id INTEGER PRIMARY KEY, chapter TEXT, heading TEXT, locator TEXT, blocks TEXT)""")
    db.execute("CREATE TABLE IF NOT EXISTS figures (id INTEGER PRIMARY KEY, name TEXT UNIQUE, data BLOB)")
    db.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS epub_fts USING fts5(
        heading, terms, body UNINDEXED, section UNINDEXED, tokenize='porter unicode61')""")
    db.execute("CREATE TABLE IF NOT EXISTS profiles (term TEXT PRIMARY KEY, weights BLOB)")
    db.execute("CREATE TABLE IF NOT EXISTS vectors (passage INTEGER PRIMARY KEY, weights BLOB)")
    db.execute("CREATE TABLE IF NOT EXISTS publication (format TEXT, publisher TEXT, published TEXT, chapters INTEGER, sections INTEGER)")


def clear(db):
    for table in ("sections", "figures", "epub_fts", "profiles", "vectors", "publication"):
        db.execute(f"DELETE FROM {table}")


def import_package(db, read, tokenize):
    package = ET.fromstring(read("META-INF/container.xml")).find(".//{*}rootfile")
    if package is None:
        raise ValueError("Missing EPUB package")
    opf = member("", package.attrib["full-path"])
    package = ET.fromstring(read(opf))
    metadata = package.find("{*}metadata")
    title = metadata.findtext("{*}title", "") if metadata is not None else ""
    if "freedom of the hills" not in title.lower() or not re.search(r"(?:10th|tenth) edition", title, re.I):
        raise ValueError("The instructor curriculum expects Freedom of the Hills, 10th edition.")
    publisher = metadata.findtext("{*}publisher", "")
    published = metadata.findtext("{*}date", "")[:10]
    manifest = {e.attrib["id"]: member(opf, e.attrib["href"])
                for e in package.findall("{*}manifest/{*}item")}
    spine = package.find("{*}spine")
    if spine is None or spine.get("toc") not in manifest:
        raise ValueError("Expected the tenth edition's NCX table of contents")
    toc = manifest[spine.get("toc")]
    chapters = {}
    for point in ET.fromstring(read(toc)).iterfind(".//{*}navPoint"):
        label = point.findtext("{*}navLabel/{*}text", "").strip()
        if re.match(r"^\d+\.\s", label) or label.lower() == "glossary" or label.startswith("Appendix:"):
            chapters[member(toc, point.find("{*}content").attrib["src"])] = label
    digest = hashlib.sha256(b"alpine-epub-schema-3")
    digest.update(json.dumps([title, publisher, published]).encode())
    seen_figures = {}
    section_count = 0
    included = []
    with db:
        clear(db)
        db.execute("DELETE FROM corpus")
        db.execute("DELETE FROM passages")
        for item in spine.findall("{*}itemref"):
            name = manifest[item.attrib["idref"]]
            if name not in chapters:
                continue
            chapter = chapters[name]
            included.append(chapter)
            raw = read(name)
            digest.update(name.encode() + raw)
            for heading, anchor, blocks in sections(raw, chapter):
                locator = name + ("#" + anchor if anchor else "")
                for block in blocks:
                    if "image" in block:
                        resource = member(name, block["image"])
                        if resource not in seen_figures:
                            data = read(resource)
                            if not data.startswith(b"\xff\xd8\xff"):
                                block.clear()
                                continue
                            digest.update(data)
                            seen_figures[resource] = db.execute(
                                "INSERT INTO figures(name,data) VALUES (?,?)", (resource, data)).lastrowid
                        block["image"] = seen_figures[resource]
                sid = db.execute("INSERT INTO sections(chapter,heading,locator,blocks) VALUES (?,?,?,?)",
                                 (chapter, heading, locator, json.dumps(blocks))).lastrowid
                section_count += 1
                for body in chunks(blocks):
                    db.execute("INSERT INTO epub_fts VALUES (?,?,?,?)",
                               (" ".join(tokenize(heading)), " ".join(tokenize(body)), body, sid))
        if not included or not db.execute("SELECT 1 FROM epub_fts LIMIT 1").fetchone():
            raise ValueError("No readable chapter passages in the EPUB")
        build_profiles(db)
        db.execute("INSERT INTO publication VALUES (?,?,?,?,?)",
                   ("epub", publisher, published, sum(bool(re.match(r"^\d+\.", c)) for c in included), section_count))
        db.execute("INSERT INTO corpus VALUES (?,?,?,?,?,?)",
                   (title, 10, "book", digest.hexdigest()[:16], None, 0))


def sections(raw, chapter):
    """Consume block elements once, retaining captions, callouts and table layout for reading."""
    root = ET.fromstring(raw)
    heading, anchor, blocks = chapter, "", []

    def walk(el):
        tag = el.tag.rsplit("}", 1)[-1]
        if tag in ("script", "style", "head") or (tag == "div" and len(el) and "".join(el[0].itertext()).strip() == "KEY TOPICS"):
            return
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6", "p", "img", "table"):
            yield tag, el
        else:
            for child in el:
                yield from walk(child)

    for tag, el in walk(root):
        if chapter.lower() == "glossary" and tag == "p":
            term = el.find("{*}span")
            if term is not None and term.get("class") == "class_sf6d" and term.text:
                if blocks:
                    yield heading, anchor, blocks
                heading, anchor = term.text.strip(), el.get("id", "")
                blocks = [{"text": " ".join("".join(el.itertext()).split())}]
            elif el.get("class") == "class_s54":
                blocks.append({"text": " ".join("".join(el.itertext()).split())})
            continue
        if tag.startswith("h"):
            if blocks:
                yield heading, anchor, blocks
            heading = " ".join("".join(el.itertext()).split()) or chapter
            anchor, blocks = el.get("id", ""), []
        elif tag == "img":
            if el.get("src"):
                blocks.append({"image": el.get("src"), "alt": el.get("alt") or "Textbook illustration"})
        elif tag == "table":
            rows = [[" ".join("".join(cell.itertext()).split()) for cell in row
                     if cell.tag.rsplit("}", 1)[-1] in ("td", "th")] for row in el.iterfind(".//{*}tr")]
            blocks.append({"table": rows})
        else:
            for img in el.findall(".//{*}img"):
                if img.get("src"):
                    blocks.append({"image": img.get("src"), "alt": img.get("alt") or "Textbook illustration"})
            text = " ".join("".join(el.itertext()).split())
            if text:
                blocks.append({"caption" if "caption" in el.get("class", "") else "text": text})
    if blocks:
        yield heading, anchor, blocks


def chunks(blocks):
    # Keep paragraph boundaries whenever possible. Tables remain in the reader.
    group = []
    for block in blocks:
        text = block.get("text") or block.get("caption")
        if not text:
            continue
        words = text.split()
        if group and len(group) + len(words) > 165:
            yield " ".join(group)
            group = []
        while len(words) > 200:
            yield " ".join(words[:180])
            words = words[155:]
        group.extend(words)
    if group:
        yield " ".join(group)
