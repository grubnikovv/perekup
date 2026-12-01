import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
  {
    variants: {
      variant: {
        default: "bg-primary/12 text-primary ring-primary/20",
        secondary: "bg-glass-subtle text-muted-foreground ring-glass-border",
        success: "bg-success/15 text-success ring-success/25",
        warning: "bg-warning/20 text-foreground ring-warning/35",
        destructive: "bg-destructive/12 text-destructive ring-destructive/25",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export function Badge({
  className,
  variant,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & VariantProps<typeof badgeVariants>) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
