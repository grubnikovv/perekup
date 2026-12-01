import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { NAV } from "@/lib/nav";

/** Honest placeholder for sections that arrive in later stages: no fake data. */
export function StagePlaceholder({ href }: { href: string }) {
  const item = NAV.find((i) => i.href === href);
  if (!item) return null;
  const Icon = item.icon;
  return (
    <>
      <PageHeader title={item.label} />
      <Card className="flex flex-col items-center gap-4 px-6 py-14 text-center sm:py-20">
        <span className="glass-subtle grid size-16 place-items-center rounded-2xl">
          <Icon className="size-7 text-primary" aria-hidden />
        </span>
        <Badge variant="secondary">в разработке</Badge>
        <p className="text-xl font-semibold tracking-tight">Раздел появится на этапе {item.stage}</p>
        <p className="max-w-md text-sm text-muted-foreground">{item.description}</p>
      </Card>
    </>
  );
}
