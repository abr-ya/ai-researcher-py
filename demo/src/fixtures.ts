export type TutorUsage = {
  promptTokens: number;
  completionTokens: number;
};

export type TutorFixture =
  | { kind: "idle" }
  | { kind: "pending" }
  | { kind: "result"; answer: string; usage: TutorUsage | null }
  | { kind: "failure" };

export const TECH_LABEL =
  "Техническое демо Math Tutor: ограниченная проверка модели, не продуктовый тьютор";

export const FIXED_QUESTION = "Объясни, как решить уравнение 2x + 3 = 11";

export const tutorFixtures = {
  idle: { kind: "idle" },
  pending: { kind: "pending" },
  "result-with-usage": {
    kind: "result",
    answer:
      "Вычтем 3 из обеих частей: 2x = 8. Разделим обе части на 2: x = 4.",
    usage: { promptTokens: 214, completionTokens: 96 },
  },
  "result-unknown-usage": {
    kind: "result",
    answer:
      "Вычтем 3 из обеих частей: 2x = 8. Разделим обе части на 2: x = 4.",
    usage: null,
  },
  failure: { kind: "failure" },
} as const satisfies Record<string, TutorFixture>;

export type TutorFixtureId = keyof typeof tutorFixtures;
