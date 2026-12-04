import type { Metadata } from "next";
import { DashboardRedirect } from "@/components/dashboard/DashboardRedirect";

export const metadata: Metadata = {
  title: "Dashboard",
  description: "Your Retara clinical eye-care workspace.",
};

export default function DashboardPage() {
  return <DashboardRedirect />;
}
