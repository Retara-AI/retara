import { Suspense } from "react";
import type { Metadata } from "next";
import { DoctorManagementPage } from "@/components/clinic-admin/DoctorManagementPage";

export const metadata: Metadata = {
  title: "Doctors · Clinic Admin · Retara",
  description: "View your clinic doctor roster and onboard specialist accounts.",
};

export default function ClinicAdminDoctorsRoute() {
  return (
    <Suspense fallback={null}>
      <DoctorManagementPage />
    </Suspense>
  );
}
