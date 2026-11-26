import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, FieldError, Input, Label } from "@/components/ui/primitives";
import { errorMessage } from "@/lib/api";
import { DEMO } from "@/lib/demo";
import { useDemoLogin } from "@/lib/useDemoLogin";
import { useAuth } from "@/store/auth";

const schema = z.object({
  email: z.string().trim().email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});
type FormValues = z.infer<typeof schema>;

export default function Login() {
  const login = useAuth((s) => s.login);
  const navigate = useNavigate();
  const location = useLocation();
  const demo = useDemoLogin();
  const [formError, setFormError] = useState<string | null>(null);
  const from = (location.state as { from?: string } | null)?.from ?? "/dashboard";

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: { email: "", password: "" } });

  const onSubmit = async (values: FormValues) => {
    setFormError(null);
    try {
      const user = await login(values.email, values.password);
      toast.success(`Welcome back, ${user.name}`);
      navigate(from, { replace: true });
    } catch (error) {
      // FR-AUTH-02: the inactive-account message comes from the API and is shown as is.
      setFormError(errorMessage(error));
    }
  };

  return (
    <div className="mx-auto max-w-md space-y-6 py-8">
      <Card className="space-y-6 bg-slate-900/70 p-8">
        <div className="space-y-1 text-center">
          <h1 className="text-2xl font-bold text-white">Welcome back</h1>
          <p className="text-sm text-slate-400">Access your saved resume audits and stack comparisons</p>
        </div>
        <form className="space-y-4" onSubmit={handleSubmit(onSubmit)} noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="email">Email address</Label>
            <Input id="email" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register("email")} />
            <FieldError message={errors.email?.message} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              aria-invalid={!!errors.password}
              {...register("password")}
            />
            <FieldError message={errors.password?.message} />
          </div>
          {formError && (
            <p role="alert" className="rounded-md border border-rose-900 bg-rose-950/50 px-3 py-2 text-sm text-rose-300">
              {formError}
            </p>
          )}
          <Button type="submit" className="w-full" size="lg" loading={isSubmitting}>
            Sign in to workspace
          </Button>
        </form>
        {demo.enabled && (
          <>
            <div className="relative text-center text-xs uppercase tracking-wide text-slate-500">
              <span className="relative z-10 bg-slate-900 px-2">or</span>
              <span className="absolute inset-x-0 top-1/2 h-px bg-slate-800" aria-hidden />
            </div>
            <Button variant="secondary" className="w-full" loading={demo.loading} onClick={demo.run}>
              Demo Admin: one-click sign in
            </Button>
          </>
        )}
        <p className="text-center text-sm text-slate-400">
          New here?{" "}
          <Link to="/register" className="font-semibold text-indigo-300 hover:underline">
            Create an account
          </Link>
        </p>
      </Card>
      {demo.enabled && DEMO && (
        <Card className="bg-slate-900/40 p-4 text-xs text-slate-400">
          <p className="mb-2 font-semibold text-slate-300">Demo accounts (password: {DEMO.password})</p>
          <ul className="space-y-1">
            {DEMO.accounts.map((account) => (
              <li key={account.email} className="flex flex-wrap justify-between gap-2">
                <span className="font-mono text-slate-300">{account.email}</span>
                <span>{account.role}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
