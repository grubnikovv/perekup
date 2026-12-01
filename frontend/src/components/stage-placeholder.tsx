import { Construction } from "lucide-react";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { NAV } from "@/lib/nav";

/** Honest placeholder for sections that arrive in later stages: no fake data. */
export function StagePlaceholder({ href }: { href: string }) {
  const item = NAV.find((i) => i.href === href);
  if (!item) return null;
  return (
    <>
      <PageHeader title={item.label} />
      <Card>
        <CardContent className="flex flex-col items-center gap-3 py-14 text-center sm:py-20">
          <Construction className="size-10 text-muted-foreground" aria-hidden />
          <p className="text-lg font-semibold">Раздел появится на этапе {item.stage}</p>
          <p className="max-w-md text-sm text-muted-foreground">{item.description}</p>
        </CardContent>
      </Card>
    </>
  );
}
