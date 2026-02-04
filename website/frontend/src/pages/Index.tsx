import { useState } from "react";
import { Bug, Search, Wrench } from "lucide-react"; // Removed BookOpen
import { CodeEditor } from "@/components/CodeEditor";
import { ActionButton } from "@/components/ActionButton";
import { OutputPanel } from "@/components/OutputPanel";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useToast } from "@/hooks/use-toast";
import { queryModel, ActionType } from "../api";

const Index = () => {
  const [code, setCode] = useState("");
  const [output, setOutput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [activeAction, setActiveAction] = useState<ActionType | null>(null);
  const { toast } = useToast();

  const handleAction = async (action: ActionType) => {
    if (!code.trim()) {
      toast({
        title: "No code provided",
        description: "Please paste your buggy code first.",
        variant: "destructive",
      });
      return;
    }

    setIsLoading(true);
    setActiveAction(action);
    setOutput("");

    try {
      const result = await queryModel(code, action); 
      setOutput(result);
    } catch (err: any) {
      setOutput(`Error: ${err.message}`);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-background bg-grid">
      {/* Header */}
      <header className="border-b border-border bg-background/80 backdrop-blur-sm sticky top-0 z-10">
        <div className="container mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-lg bg-primary/10 border border-primary/20">
                <Bug className="w-6 h-6 text-primary" />
              </div>
              <div>
                <h1 className="text-xl font-bold text-gradient">BugFixer</h1>
                <p className="text-xs text-muted-foreground">AI-Powered Code Debugging</p>
              </div>
            </div>
            <ThemeToggle />
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-6 py-8">
        {/* Action Buttons - Now only 2 buttons */}
        <div className="flex flex-wrap gap-3 mb-6">
          <ActionButton
            icon={Search}
            label="Analyze"
            command="/analyze"
            onClick={() => handleAction('analyze')}
            isActive={activeAction === 'analyze'}
            isLoading={isLoading}
          />
          <ActionButton
            icon={Wrench}
            label="Fix"
            command="/fix"
            onClick={() => handleAction('fix')}
            isActive={activeAction === 'fix'}
            isLoading={isLoading}
          />
          {/* Explain ActionButton has been removed */}
        </div>

        {/* Editor and Output */}
        <div className="grid lg:grid-cols-2 gap-6">
          {/* Input Panel */}
          <div className="bg-card rounded-xl border border-border overflow-hidden">
            <CodeEditor
              value={code}
              onChange={setCode}
              placeholder="// Paste your buggy code here..."
              label="input.code"
            />
          </div>

          {/* Output Panel */}
          <OutputPanel
            output={output}
            isLoading={isLoading}
            action={activeAction}
          />
        </div>

        {/* Updated Footer Tip */}
        <div className="mt-8 text-center">
          <p className="text-sm text-muted-foreground">
            Tip: Use <span className="font-mono text-primary">/analyze</span> to find bugs, 
            then <span className="font-mono text-primary">/fix</span> to repair them.
          </p>
        </div>
      </main>
    </div>
  );
};

export default Index;