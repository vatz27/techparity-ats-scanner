import { renderToStaticMarkup } from "react-dom/server";
import { toast } from "sonner";

import type { ResumeData } from "@/lib/resumeTypes";
import { getTemplate } from "@/lib/templates";
import resumeCss from "@/styles/resume.css?raw";

import { ResumeView, TEMPLATE_FONTS_URL } from "./ResumeView";

const escapeHtml = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c] ?? c);

/**
 * "Download PDF": opens the rendered resume in a print window, where the browser's "Save as PDF" makes the file.
 * No PDF library needed; the page is the same HTML and CSS as the on-screen preview.
 */
export function printResume(input: { data: ResumeData; templateId?: string | null; accent?: string | null; font?: string | null; title?: string }) {
  const markup = renderToStaticMarkup(
    <ResumeView data={input.data} templateId={input.templateId} accent={input.accent} font={input.font} />,
  );
  const title = input.title || `${input.data.personal.name || "Resume"} - Resume`;
  // A one-column page gets a top and bottom margin on page 2 onwards (page 1 keeps its own padding). Layouts with a
  // coloured sidebar or band print edge to edge, so their colour reaches the paper's edge.
  const pageMargin = getTemplate(input.templateId).layout === "single" ? "@page{size:A4;margin:14mm 0}@page:first{margin-top:0}" : "@page{size:A4;margin:0}";
  const win = window.open("", "_blank", "width=900,height=1100");
  if (!win) {
    toast.error("Allow pop-ups for this site to download the PDF");
    return;
  }
  win.document.open();
  win.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${escapeHtml(title)}</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap">
<link rel="stylesheet" href="${TEMPLATE_FONTS_URL}">
<style>${resumeCss}
${pageMargin}
html,body{margin:0;padding:0;background:#fff}
.page{margin:0 auto}
@media print{.page{min-height:0}}
</style></head><body>${markup}
<script>window.addEventListener("load",function(){setTimeout(function(){window.focus();window.print();},400);});</script>
</body></html>`);
  win.document.close();
}
