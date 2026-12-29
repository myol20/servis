import { NewCasePage } from "@/components/cases/pages";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ arac?: string | string[] }>;
}) {
  const { arac } = await searchParams;
  return <NewCasePage vehicleId={typeof arac === "string" ? arac : undefined} />;
}
