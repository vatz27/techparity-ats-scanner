import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { z } from "zod";

import { CountryCodeSelect } from "@/components/PhoneFields";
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

  const err = (m?: string) =>
    m ? (
      <span role="alert" className="xs" style={{ color: "var(--poor-t)", marginTop: 4 }}>
        {m}
      </span>
    ) : null;

  return (
    <div className="card pad" style={{ maxWidth: 480, margin: "30px auto" }}>
      <h1 style={{ color: "#fff", margin: 0, fontSize: 24 }}>Create developer account</h1>
      <p className="cd">Run deep technical resume audits against any job</p>
      <form className="stack" style={{ marginTop: 16 }} onSubmit={handleSubmit(onSubmit)} noValidate>
        <div className="fld">
          <label className="lbl" htmlFor="r1">
            Full name
          </label>
          <input className="inp" id="r1" autoComplete="name" placeholder="Alex Mercer" aria-invalid={!!errors.name} {...register("name")} />
          {err(errors.name?.message)}
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="r2">
            Target engineering role (optional)
          </label>
          <input className="inp" id="r2" placeholder="e.g. Lead Solutions Architect" {...register("target_role")} />
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="r3">
            Email
          </label>
          <input className="inp" id="r3" type="email" autoComplete="email" placeholder="alex@tech.io" aria-invalid={!!errors.email} {...register("email")} />
          {err(errors.email?.message)}
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="r4">
            Contact number (optional)
          </label>
          <div className="row" style={{ flexWrap: "nowrap" }}>
            <CountryCodeSelect aria-label="Country code" className="sel" style={{ width: 150 }} defaultValue="+91" {...register("phone_country_code")} />
            <input className="inp" id="r4" type="tel" inputMode="tel" autoComplete="tel-national" placeholder="98765 43210" aria-invalid={!!errors.phone} {...register("phone")} />
          </div>
          {err(errors.phone?.message)}
        </div>
        <div className="fld">
          <label className="lbl" htmlFor="r5">
            Password
          </label>
          <input className="inp" id="r5" type="password" autoComplete="new-password" aria-invalid={!!errors.password} {...register("password")} />
          <span className="xs muted" style={{ marginTop: 4 }}>
            At least 8 characters.
          </span>
          {err(errors.password?.message)}
        </div>
        <button type="submit" className="btn" style={{ width: "100%" }} disabled={isSubmitting}>
          Create account and start auditing
        </button>
        <p className="small muted" style={{ margin: 0 }}>
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </form>
    </div>
  );
}
