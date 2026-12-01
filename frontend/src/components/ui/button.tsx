import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex select-none items-center justify-center gap-2 whitespace-nowrap rounded-full text-sm font-medium transition-[background-color,box-shadow,transform,opacity] duration-200 active:scale-[0.97] focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        // Solid accent with a top highlight, like iOS filled buttons.
        default:
          "bg-primary bg-[linear-gradient(180deg,oklch(1_0_0/0.22),oklch(1_0_0/0))] text-primary-foreground shadow-[0_8px_24px_-8px_var(--primary),inset_0_1px_0_oklch(1_0_0/0.35)] hover:brightness-110",
        destructive:
          "bg-destructive bg-[linear-gradient(180deg,oklch(1_0_0/0.2),oklch(1_0_0/0))] text-destructive-foreground shadow-[0_8px_24px_-8px_var(--destructive),inset_0_1px_0_oklch(1_0_0/0.3)] hover:brightness-110",
        outline: "glass-subtle text-foreground hover:bg-glass-hover",
        secondary: "glass-subtle text-secondary-foreground hover:bg-glass-hover",
        ghost: "text-foreground hover:bg-glass-hover",
        link: "rounded-md text-primary underline-offset-4 hover:underline active:scale-100",
      },
      size: {
        default: "h-11 px-5",
        sm: "h-9 px-4",
        lg: "h-12 px-7 text-base",
        icon: "h-10 w-10",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, loading = false, children, disabled, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        disabled={disabled || loading}
        {...props}
      >
        {asChild ? (
          children
        ) : (
          <>
            {loading && <Loader2 className="animate-spin" aria-hidden />}
            {children}
          </>
        )}
      </Comp>
    );
  },
);
Button.displayName = "Button";
