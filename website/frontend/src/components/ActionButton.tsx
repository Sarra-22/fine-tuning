import { cn } from "@/lib/utils";
import { LucideIcon } from "lucide-react";

interface ActionButtonProps {
  icon: LucideIcon;
  label: string;
  command: string;
  onClick: () => void;
  isActive?: boolean;
  isLoading?: boolean;
}

export function ActionButton({ icon: Icon, label, command, onClick, isActive, isLoading }: ActionButtonProps) {
  return (
    <button
      onClick={onClick}
      disabled={isLoading}
      className={cn(
        "group flex items-center gap-3 px-5 py-3.5 rounded-xl transition-all duration-200",
        "border border-border hover:border-primary/50",
        "bg-card hover:bg-card/80",
        isActive && "border-primary bg-primary/10",
        isLoading && "opacity-50 cursor-not-allowed"
      )}
    >
      <Icon className={cn(
        "w-5 h-5 transition-colors",
        isActive ? "text-primary" : "text-muted-foreground group-hover:text-primary"
      )} />
      <div className="flex flex-col items-start">
        <span className={cn(
          "font-medium text-sm transition-colors",
          isActive ? "text-foreground" : "text-foreground/80"
        )}>
          {label}
        </span>
        <span className="text-xs text-muted-foreground font-mono">{command}</span>
      </div>
    </button>
  );
}
