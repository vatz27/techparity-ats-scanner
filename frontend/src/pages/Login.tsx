import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { errorMessage } from "@/lib/api";
import { homeFor } from "@/lib/sides";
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
  const from = (location.state as { from?: string } | null)?.from;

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
      navigate(from ?? homeFor(user), { replace: true });
    } catch (error) {
      // FR-AUTH-02: the inactive-account message comes from the API and is shown as is.
      setFormError(errorMessage(error));
    }
  };

  const err = (m?: string) =>
    m ? (
      <span role="alert" className="xs" style={{ color: "var(--poor-t)", marginTop: 4 }}>
        {m}
      </span>
    ) : null;

  return (
    <>
      <div className="card pad" style={{ maxWidth: 440, margin: "30px auto" }}>
        <h1 style={{ color: "#fff", margin: 0, fontSize: 24 }}>Welcome back</h1>
        <p className="cd">Access your saved resume audits and stack comparisons</p>
        <form className="stack" style={{ marginTop: 16 }} onSubmit={handleSubmit(onSubmit)} noValidate>
          <div className="fld">
            <label className="lbl" htmlFor="l1">
              Email address
            </label>
            <input className="inp" id="l1" type="email" autoComplete="email" aria-invalid={!!errors.email} {...register("email")} />
            {err(errors.email?.message)}
          </div>
          <div className="fld">
            <label className="lbl" htmlFor="l2">
              Password
            </label>
            <input className="inp" id="l2" type="password" autoComplete="current-password" aria-invalid={!!errors.password} {...register("password")} />
            {err(errors.password?.message)}
          </div>
          {formError && (
            <div className="rosebox" role="alert">
              {formError}
            </div>
          )}
          <button type="submit" className="btn" style={{ width: "100%" }} disabled={isSubmitting}>
            Sign in to workspace
          </button>
          {demo.enabled && (
            <button type="button" className="btn sec" style={{ width: "100%" }} disabled={demo.loading} onClick={demo.run}>
              Demo Admin: one-click sign in
            </button>
          )}
          <p className="small muted" style={{ margin: 0 }}>
            New here? <Link to="/register">Create an account</Link>
          </p>
        </form>
      </div>
      {demo.enabled && DEMO && (
        <div className="card pad small muted" style={{ maxWidth: 440, margin: "0 auto 30px" }}>
          <b style={{ color: "#fff" }}>Demo accounts (password: {DEMO.password})</b>
          {DEMO.accounts.map((account) => (
            <div key={account.email} className="row between">
              <span className="mono">{account.email}</span>
              <span>{account.role}</span>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
