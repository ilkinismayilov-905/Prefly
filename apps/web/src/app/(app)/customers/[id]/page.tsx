import { CustomerProfileScreen } from "@/features/customers";

export default async function CustomerPage({ params }: PageProps<"/customers/[id]">) {
  const { id } = await params;
  return <CustomerProfileScreen id={id} />;
}
