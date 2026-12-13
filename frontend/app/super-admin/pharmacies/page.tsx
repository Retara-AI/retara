import type { Metadata } from "next";
import { OrganizationDirectory } from "@/components/super-admin/OrganizationDirectory";

export const metadata: Metadata = {
  title: "Pharmacies · Super Admin · Retara",
  description: "Create pharmacy branch user accounts and send temporary credentials.",
};

export default function SuperAdminPharmaciesPage() {
  return <OrganizationDirectory role="pharmacy_user" />;
}
