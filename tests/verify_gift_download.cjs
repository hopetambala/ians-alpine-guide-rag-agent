// Verify the browser download entry point with real Web Crypto and an in-memory DOM adapter.
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

async function verify(sourcePath, encryptedPath, keyPath) {
  const original = fs.readFileSync(sourcePath);
  const packet = fs.readFileSync(encryptedPath);
  const key = fs.readFileSync(keyPath, "utf8").trim();
  let body = packet;
  let downloaded = null;
  let calls = 0;
  const location = new URL("https://example.org/private/gift/");
  const window = { location, crypto: crypto.webcrypto, setTimeout() {} };
  class DownloadURL extends URL {
    static createObjectURL(blob) {
      downloaded = blob;
      return "blob:local-download";
    }
  }
  const document = {
    body: { append() {} },
    createElement() {
      return {
        click() {
          assert(this.download === "Freedom-of-the-Hills-10th-Edition.epub", "Unexpected download filename");
        },
        remove() {}
      };
    }
  };
  async function fetch(url, options) {
    calls++;
    const expected = window.location.protocol === "file:"
      ? "https://hopetambala.github.io/ians-alpine-guide-rag-agent/book.enc"
      : new URL("./book.enc", window.location.href).href;
    assert(url === expected, "Fetch URL did not match the key-free book URL");
    assert(options.referrerPolicy === "no-referrer" && options.credentials === "omit", "Unexpected request settings");
    return { ok: true, arrayBuffer: async () => body.buffer.slice(body.byteOffset, body.byteOffset + body.length) };
  }
  const script = fs.readFileSync(path.join(__dirname, "../site/gift-book.js"), "utf8");
  vm.runInNewContext(script, { window, document, fetch, atob, Blob, URL: DownloadURL, TextEncoder });
  await assert.rejects(window.downloadGiftBook("invalid"), /download could not start/);
  assert(calls === 0, "Malformed key initiated a request");
  body = Buffer.from(packet);
  body[body.length - 1] ^= 1;
  await assert.rejects(window.downloadGiftBook(key), /download could not start/);
  assert(downloaded === null, "Tampered package created a download");
  body = packet;
  for (const address of [location.href, "file:///gift.html", "http://localhost:8741/"]) {
    window.location = new URL(address);
    await window.downloadGiftBook(key);
    assert(downloaded.type === "application/epub+zip", "Unexpected MIME type");
    assert(original.equals(Buffer.from(await downloaded.arrayBuffer())), "Downloaded bytes differ from the EPUB");
    downloaded = null;
  }
}

verify(...process.argv.slice(2)).then(
  () => console.log("Verified private download bytes, key-free request, tamper rejection and retry."),
  () => { console.error("Gift download verification failed."); process.exitCode = 1; }
);
