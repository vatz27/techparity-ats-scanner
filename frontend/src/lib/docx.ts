// A minimal, ATS-safe .docx writer: one column, Calibri 11 pt, no tables, headers, footers, text boxes or images.
// Paragraphs only (a title, section headings, bullets and plain text), packed into an uncompressed zip, so it
// needs no library and the same input always gives the same bytes.

export type DocxParagraph =
  | { kind: "title" | "heading" | "bullet" | "text"; text: string }
  | { kind: "blank" };

export const BULLET_MARK = "•";

const W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
const REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
const PKG = "http://schemas.openxmlformats.org/package/2006/relationships";
const XML_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n';

// Control characters XML 1.0 can't hold (a pasted resume can carry them).
const INVALID_XML = new RegExp("[\\u0000-\\u0008\\u000B\\u000C\\u000E-\\u001F\\uFFFE\\uFFFF]", "g");

const xml = (value: string) =>
  value
    .replace(INVALID_XML, "")
    .replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]!);

const run = (text: string) => `<w:r><w:t xml:space="preserve">${xml(text)}</w:t></w:r>`;

function paragraph(p: DocxParagraph): string {
  switch (p.kind) {
    case "blank":
      return "<w:p/>";
    case "title":
      return `<w:p><w:pPr><w:pStyle w:val="Title"/></w:pPr>${run(p.text)}</w:p>`;
    case "heading":
      return `<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>${run(p.text)}</w:p>`;
    case "bullet":
      // A typed marker and a hanging indent rather than Word numbering: every parser reads it the same way.
      return `<w:p><w:pPr><w:ind w:left="360" w:hanging="360"/></w:pPr>${run(BULLET_MARK)}<w:r><w:tab/></w:r>${run(p.text)}</w:p>`;
    case "text":
      return `<w:p>${run(p.text)}</w:p>`;
  }
}

const STYLES = `${XML_HEAD}<w:styles xmlns:w="${W}">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" w:cs="Calibri"/><w:sz w:val="22"/><w:szCs w:val="22"/><w:lang w:val="en-US"/></w:rPr></w:rPrDefault>
<w:pPrDefault><w:pPr><w:spacing w:after="60" w:line="264" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:qFormat/><w:pPr><w:spacing w:after="40"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/><w:szCs w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:next w:val="Normal"/><w:qFormat/><w:pPr><w:keepNext/><w:spacing w:before="240" w:after="80"/><w:outlineLvl w:val="0"/></w:pPr><w:rPr><w:b/><w:sz w:val="24"/><w:szCs w:val="24"/></w:rPr></w:style>
</w:styles>`;

function documentXml(paragraphs: DocxParagraph[]): string {
  // US Letter, 0.75 in margins, one column, and no header or footer parts.
  const section =
    '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" ' +
    'w:header="0" w:footer="0" w:gutter="0"/><w:cols w:space="720"/></w:sectPr>';
  return `${XML_HEAD}<w:document xmlns:w="${W}"><w:body>${paragraphs.map(paragraph).join("")}${section}</w:body></w:document>`;
}

function parts(paragraphs: DocxParagraph[]): [string, string][] {
  return [
    [
      "[Content_Types].xml",
      `${XML_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">` +
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
        '<Default Extension="xml" ContentType="application/xml"/>' +
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>' +
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>' +
        "</Types>",
    ],
    [
      "_rels/.rels",
      `${XML_HEAD}<Relationships xmlns="${PKG}"><Relationship Id="rId1" Type="${REL}/officeDocument" Target="word/document.xml"/></Relationships>`,
    ],
    [
      "word/_rels/document.xml.rels",
      `${XML_HEAD}<Relationships xmlns="${PKG}"><Relationship Id="rId1" Type="${REL}/styles" Target="styles.xml"/></Relationships>`,
    ],
    ["word/document.xml", documentXml(paragraphs)],
    ["word/styles.xml", STYLES],
  ];
}

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

export function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of bytes) crc = CRC_TABLE[(crc ^ byte) & 0xff]! ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

/** Little-endian fields at fixed offsets: [offset, value, bytes]. */
function record(size: number, fields: [number, number, 2 | 4][]): Uint8Array {
  const view = new DataView(new ArrayBuffer(size));
  for (const [at, value, bytes] of fields) {
    if (bytes === 4) view.setUint32(at, value, true);
    else view.setUint16(at, value, true);
  }
  return new Uint8Array(view.buffer);
}

const UTF8_NAMES = 0x0800;
// 1980-01-01 00:00, the earliest DOS date, so the output never depends on the clock.
const DOS_DATE = (1 << 5) | 1;

/** A zip archive with every entry stored (no compression), which Word and every ATS parser accept. */
export function zipStore(files: [string, string][]): Uint8Array {
  const encoder = new TextEncoder();
  const chunks: Uint8Array[] = [];
  const central: Uint8Array[] = [];
  let offset = 0;
  for (const [name, content] of files) {
    const path = encoder.encode(name);
    const data = encoder.encode(content);
    const crc = crc32(data);
    // version 2.0, UTF-8 names, stored, time 00:00, the date, CRC, both sizes, name length
    const common: [number, number, 2 | 4][] = [
      [0, 20, 2],
      [2, UTF8_NAMES, 2],
      [4, 0, 2],
      [6, 0, 2],
      [8, DOS_DATE, 2],
      [10, crc, 4],
      [14, data.length, 4],
      [18, data.length, 4],
      [22, path.length, 2],
    ];
    const shift = (by: number) => common.map(([at, value, bytes]) => [at + by, value, bytes] as [number, number, 2 | 4]);
    chunks.push(record(30, [[0, 0x04034b50, 4], ...shift(4)]), path, data);
    central.push(record(46, [[0, 0x02014b50, 4], [4, 20, 2], ...shift(6), [42, offset, 4]]), path);
    offset += 30 + path.length + data.length;
  }
  const centralSize = central.reduce((sum, chunk) => sum + chunk.length, 0);
  const end = record(22, [
    [0, 0x06054b50, 4],
    [8, files.length, 2],
    [10, files.length, 2],
    [12, centralSize, 4],
    [16, offset, 4],
  ]);
  const all = [...chunks, ...central, end];
  const out = new Uint8Array(all.reduce((sum, chunk) => sum + chunk.length, 0));
  let at = 0;
  for (const chunk of all) {
    out.set(chunk, at);
    at += chunk.length;
  }
  return out;
}

export const DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";

export function buildDocx(paragraphs: DocxParagraph[]): Uint8Array {
  return zipStore(parts(paragraphs));
}
