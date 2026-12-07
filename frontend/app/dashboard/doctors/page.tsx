import type { Metadata } from "next";
import { DoctorsPage } from "@/components/doctors/DoctorsPage";

export const metadata: Metadata = {
  title: "Doctors",
  description: "Manage doctor accounts for your clinic.",
};

export default function DoctorsRoutePage() {
  return <DoctorsPage />;
}
