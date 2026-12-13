import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { WorkspaceShell } from "@/components/dashboard/WorkspaceShell";

const WORKSPACE_SLUGS = new Set([
  "patient",
  "doctor",
  "clinic-admin",
  "pharmacy",
  "super-admin",
]);

export const metadata: Metadata = {
  title: "Workspace",
  description: "Your Retara clinical eye-care workspace.",
};

export default async function WorkspacePage({
  params,
}: {
  params: Promise<{ workspace: string }>;
}) {
  const { workspace } = await params;
  if (workspace === "doctor") {
    redirect("/doctor");
  }
  if (!WORKSPACE_SLUGS.has(workspace)) {
    notFound();
  }
  return <WorkspaceShell slug={workspace} />;
}
