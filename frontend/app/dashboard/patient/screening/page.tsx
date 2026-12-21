import type { Metadata } from "next";
import { PatientScreeningFlow } from "@/components/patient/PatientScreeningFlow";

export const metadata: Metadata = {
  title: "Eye Screening",
  description: "Upload an eye image for modality validation and routing.",
};

export default function PatientScreeningPage() {
  return <PatientScreeningFlow />;
}
