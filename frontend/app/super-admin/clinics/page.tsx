import type { Metadata } from "next";
import { OrganizationDirectory } from "@/components/super-admin/OrganizationDirectory";

export const metadata: Metadata = {
  title: "Eye Clinics · Super Admin · Retara",
  description: "Create eye clinic administrator accounts and send temporary credentials.",
};

export default function SuperAdminClinicsPage() {
  return <OrganizationDirectory role="clinic_admin" />;
}
