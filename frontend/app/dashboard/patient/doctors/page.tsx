import type { Metadata } from "next";
import { PatientDirectorySearch } from "@/components/patient/PatientDirectorySearch";

export const metadata: Metadata = {
  title: "Find eye care specialist",
  description: "Search active eye-care doctors and clinics across Retara.",
};

export default function PatientDoctorsSearchPage() {
  return <PatientDirectorySearch />;
}
