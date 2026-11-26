import { Badge } from "@/components/ui/primitives";
import { scoreTone } from "@/lib/utils";

export function ScoreBadge({ value }: { value: number }) {
  return <Badge tone={scoreTone(value)}>{value}%</Badge>;
}
