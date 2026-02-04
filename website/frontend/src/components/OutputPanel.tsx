import { Bug, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

interface OutputPanelProps {
  output: string;
  isLoading: boolean;
  action: string | null;
}

export function OutputPanel({ output, isLoading, action }: OutputPanelProps) {
  const getActionLabel = () => {
    switch (action) {
      case 'analyze': return 'Analysis';
      case 'fix': return 'Fixed Code';
      case 'explain': return 'Explanation';
      default: return 'Output';
    }
  };

  return (
    <div className="flex flex-col h-full bg-card rounded-xl border border-border overflow-hidden">
      <div className="flex items-center gap-2 px-4 py-3 border-b border-border bg-card/50">
        <div className="flex gap-1.5">
          <div className="w-3 h-3 rounded-full bg-destructive/60" />
          <div className="w-3 h-3 rounded-full bg-warning/60" />
          <div className="w-3 h-3 rounded-full bg-success/60" />
        </div>
        <span className="text-sm text-muted-foreground font-medium ml-2">
          {action ? getActionLabel() : 'Output'}
        </span>
      </div>
      
      <div className="flex-1 p-4 overflow-auto">
        {isLoading ? (
          <div className="flex flex-col items-center justify-center h-full gap-4">
            <Loader2 className="w-8 h-8 text-primary animate-spin" />
            <span className="text-sm text-muted-foreground">Processing your code...</span>
          </div>
        ) : output ? (
          <pre className={cn(
            "font-mono text-sm leading-relaxed whitespace-pre-wrap",
            action === 'fix' && "text-foreground",
            action === 'analyze' && "text-info",
            action === 'explain' && "text-foreground/90"
          )}>
            {output}
          </pre>
        ) : (
          <div className="flex flex-col items-center justify-center h-full gap-4 text-muted-foreground">
            <Bug className="w-12 h-12 opacity-30" />
            <div className="text-center">
              <p className="text-sm">No output yet</p>
              <p className="text-xs mt-1 opacity-70">Paste your buggy code and select an action</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
