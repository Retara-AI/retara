import { DoctorDetail } from "@/components/patient/DoctorDetail";

export const metadata = { title: "Doctor profile" };

export default async function DoctorPage({
  params,
}: {
  params: Promise<{ doctorId: string }>;
}) {
  const { doctorId } = await params;
  return <DoctorDetail key={doctorId} doctorId={doctorId} />;
}
