import type { Metadata } from "next";
import { DoctorAvailabilityManager } from "@/components/doctor/DoctorAvailabilityManager";

export const metadata: Metadata = {
  title: "Availability Slots · Retara",
  description: "Manage your individual consultation availability time slots.",
};

export default function DoctorAvailabilityPage() {
  return <DoctorAvailabilityManager />;
}
