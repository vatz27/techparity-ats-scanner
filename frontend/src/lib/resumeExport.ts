// "Download Word" for a builder resume: the same ATS-safe .docx the report's resume export makes, from the text
// the scanner reads, so every section, heading and bullet comes out in one plain column.
import { buildDocx, DOCX_TYPE } from "./docx";
import { atsResumeBlocks, download } from "./export";
import { toPlainText } from "./resumeData";
import type { ResumeData } from "./resumeTypes";

export function resumeDocx(data: ResumeData): Uint8Array {
  return buildDocx(atsResumeBlocks(toPlainText(data)));
}

/** "Asha Rao - Resume.docx"; characters Windows can't hold in a file name are dropped. */
export const resumeDocxName = (data: ResumeData) => `${(data.personal.name.trim() || "Resume").replace(/[\\/:*?"<>|]/g, "")} - Resume.docx`;

export function downloadResumeDocx(data: ResumeData): void {
  download(resumeDocxName(data), resumeDocx(data), DOCX_TYPE);
}
