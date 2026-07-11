import Badge from "../ui/Badge";

export default function StatusBadge({ status }: { status: string }) {
  return <Badge status={status} />;
}
