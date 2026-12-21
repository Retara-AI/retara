import type { Metadata } from "next";
import { PatientDashboard } from "@/components/patient/PatientDashboard";

export const metadata: Metadata = {
  title: "Patient Dashboard",
  description: "Overview of your Retara eye screenings and care options.",
};

export default function PatientDashboardPage() {
  return <PatientDashboard />;
}
