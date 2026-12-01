import Link from "next/link";
import { cn } from "@/lib/utils";

export function Logo({ className, href = "/" }: { className?: string; href?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2 font-bold tracking-tight", className)}>
      <span className="grid size-9 place-items-center rounded-xl bg-primary bg-[linear-gradient(145deg,oklch(1_0_0/0.35),oklch(1_0_0/0))] text-sm text-primary-foreground shadow-[0_6px_16px_-6px_var(--primary),inset_0_1px_0_oklch(1_0_0/0.4)]">P</span>
      <span>
        PEREKUP<span className="text-primary">.RF</span>
      </span>
    </Link>
  );
}
