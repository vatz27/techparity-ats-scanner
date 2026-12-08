import { Download, Pencil } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { Button, buttonVariants } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { resumeGaps } from "@/lib/resumeData";

import { printResume } from "./print";

type PrintInput = Parameters<typeof printResume>[0];

/**
 * "Download PDF" with a check first: a resume missing contact details, a summary, achievements, education or skills
 * gets a short list of what to add before it is printed. `fixTo` links to the editor; inside the editor, leave it out
 * and "Add them first" just closes the dialog.
 */
export function usePdfDownload(fixTo?: string): [(input: PrintInput) => void, ReactNode] {
  const [pending, setPending] = useState<{ input: PrintInput; gaps: string[] } | null>(null);

  const download = (input: PrintInput) => {
    const gaps = resumeGaps(input.data);
    if (gaps.length === 0) printResume(input);
    else setPending({ input, gaps });
  };

  const close = () => setPending(null);
  const dialog = (
    <Dialog
      open={pending !== null}
      onClose={close}
      title="Your resume is missing a few things"
      description="Recruiters look for these first. Adding them makes the PDF look complete and professional."
      footer={
        <>
          <Button
            variant="secondary"
            onClick={() => {
              // Print inside the click, so the browser allows the print window.
              if (pending) printResume(pending.input);
              close();
            }}
          >
            <Download aria-hidden />
            Download anyway
          </Button>
          {fixTo ? (
            <Link to={fixTo} className={buttonVariants()} onClick={close}>
              <Pencil aria-hidden />
              Add them first
            </Link>
          ) : (
            <Button onClick={close}>
              <Pencil aria-hidden />
              Add them first
            </Button>
          )}
        </>
      }
    >
      <ul className="list-disc space-y-1.5 pl-5 text-sm text-body">
        {pending?.gaps.map((gap) => (
          <li key={gap}>{gap}</li>
        ))}
      </ul>
    </Dialog>
  );
  return [download, dialog];
}
