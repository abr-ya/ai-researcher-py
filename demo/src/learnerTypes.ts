import type { MathLevel } from "./mathTutorClient";

export type AccessChange =
  | { kind: "signed-out" }
  | { kind: "suspended"; username: string; notice: string };

export type TimelineEntry = {
  id: number;
  kind: "step" | "hint" | "question";
  text?: string;
  code: string;
  message: string;
  degraded: boolean;
};

export const LEVEL_LABELS: Record<MathLevel, string> = {
  basic: "Базовый",
  standard: "Стандартный",
  challenge: "Сложный",
};

export const LEVEL_DESCRIPTIONS: Record<MathLevel, string> = {
  basic: "Простые уравнения в одно действие",
  standard: "Уравнения с несколькими шагами",
  challenge: "Уравнения с неизвестным в обеих частях",
};
