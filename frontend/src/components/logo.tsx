import Link from "next/link";
import { cn } from "@/lib/utils";

export function Logo({ className, href = "/" }: { className?: string; href?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2 font-bold tracking-tight", className)}>
      <span className="grid size-8 place-items-center rounded-lg bg-primary text-sm text-primary-foreground">P</span>
      <span>
        PEREKUP<span className="text-primary">.RF</span>
      </span>
    </Link>
  );
}
