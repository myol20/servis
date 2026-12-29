import { ServicesPage } from "@/components/services/pages";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ vaka?: string | string[] }>;
}) {
  const { vaka } = await searchParams;
  return <ServicesPage caseId={typeof vaka === "string" ? vaka : undefined} />;
}
