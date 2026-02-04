export type ActionType = "analyze" | "fix";

/**
 * 2026 Optimized Public API Client
 * Updated parsing logic to include unit tests and fix missing 'assert' lines.
 */
export async function queryModel(code: string, task: ActionType): Promise<string> {
    const API_URL = "https://hannounaaa-phi2-python-bugfixer-api.hf.space/analyze";

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            mode: "cors", 
            headers: { 
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ code, task }),
        });

        if (!response.ok) {
            const errText = await response.text();
            return `API Error: ${response.status} - ${errText}`;
        }

        const data = await response.json();

        // 1. Handle 'fix' task: Return the corrected code block
        if (task === 'fix' && data.fixedCode) {
            return data.fixedCode;
        }

        // 2. Handle 'analyze' task: Merge explanation and tests
        // This ensures that lines starting with "assert" in the tests field are displayed.
        //let displayOutput = data.explanation || data.text || data.result || "";

        //if (data.tests) {
            // Appending tests ensures the "Example Test" section isn't empty
        //    displayOutput += `\n\n### Unit Tests & Examples:\n${data.tests}`;
        //}

        // Fallback for different model response structures
        //if (!displayOutput && Array.isArray(data)) {
        //    displayOutput = data[0].generated_text;
        //}

        //return displayOutput || `Success, but no text found. Raw: ${JSON.stringify(data)}`;

        if (task === 'analyze') {
            return [
                data.detectedBugs?.join("\n") || "",
                data.fixedCode || "",
                data.explanation || ""
            ].filter(Boolean).join("\n\n");
        }

    } catch (error) {
        console.error("Fetch Error:", error);
        return "Connection Error: Ensure your 'Allow CORS' extension is active and the Space is Running.";
    }
}