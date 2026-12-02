import type { Metadata } from "next";
import { DashboardStub } from "@/components/dashboard/DashboardStub";

export const metadata: Metadata = {
  title: "Dashboard",
  description: "Your Retara clinical eye-care workspace.",
};

export default function DashboardPage() {
  return <DashboardStub />;
}
