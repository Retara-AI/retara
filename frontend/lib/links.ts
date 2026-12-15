function resolveLandingUrl(): string {
  const raw = process.env.NEXT_PUBLIC_LANDING_URL?.trim();
  if (raw) {
    return raw.replace(/\/+$/, "");
  }
  if (process.env.NODE_ENV === "production") {
    throw new Error(
      "NEXT_PUBLIC_LANDING_URL is required in production builds. Set it in frontend/.env.local or your deployment environment."
    );
  }
  return "http://localhost:3001";
}

export const LANDING_URL = resolveLandingUrl();
