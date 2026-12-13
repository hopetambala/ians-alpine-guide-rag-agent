(() => {
  "use strict";
  const magic = new TextEncoder().encode("IANGIFT1");
  const filename = "Freedom-of-the-Hills-10th-Edition.epub";
  const hostedBook = "https://hopetambala.github.io/ians-alpine-guide-rag-agent/book.enc";

  function bookURL() {
    const { protocol, href } = window.location;
    if (protocol === "file:") {
      return hostedBook;
    }
    return new URL("./book.enc", href).href;
  }

  window.downloadGiftBook = async function downloadGiftBook(keyText) {
    try {
      if (typeof keyText !== "string" || keyText.length !== 43 || !/^[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]$/.test(keyText)) {
        throw new Error();
      }
      const encoded = keyText.replaceAll("-", "+").replaceAll("_", "/") + "=";
      const secret = Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
      let key;
      try {
        key = await window.crypto.subtle.importKey("raw", secret, { name: "AES-GCM" }, false, ["decrypt"]);
      } finally {
        secret.fill(0);
      }
      const response = await fetch(bookURL(), {
        credentials: "omit",
        referrerPolicy: "no-referrer",
        redirect: "error"
      });
      if (!response.ok) throw new Error();
      const file = new Uint8Array(await response.arrayBuffer());
      const headerLength = magic.length + 12;
      if (file.length <= headerLength + 16 || !magic.every((byte, i) => file[i] === byte)) {
        throw new Error();
      }
      const plain = await window.crypto.subtle.decrypt(
        { name: "AES-GCM", iv: file.subarray(magic.length, headerLength), additionalData: magic, tagLength: 128 },
        key, file.subarray(headerLength)
      );
      const url = URL.createObjectURL(new Blob([plain], { type: "application/epub+zip" }));
      const link = document.createElement("a");
      try {
        link.href = url;
        link.download = filename;
        document.body.append(link);
        link.click();
      } finally {
        link.remove();
        window.setTimeout(() => URL.revokeObjectURL(url), 60000);
      }
    } catch {
      throw new Error("The book download could not start. Open your private gift link and try again.");
    }
  };
})();
