import { AskPage } from "@/components/ask/AskPanel";

export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ arac?: string | string[] }>;
}) {
  const { arac } = await searchParams;
  return <AskPage vehicleId={typeof arac === "string" ? arac : undefined} />;
}
