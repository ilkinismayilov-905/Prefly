import { ImportDetailScreen } from "@/features/imports";

export default async function ImportPage({ params }: PageProps<"/imports/[id]">) {
  const { id } = await params;
  return <ImportDetailScreen id={id} />;
}
