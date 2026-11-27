import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { CountryCodeSelect } from "@/components/PhoneFields";
import { Button } from "@/components/ui/button";
import { Card, FieldError, Input, Label } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { useAuth } from "@/store/auth";

const schema = z
  .object({
    name: z.string().trim().min(2, "Enter your full name").max(120),
    target_role: z.string().trim().max(160).optional(),
    email: z.string().trim().email("Enter a valid email address"),
    password: z.string().min(8, "Use at least 8 characters").max(128),
    phone_country_code: z.string().optional(),
    phone: z
      .string()
      .trim()
      .regex(/^([0-9][0-9 ()-]{3,19})?$/, "Use 4 to 20 digits (spaces and dashes are fine)")
      .optional(),
  })
  .refine((v) => !v.phone || v.phone_country_code, { path: ["phone"], message: "Choose a country code for the number" });
type FormValues = z.infer<typeof schema>;

export default function Register() {
  const registerUser = useAuth((s) => s.register);
  const navigate = useNavigate();
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema) });

  const onSubmit = async (values: FormValues) => {
    try {
      // The API creates an active standard user, not a member, with a free trial.
      const user = await registerUser({
        ...values,
        target_role: values.target_role || undefined,
        phone: values.phone || undefined,
        phone_country_code: values.phone ? values.phone_country_code : undefined,
      });
      toast.success(`Account created. Welcome, ${user.name}`);
      navigate("/audits/new");
    } catch (error) {
      const message = errorMessage(error);
      if (/email/i.test(message)) setError("email", { message });
      toast.error(message);
    }
  };

  return (
    <div className="mx-auto max-w-md py-8">
      <Card className="space-y-6 bg-slate-900/70 p-8">
        <div className="space-y-1 text-center">
          <h1 className="text-2xl font-bold text-white">Create developer account</h1>
          <p className="text-sm text-slate-400">Run deep technical resume audits against any job</p>
        </div>
        <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="name">Full name</Label>
            <Input id="name" autoComplete="name" placeholder="Alex Mercer" aria-invalid={!!errors.name} {...register("name")} />
            <FieldError message={errors.name?.message} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="target_role">
              Target engineering role <span className="font-normal normal-case text-slate-500">(optional)</span>
            </Label>
            <Input id="target_role" placeholder="e.g. Lead Solutions Architect" {...register("target_role")} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="alex@tech.io"
              aria-invalid={!!errors.email}
              {...register("email")}
            />
            <FieldError message={errors.email?.message} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="phone">
              Contact number <span className="font-normal normal-case text-slate-500">(optional)</span>
            </Label>
            <div className="flex gap-2">
              <CountryCodeSelect aria-label="Country code" className="w-40 shrink-0" defaultValue="+91" {...register("phone_country_code")} />
              <Input
                id="phone"
                type="tel"
                inputMode="tel"
                autoComplete="tel-national"
                placeholder="98765 43210"
                aria-invalid={!!errors.phone}
                {...register("phone")}
              />
            </div>
            <FieldError message={errors.phone?.message} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              autoComplete="new-password"
              aria-invalid={!!errors.password}
              aria-describedby="password-hint"
              {...register("password")}
            />
            <p id="password-hint" className="text-xs text-slate-500">
              At least 8 characters.
            </p>
            <FieldError message={errors.password?.message} />
          </div>
          <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
            Create account and start auditing
          </Button>
        </form>
        <p className="text-center text-sm text-slate-400">
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-indigo-300 hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
