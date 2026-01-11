import { NextResponse } from 'next/server';
import Replicate from 'replicate';

const replicate = new Replicate({
  auth: process.env.REPLICATE_API_TOKEN,
});

export async function POST(request: Request) {
  let originalPrompt = '';
  try {
    const { prompt } = await request.json();
    originalPrompt = prompt;

    if (!prompt) {
      return NextResponse.json(
        { error: 'Prompt is required' },
        { status: 400 }
      );
    }

    if (!process.env.REPLICATE_API_TOKEN) {
      console.warn("REPLICATE_API_TOKEN not set, returning original prompt");
      return NextResponse.json({ enhancedPrompt: prompt });
    }

    const systemPrompt = "You are a video prompt expert. Enhance the following user prompt to be more descriptive, visual, and suitable for video generation models like Sora and Veo. Keep it under 100 words. If the user prompt is in Russian, the output MUST be in Russian. If the user prompt is in English, the output MUST be in English. Output ONLY the enhanced prompt, no other text.";

    // Use Llama 3 on Replicate
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const output: any = await replicate.run(
      "meta/meta-llama-3-70b-instruct",
      {
        input: {
          prompt: `${systemPrompt}\n\nUser Prompt: ${prompt}`,
          max_tokens: 200,
          temperature: 0.7,
          top_p: 0.9,
        }
      }
    );

    let enhancedPrompt = "";
    if (Array.isArray(output)) {
        enhancedPrompt = output.join("").trim();
    } else if (typeof output === 'string') {
        enhancedPrompt = output.trim();
    } else {
        enhancedPrompt = String(output).trim();
    }

    // Remove any quotes if the model added them
    enhancedPrompt = enhancedPrompt.replace(/^["']|["']$/g, '');

    return NextResponse.json({ enhancedPrompt: enhancedPrompt || prompt });

  } catch (error) {
    console.error("Enhance prompt error:", error);
    // Fallback to original prompt on error
    return NextResponse.json(
      { enhancedPrompt: originalPrompt },
      { status: 200 }
    );
  }
}