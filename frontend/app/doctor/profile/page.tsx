import type { Metadata } from "next";
import { DoctorProfileForm } from "@/components/doctor/DoctorProfileForm";

export const metadata: Metadata = {
  title: "Doctor Profile & Schedule · Retara",
  description: "Manage your clinical profile, consultation fee, and availability slots.",
};

export default function DoctorProfilePage() {
  return <DoctorProfileForm />;
}
