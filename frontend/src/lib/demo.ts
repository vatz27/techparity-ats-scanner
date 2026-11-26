// The demo accounts backend/app/seed.py creates when SEED_DEMO_DATA=true, and their public password. Only a dev build
// carries them: a production build sets import.meta.env.DEV to false, so these strings are left out of the bundle.
// Even in dev, the UI shows them only when /api/health reports demo_mode (useDemoMode).

export const DEMO = import.meta.env.DEV
  ? {
      password: "password123",
      admin: "alex.engineer@example.com",
      accounts: [
        { email: "alex.engineer@example.com", role: "Administrator, active", state: "Owns the seeded enterprise audit (v1.0, v1.1, v1.2)" },
        { email: "sarah@cyber.io", role: "Standard user, active", state: "No audits yet; admin routes blocked" },
        { email: "j.doe@enterprise.com", role: "Standard user, inactive", state: "Sign-in refused until an admin activates the account" },
      ],
    }
  : null;
