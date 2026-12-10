import type { Metadata } from "next";
import { AuthShell } from "@/components/auth/AuthShell";
import { LoginForm } from "@/components/auth/LoginForm";

export const metadata: Metadata = {
  title: "Sign in",
  description: "Sign in securely to your Retara eye screening and care account.",
};

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const params = await searchParams;
  const reason = typeof params.reason === "string" ? params.reason : undefined;
  const registered = params.registered === "1";
  const verified = params.verified === "1";

  return (
    <AuthShell>
      <LoginForm reason={reason} registered={registered} verified={verified} />
    </AuthShell>
  );
}
