import { GoogleGenerativeAI } from "@google/generative-ai";

const genAI = new GoogleGenerativeAI(process.env.GEMINI_API_KEY);

export async function generateMCQFromText(inputText) {
  const model = genAI.getGenerativeModel({ model: "gemini-1.5-flash" });

  const prompt = `
You are an MCQ generator.

Generate EXACTLY ${count} multiple-choice questions ONLY from the text provided below.

STRICT RULES:
1. Use ONLY the information inside the text.
2. If a concept is NOT mentioned in the text, do NOT create a question about it.
3. Avoid using your own knowledge or adding external topics.
4. Each question must be directly answerable from the text.
5. No questions about Python, data science, ML, etc. unless the text specifically mentions them.
6. If the text is too short or empty, reply: "Not enough information to generate questions."
7. Output format must be:

Question 1:
A)
B)
C)
D)
Correct Answer:

Text:
${inputText}
`;

  const result = await model.generateContent(prompt);
  return result.response.text();
}