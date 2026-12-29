import { OwnerHandoverPage } from "@/components/mechanic/pages";

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <OwnerHandoverPage caseId={id} />;
}
