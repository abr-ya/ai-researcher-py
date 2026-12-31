"use strict";
/* UI reference for React implementation: all examples/feedback below are hardcoded.
   Replace mock session operations with the existing authenticated demo API client.
   Backend session snapshot must remain authoritative; never ship these fixture answers,
   client-side verdicts or simulated tutor responses in the production bundle. */
const exercises = {
  basic: [
    {
      eq: "x + 5 = 12",
      steps: ["x = 7"],
      hints: [
        [
          "Как убрать +5 слева, не нарушив равенство?",
          "Вычти 5 из обеих частей. Запиши получившееся равенство.",
        ],
      ],
    },
    {
      eq: "x − 4 = 9",
      steps: ["x = 13"],
      hints: [
        [
          "Как убрать −4 слева?",
          "Прибавь 4 к обеим частям. Запиши новое равенство.",
        ],
      ],
    },
  ],
  standard: [
    {
      eq: "3x + 5 = 20",
      steps: ["3x = 15", "x = 5"],
      hints: [
        [
          "Посмотри на число, которое прибавлено к 3x. Как его убрать?",
          "Вычти 5 из обеих частей. Запиши новое равенство.",
        ],
        [
          "Как превратить 3x в x?",
          "Раздели обе части на 3. Запиши новое равенство.",
        ],
      ],
    },
    {
      eq: "2x + 4 = 16",
      steps: ["2x = 12", "x = 6"],
      hints: [
        ["Как убрать слагаемое +4?", "Вычти 4 из обеих частей."],
        ["Как оставить только x слева?", "Раздели обе части на 2."],
      ],
    },
  ],
  challenge: [
    {
      eq: "3x + 2 = x + 12",
      steps: ["2x + 2 = 12", "2x = 10", "x = 5"],
      hints: [
        ["Собери слагаемые с x в одной части.", "Вычти x из обеих частей."],
        ["Как убрать +2 слева?", "Вычти 2 из обеих частей."],
        ["Как убрать коэффициент при x?", "Раздели обе части на 2."],
      ],
    },
    {
      eq: "4x + 3 = x + 15",
      steps: ["3x + 3 = 15", "3x = 12", "x = 4"],
      hints: [
        ["Собери слагаемые с x в одной части.", "Вычти x из обеих частей."],
        ["Как убрать +3 слева?", "Вычти 3 из обеих частей."],
        ["Как оставить x слева?", "Раздели обе части на 3."],
      ],
    },
  ],
};
const $ = (id) => document.getElementById(id);
const labels = {
  basic: "Начальный",
  standard: "Обычный",
  challenge: "Сложный",
};
let level = "standard",
  screen = "home",
  active = null,
  indexByLevel = { basic: 0, standard: 0, challenge: 0 },
  stepIndex = 0,
  usedHints = 0,
  hintLevel = 0,
  questionCount = 0;
