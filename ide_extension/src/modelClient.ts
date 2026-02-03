/**
 * Model integration layer - HuggingFace Space API Integration
*/

export interface ModelResponse{
    text: string;
    detectedBugs: string[];
    fixedCode?: string;
    error?: string | null;
    explanation?: string;
    whyFix?: string;
    tests?: string;
}

export interface ModelConfig{
    hfSpaceUrl: string ;
}

/**
 * Query the Phi-2 bug fixer model on HuggingFace Space
 */
export async function queryModel(
    code: string,
    task: 'analyze' | 'fix' | 'chat',
    config: ModelConfig,
    useBaseModel: boolean = false
): Promise<ModelResponse> {
    try {
        const url = `${config.hfSpaceUrl}/analyze`;
        const payload = {
            code,
            task,
            use_base_model: useBaseModel,
        };

        console.log("OUTGOING PAYLOAD:", JSON.stringify(payload));

        const response = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
            });

        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(`API error: ${response.status} - ${errorText}`);
        }

        const data = await response.json() as {
            text: string;
            detectedBugs: string[];
            fixedCode?: string;
            error?: string | null;
            explanation?: string;
            whyFix?: string;
            tests?: string;
        };

        // Debug logging
        console.log('=== API RESPONSE ===');
        console.log(JSON.stringify(data, null, 2));
        console.log('===================');

        // return the response directly from API
        return {
            text: data.text,
            detectedBugs: data.detectedBugs || [],
            fixedCode: data.fixedCode,
            error: data.error,
            explanation: data.explanation,
            whyFix: data.whyFix,
            tests: data.tests
        };

    } catch (error: any) {
        return {
            text: `Error: ${error.message}`,
            detectedBugs: [],
            error: error.message
        };
    }
}