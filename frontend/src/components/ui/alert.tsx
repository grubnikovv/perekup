import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import { cn } from "@/lib/utils";

const styles = {
  info: "bg-primary/10 ring-primary/20 [&_svg]:text-primary",
  success: "bg-success/12 ring-success/25 [&_svg]:text-success",
  error: "bg-destructive/10 ring-destructive/25 text-destructive",
  warning: "bg-warning/15 ring-warning/35 [&_svg]:text-warning",
};
const icons = { info: Info, success: CheckCircle2, error: AlertTriangle, warning: AlertTriangle };

export function Alert({
  variant = "info",
  title,
  children,
  className,
}: {
  variant?: keyof typeof styles;
  title?: string;
  children?: React.ReactNode;
  className?: string;
}) {
  const Icon = icons[variant];
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={cn("flex gap-3 rounded-2xl p-3.5 text-sm ring-1 ring-inset backdrop-blur-md", styles[variant], className)}
    >
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div>{children}</div>}
      </div>
    </div>
  );
}
