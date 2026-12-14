export const SAMPLE_FILENAME = "harbor-and-pine.md";

export const SAMPLE_PROMPTS = [
  "Who is the head archivist?",
  "What are the reading room hours?",
  "What is the FY2025 digitization budget?",
];

export const ACCEPTED_EXTENSIONS = [".pdf", ".txt", ".md", ".markdown"];

export function isAcceptedFile(name: string): boolean {
  const lower = name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((extension) => lower.endsWith(extension));
}
