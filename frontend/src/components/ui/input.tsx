import * as React from "react";
import { cn } from "@/lib/utils";

const fieldBase =
  "glass-subtle flex h-11 w-full rounded-xl px-4 text-base text-foreground transition-[background-color,box-shadow] placeholder:text-muted-foreground/80 hover:bg-glass-hover focus-visible:bg-glass-strong focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50 aria-[invalid=true]:ring-2 aria-[invalid=true]:ring-destructive/50 md:text-sm";

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, type, ...props }, ref) => (
    <input type={type} ref={ref} className={cn(fieldBase, className)} {...props} />
  ),
);
Input.displayName = "Input";

export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className, ...props }, ref) => (
    <select
      ref={ref}
      className={cn(
        fieldBase,
        "cursor-pointer appearance-none bg-[url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%23889' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m4 6 4 4 4-4'/%3E%3C/svg%3E\")] bg-[length:16px] bg-[position:right_0.9rem_center] bg-no-repeat pr-10 [&>option]:bg-background [&>option]:text-foreground",
        className,
      )}
      {...props}
    />
  ),
);
Select.displayName = "Select";