function navigate(name) {
  screen = name;
  for (const id of ["home", "work", "complete"]) $(id).hidden = id !== name;
  window.scrollTo(0, 0);
  $(name + "-title").focus({ preventScroll: true });
}
function pick(value) {
  level = value;
  document
    .querySelectorAll(".level")
    .forEach((button) =>
      button.setAttribute(
        "aria-pressed",
        String(button.dataset.level === level),
      ),
    );
}
function feedback(type, title, message) {
  $("feedback").className = "feedback " + type;
  $("feedback").replaceChildren();
  const strong = document.createElement("strong");
  strong.textContent = title;
  const span = document.createElement("span");
  span.textContent = message;
  $("feedback").append(strong, span);
}
function history(eq, type, message, label) {
  const li = document.createElement("li");
  li.className = "history-item " + type;
  const dot = document.createElement("span");
  dot.className = "status-dot";
  dot.setAttribute("aria-hidden", "true");
  dot.textContent = type === "good" ? "✓" : type === "bad" ? "!" : "·";
  const content = document.createElement("div");
  const equation = document.createElement("div");
  equation.className = "history-eq";
  equation.textContent = eq;
  const copy = document.createElement("div");
  copy.className = "history-copy";
  copy.textContent = message;
  content.append(equation, copy);
  const tag = document.createElement("span");
  tag.className = "history-tag";
  tag.textContent = label;
  li.append(dot, content, tag);
  $("history").append(li);
}
function chat(message, student = false) {
  const div = document.createElement("div");
  div.className = "message" + (student ? " student" : "");
  div.textContent = message;
  $("tutor-log").append(div);
  $("tutor-log").scrollTop = $("tutor-log").scrollHeight;
}
function updateHints() {
  $("hint").disabled = hintLevel >= 2;
  $("hint-note").textContent =
    hintLevel >= 2
      ? "Подсказки на этот шаг использованы"
      : `Осталось подсказок на этот шаг: ${2 - hintLevel}`;
}
function start() {
  active = exercises[level][indexByLevel[level] % exercises[level].length];
  indexByLevel[level]++;
  stepIndex = 0;
  usedHints = 0;
  hintLevel = 0;
  questionCount = 0;
  $("difficulty").textContent = labels[level];
  $("original").textContent = active.eq;
  $("current").textContent = active.eq;
  $("step-counter").textContent = "Шаг 1";
  $("step-input").value = "";
  $("step-input").placeholder = "Например: ax = b";
  $("question-input").value = "";
  $("question-input").disabled = false;
  $("ask").disabled = false;
  $("history").replaceChildren();
  $("tutor-log").replaceChildren();
  history(active.eq, "neutral", "Начальное уравнение", "Старт");
  chat(
    "Привет! Начни с равенства. Если не знаешь, что делать дальше, попроси подсказку.",
  );
  feedback(
    "info",
    "Начнём!",
    "Подумай, какую операцию можно выполнить с обеими частями.",
  );
  updateHints();
  navigate("work");
}
function normalize(s) {
  return s
    .toLowerCase()
    .replace(/\s+/g, "")
    .replace(/х/g, "x")
    .replace(/−/g, "-")
    .replace(/\*/g, "");
}
function same(a, b) {
  const x = normalize(a),
    y = normalize(b);
  if (x === y) return true;
  const parts = x.split("=");
  return parts.length === 2 && parts.reverse().join("=") === y;
}
$("step-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const input = $("step-input").value.trim();
  if (!input) return;
  if (!/^[xх0-9+−\-*/()=\s]+$/i.test(input) || input.split("=").length !== 2) {
    feedback(
      "bad",
      "Проверь запись",
      "Запиши одно равенство, например ax = b.",
    );
    return;
  }
  const expected = active.steps[stepIndex];
  if (!same(input, expected)) {
    feedback(
      "info",
      "Этот шаг не совпадает с примером",
      "В локальном макете поддерживается только заранее заданная последовательность. В рабочей версии проверку выполняет математическое ядро.",
    );
    history(input, "bad", "Не принят в демонстрационном сценарии", "Попытка");
    return;
  }
  const final = stepIndex === active.steps.length - 1;
  history(
    expected,
    "good",
    final ? "Уравнение решено" : "Равенство принято",
    final ? "Решено" : "Верно",
  );
  stepIndex++;
  $("current").textContent = expected;
  $("step-input").value = "";
  hintLevel = 0;
  updateHints();
  if (final) {
    $("completion-original").textContent = active.eq;
    $("completion-result").textContent = expected;
    $("stat-steps").textContent = stepIndex;
    $("stat-hints").textContent = usedHints;
    navigate("complete");
    return;
  }
  $("step-counter").textContent = "Шаг " + (stepIndex + 1);
  feedback(
    "good",
    "Верный шаг!",
    "Текущее уравнение обновлено. Продолжай, чтобы оставить x отдельно.",
  );
  $("step-input").focus();
});
$("hint").addEventListener("click", () => {
  if (hintLevel >= 2) return;
  chat(active.hints[stepIndex][hintLevel]);
  usedHints++;
  hintLevel++;
  updateHints();
});
$("question-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = $("question-input").value.trim();
  if (!q || questionCount >= 3) return;
  chat(q, true);
  const lower = q.toLowerCase();
  let answer =
    "Уравнение похоже на весы: выполняй одинаковую операцию с обеими частями, чтобы сохранить равенство. " +
    active.hints[stepIndex][0];
  if (/ответ|решени[ея]|сколько.*x/.test(lower))
    answer = "Давай найдём x самостоятельно. " + active.hints[stepIndex][0];
  else if (/дел|коэффициент/.test(lower))
    answer =
      "Чтобы убрать множитель перед x, нужно разделить обе части равенства на этот множитель. Равенство сохранится.";
  else if (/выч|прибав|перенос/.test(lower))
    answer =
      "Если прибавить или вычесть одно число с обеих сторон, равенство сохранится. Это помогает убрать лишнее слагаемое.";
  chat(answer);
  $("question-input").value = "";
  questionCount++;
  if (questionCount >= 3) {
    $("ask").disabled = true;
    $("question-input").disabled = true;
    chat(
      "Лимит вопросов в этом макете достигнут. Можно продолжить решение или использовать доступную подсказку.",
    );
  }
});
function leave() {
  if (screen === "work") $("confirm").showModal();
  else navigate("home");
}
$("confirm-leave").addEventListener("click", () => {
  $("confirm").close();
  active = null;
  navigate("home");
});
$("brand").addEventListener("click", leave);
$("change").addEventListener("click", leave);
$("start").addEventListener("click", start);
$("next").addEventListener("click", start);
$("home-done").addEventListener("click", () => navigate("home"));
document
  .querySelectorAll(".level")
  .forEach((el) => el.addEventListener("click", () => pick(el.dataset.level)));
