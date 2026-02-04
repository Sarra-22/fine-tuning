import React, { useState } from "react";
import { queryModel } from "./api";

export default function Chat() {
  const [code, setCode] = useState("");
  const [task, setTask] = useState<"analyze" | "fix" | "explain">("analyze");
  const [response, setResponse] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async () => {
    setLoading(true);
    setResponse(""); // clear previous
    try {
      const text = await queryModel(code, task);
      setResponse(text);
    } catch (err: any) {
      setResponse(`Error: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: "800px", margin: "0 auto" }}>
      <h2>AI Code Assistant</h2>

      <label>
        Task:
        <select value={task} onChange={(e) => setTask(e.target.value as any)}>
          <option value="analyze">Analyze Bugs</option>
          <option value="fix">Fix Code</option>
          <option value="explain">Explain Bugs</option>
        </select>
      </label>

      <br /><br />

      <textarea
        value={code}
        onChange={(e) => setCode(e.target.value)}
        placeholder="Paste your Python code here..."
        rows={10}
        cols={80}
      />

      <br /><br />

      <button onClick={handleSubmit} disabled={loading}>
        {loading ? "Running..." : "Run"}
      </button>

      <pre style={{ whiteSpace: "pre-wrap", marginTop: "20px" }}>{response}</pre>
    </div>
  );
}
