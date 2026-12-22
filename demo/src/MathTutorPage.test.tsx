import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MathTutorPage } from "./MathTutorPage";
import {
  FIXED_QUESTION,
  TECH_LABEL,
  tutorFixtures,
} from "./fixtures";

afterEach(cleanup);

describe("MathTutorPage", () => {
  it("shows the technical label and the fixed question without claiming a model answer", () => {
    render(<MathTutorPage />);

    expect(screen.getByText(TECH_LABEL)).toBeTruthy();
    expect(screen.getByText(FIXED_QUESTION)).toBeTruthy();
    expect(screen.getByText(/не ответ модели/i)).toBeTruthy();
  });

  it("starts in the idle state and previews the pending state", () => {
    render(<MathTutorPage />);

    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Выберите фикстуру",
    );

    fireEvent.click(screen.getByRole("button", { name: "Ожидание ответа" }));
    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Ожидание ответа…",
    );
  });

  it("previews the sample result with fixture usage", () => {
    render(<MathTutorPage />);

    fireEvent.click(
      screen.getByRole("button", { name: "Результат с usage" }),
    );

    const state = screen.getByTestId("fixture-state");
    const result = tutorFixtures["result-with-usage"];
    if (result.kind !== "result") {
      throw new Error("fixture must be a result");
    }
    expect(state.textContent).toContain(result.answer);
    expect(state.textContent).toContain("prompt 214");
    expect(state.textContent).toContain("completion 96");
    expect(state.textContent).toContain("примерные данные");
  });

  it("shows unknown usage as unknown", () => {
    render(<MathTutorPage />);

    fireEvent.click(
      screen.getByRole("button", { name: "Результат без usage" }),
    );

    const state = screen.getByTestId("fixture-state");
    expect(state.textContent).toContain("неизвестно");
    expect(state.textContent).not.toContain("prompt");
  });

  it("previews the failure state and recovers to idle", () => {
    render(<MathTutorPage />);

    fireEvent.click(screen.getByRole("button", { name: "Сбой" }));
    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Не удалось получить ответ",
    );

    fireEvent.click(
      screen.getByRole("button", { name: "Вернуться к начальному состоянию" }),
    );
    expect(screen.getByTestId("fixture-state").textContent).toContain(
      "Выберите фикстуру",
    );
  });
});
