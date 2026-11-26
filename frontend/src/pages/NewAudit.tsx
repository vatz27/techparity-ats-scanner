import { zodResolver } from "@hookform/resolvers/zod";
import { Cpu, Wand2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { FileDrop } from "@/components/FileDrop";
import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle, FieldError, Input, Label, Textarea } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { SAMPLE_JD, SAMPLE_RESUME, SAMPLE_TITLE } from "@/lib/samples";
import type { FileCheck } from "@/lib/types";
import { useAudits } from "@/store/audits";
import { useAuth } from "@/store/auth";

// Same limits as backend/app/schemas.py, so most mistakes are caught before a round trip.
const MIN_TEXT = 30;
const MAX_TEXT = 60_000;
const longText = (what: string) =>
  z
    .string()
    .trim()
    .min(MIN_TEXT, `Paste at least ${MIN_TEXT} characters of the ${what}`)
    .max(MAX_TEXT, `Keep the ${what} under ${MAX_TEXT.toLocaleString()} characters`);

const schema = z.object({
  title: z.string().trim().min(2, "Enter the target job title").max(200),
  jd_text: longText("job description"),
  resume_text: longText("resume"),
});
type FormValues = z.infer<typeof schema>;

export default function NewAudit() {
  const createAudit = useAudits((s) => s.createAudit);
  const targetRole = useAuth((s) => s.user?.target_role ?? "");
  const navigate = useNavigate();
  const {
    register,
    handleSubmit,
    setValue,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { title: targetRole, jd_text: "", resume_text: "" },
  });
  const [jdLength, resumeLength] = [watch("jd_text")?.length ?? 0, watch("resume_text")?.length ?? 0];
  const fill = (field: keyof FormValues, value: string) => setValue(field, value, { shouldValidate: true, shouldDirty: true });

  // The uploaded resume's layout checks (Resume health). Edits to the extracted text keep them, since the file is
  // still what gets sent; loading the sample or another upload replaces them.
  const [fileCheck, setFileCheck] = useState<FileCheck | null>(null);

  const onSubmit = async (values: FormValues) => {
    try {
      const audit = await createAudit({ ...values, file_check: fileCheck });
      toast.success(`Scan complete: ${audit.versions[0]?.metrics.overall ?? 0}% overall match`);
      navigate(`/audits/${audit.id}`);
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  const loadSample = () => {
    fill("title", SAMPLE_TITLE);
    fill("jd_text", SAMPLE_JD);
    fill("resume_text", SAMPLE_RESUME);
    setFileCheck(null);
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate>
      <PageHeader
        title="Start a resume audit"
        description="Add your current technical resume and the target job requirements."
        actions={
          <Button variant="secondary" onClick={loadSample}>
            <Wand2 aria-hidden />
            Load sample
          </Button>
        }
      />
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>1. Candidate resume</CardTitle>
            <CardDescription>Upload a file or paste the text. You can edit it after upload.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <FileDrop
              label="Drop resume here, or click to browse"
              onText={(text, _name, check) => {
                fill("resume_text", text);
                setFileCheck(check);
              }}
            />
            <div className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <Label htmlFor="resume_text">Resume text</Label>
                <span className="text-xs text-slate-500">{resumeLength.toLocaleString()} chars</span>
              </div>
              <Textarea
                id="resume_text"
                rows={14}
                placeholder="Paste the full resume text here…"
                aria-invalid={!!errors.resume_text}
                {...register("resume_text")}
              />
              <FieldError message={errors.resume_text?.message} />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>2. Target job description</CardTitle>
            <CardDescription>The requirements section is where most of the keywords are.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="title">Target job title</Label>
              <Input
                id="title"
                placeholder="e.g. Principal Solutions Architect"
                aria-invalid={!!errors.title}
                {...register("title")}
              />
              <FieldError message={errors.title?.message} />
            </div>
            <FileDrop label="Drop job description, or click to browse" onText={(text) => fill("jd_text", text)} />
            <div className="space-y-1.5">
              <div className="flex justify-between gap-2">
                <Label htmlFor="jd_text">Job description</Label>
                <span className="text-xs text-slate-500">{jdLength.toLocaleString()} chars</span>
              </div>
              <Textarea
                id="jd_text"
                rows={10}
                placeholder="Paste the requirements, mandatory stack items and scope expectations…"
                aria-invalid={!!errors.jd_text}
                {...register("jd_text")}
              />
              <FieldError message={errors.jd_text?.message} />
            </div>
          </CardContent>
        </Card>
      </div>
      <div className="mt-6 flex flex-col items-end gap-2">
        <Button type="submit" size="lg" loading={isSubmitting}>
          {!isSubmitting && <Cpu aria-hidden />}
          {isSubmitting ? "Analysing…" : "Run technical parity engine"}
        </Button>
        {isSubmitting && (
          <p role="status" className="text-sm text-slate-400">
            Checking every requirement against your resume. This usually takes a second or two.
          </p>
        )}
      </div>
    </form>
  );
}
