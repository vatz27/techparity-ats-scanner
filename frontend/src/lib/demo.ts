// The demo accounts backend/app/seed.py creates when SEED_DEMO_DATA=true. Only a dev build carries them: a production
// build sets import.meta.env.DEV to false, so these strings are left out of the bundle. They're offered only when
// /api/auth/providers reports dev_login, which the API turns on for local dev and QA alone.

export const DEMO = import.meta.env.DEV
  ? {
      admin: { email: "alex.engineer@example.com", name: "Alex Mercer" },
      accounts: [
        { email: "alex.engineer@example.com", name: "Alex Mercer", role: "Administrator, active", state: "Owns the seeded enterprise audit (v1.0, v1.1, v1.2)" },
        { email: "sarah@cyber.io", name: "Sarah Chen", role: "Standard user, active", state: "No audits yet; admin routes blocked" },
        { email: "j.doe@enterprise.com", name: "Jane Doe", role: "Standard user, inactive", state: "Sign-in refused until an admin activates the account" },
      ],
    }
  : null;
