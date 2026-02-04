import { Textarea } from "@/components/ui/textarea";

interface CodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  readOnly?: boolean;
  label?: string;
}

export function CodeEditor({ value, onChange, placeholder, readOnly, label }: CodeEditorProps) {
  return (
    <div className="flex flex-col h-full">
      {label && (
        <div className="flex items-center gap-2 px-4 py-3 border-b border-border bg-card/50">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-destructive/60" />
            <div className="w-3 h-3 rounded-full bg-warning/60" />
            <div className="w-3 h-3 rounded-full bg-success/60" />
          </div>
          <span className="text-sm text-muted-foreground font-medium ml-2">{label}</span>
        </div>
      )}
      <Textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        readOnly={readOnly}
        className="flex-1 resize-none font-mono text-sm leading-relaxed bg-code-bg border-0 rounded-none focus-visible:ring-0 focus-visible:ring-offset-0 p-4 min-h-[300px] placeholder:text-muted-foreground/50"
        spellCheck={false}
      />
    </div>
  );
}
