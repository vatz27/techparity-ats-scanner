import { FileUp } from "lucide-react";
import { useId, useRef, useState, type DragEvent } from "react";
import { toast } from "sonner";

import { api, errorMessage } from "@/lib/api";
import type { FileCheck } from "@/lib/types";
import { cn } from "@/lib/utils";

const ACCEPT = ".pdf,.docx,.txt,.md";

/** Drop or pick a file; the API extracts its text (FR-INPUT-02, extended to PDF and DOCX). */
export function FileDrop({
  label,
  onText,
}: {
  label: string;
  /** `fileCheck`: the file's layout checks for Resume health; null when they couldn't run. */
  onText: (text: string, filename: string, fileCheck: FileCheck | null) => void;
}) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);

  const handle = async (file: File | undefined) => {
    if (!file) return;
    setBusy(true);
    try {
      const result = await api.fileText(file);
      onText(result.text, result.filename, result.file_check ?? null);
      toast.success(`Read ${result.chars.toLocaleString()} ${result.chars === 1 ? "character" : "characters"} from ${result.filename}`);
    } catch (error) {
      toast.error(errorMessage(error));
    } finally {
      setBusy(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const onDrop = (event: DragEvent<HTMLLabelElement>) => {
    event.preventDefault();
    setDragging(false);
    void handle(event.dataTransfer.files[0]);
  };

  return (
    <label
      htmlFor={inputId}
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={onDrop}
      className={cn(
        "flex cursor-pointer flex-col items-center justify-center gap-1.5 rounded-lg border-2 border-dashed px-4 py-6 text-center " +
          "transition-colors focus-within:ring-2 focus-within:ring-ring",
        dragging ? "border-indigo-400 bg-indigo-950/40" : "border-slate-700 bg-slate-950/50 hover:border-indigo-500",
        busy && "pointer-events-none opacity-60",
      )}
    >
      <FileUp className={cn("size-7 text-indigo-400", busy && "animate-bounce")} aria-hidden />
      <span className="text-sm font-medium text-slate-200">{busy ? "Reading file…" : label}</span>
      <span className="text-xs text-slate-500">PDF, DOCX, TXT or MD, up to 5 MB</span>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept={ACCEPT}
        className="sr-only"
        onChange={(event) => void handle(event.target.files?.[0])}
      />
    </label>
  );
}
