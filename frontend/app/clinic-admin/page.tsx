import type { Metadata } from "next";
import { ClinicOverview } from "@/components/clinic-admin/ClinicOverview";

export const metadata: Metadata = {
  title: "Clinic Overview · Retara",
  description: "Clinic Administrator overview for team status and doctor onboarding.",
};

export default function ClinicAdminOverviewPage() {
  return <ClinicOverview />;
}
