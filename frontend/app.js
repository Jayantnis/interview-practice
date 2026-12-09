"use strict";

const USE_MOCK = true;
const TOTAL_QUESTIONS = 3;

const mockQuestions = [
  "In your own words, what is a dictionary and when would you use one?",
  "How does a dictionary use a key to find its matching value?",
  "What makes a good dictionary key, and can you share a simple example?",
];

const mockFeedback = [
  "Good start. You described the key-value relationship clearly. Let’s build on that.",
  "You’ve got the main idea. Thinking about how keys are looked up helps explain why dictionaries are useful.",
  "Thanks for working through all three questions. Your examples made your reasoning easy to follow.",
];

const screens = {
  setup: document.querySelector("#setup-screen"),
  interview: document.querySelector("#interview-screen"),
  finished: document.querySelector("#finished-screen"),
  report: document.querySelector("#report-screen"),
};

const state = {
  topic: "",
  difficulty: "Medium",
  questionIndex: 0,
  waiting: false,
};

const errorBanner = document.querySelector("#error-banner");
const setupForm = document.querySelector("#setup-form");
const startButton = document.querySelector("#start-button");
const answerForm = document.querySelector("#answer-form");
const answerField = document.querySelector("#answer");
const sendButton = document.querySelector("#send-button");
const messages = document.querySelector("#messages");

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.hidden = false;
  errorBanner.focus();
}

function clearError() {
  errorBanner.textContent = "";
  errorBanner.hidden = true;
}

function showScreen(name) {
  for (const [screenName, element] of Object.entries(screens)) {
    element.hidden = screenName !== name;
  }
  clearError();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function addMessage(role, text) {
  const row = document.createElement("div");
  row.className = `message ${role === "candidate" ? "candidate-message" : "interviewer-message"}`;

  const avatar = document.createElement("div");
  avatar.className = `avatar ${role === "candidate" ? "candidate-avatar" : "interviewer-avatar"}`;
  avatar.setAttribute("aria-hidden", "true");
  avatar.textContent = role === "candidate" ? "Y" : "c";

  const body = document.createElement("div");
  body.className = "message-body";

  const label = document.createElement("p");
  label.className = "message-label";
  label.textContent = role === "candidate" ? "YOU" : "YOUR INTERVIEWER";

  const bubble = document.createElement("div");
  bubble.className = `bubble ${role === "candidate" ? "candidate-bubble" : "interviewer-bubble"}`;
  bubble.textContent = text;

  body.append(label, bubble);
  if (role === "candidate") row.append(body, avatar);
  else row.append(avatar, body);
  messages.append(row);
}

function updateQuestionStatus() {
  const questionNumber = state.questionIndex + 1;
  document.querySelector("#question-count").textContent =
    `${String(questionNumber).padStart(2, "0")} / ${String(TOTAL_QUESTIONS).padStart(2, "0")}`;
  document.querySelector("#question-status").textContent =
    `Question ${questionNumber} of ${TOTAL_QUESTIONS} · Take your time`;
  document.querySelector("#progress-fill").style.width =
    `${(questionNumber / TOTAL_QUESTIONS) * 100}%`;
  document.querySelector("#progress-indicator").setAttribute(
    "aria-label",
    `Question ${questionNumber} of ${TOTAL_QUESTIONS}`,
  );
}

function setWaiting(waiting) {
  state.waiting = waiting;
  answerField.disabled = waiting;
  sendButton.disabled = waiting;
  sendButton.textContent = waiting ? "Thinking…" : "Send answer ↑";
}

function startInterview() {
  state.questionIndex = 0;
  messages.replaceChildren();

  document.querySelector("#interview-context").textContent =
    `${state.topic} · ${state.difficulty.toUpperCase()}`;
  updateQuestionStatus();
  addMessage("interviewer", mockQuestions[0]);
  showScreen("interview");
  answerField.focus();
}

function showFinished() {
  document.querySelector("#finished-topic").textContent = state.topic;
  document.querySelector("#finished-difficulty").textContent = `${state.difficulty} difficulty`;
  document.querySelector("#report-context").textContent =
    `YOUR PRACTICE REPORT · ${state.topic.toUpperCase()}`;
  document.querySelector("#report-difficulty").textContent = `${state.difficulty} difficulty`;
  showScreen("finished");
}

setupForm.addEventListener("submit", (event) => {
  event.preventDefault();
  clearError();
  const topic = document.querySelector("#topic").value.trim();
  const difficulty = new FormData(setupForm).get("difficulty");

  if (topic.length < 1 || topic.length > 80) {
    showError("Enter a topic between 1 and 80 characters.");
    return;
  }
  if (document.querySelector("#topic").value.length > 80) {
    showError("Keep your topic to 80 characters or fewer.");
    return;
  }
  if (!["Easy", "Medium", "Hard"].includes(difficulty)) {
    showError("Choose Easy, Medium, or Hard to begin.");
    return;
  }

  if (!USE_MOCK) {
    showError("Live interviews aren’t connected yet. Please try the practice demo.");
    return;
  }

  state.topic = topic;
  state.difficulty = difficulty;
  startButton.disabled = true;
  startButton.textContent = "Starting your interview…";
  window.setTimeout(() => {
    startButton.disabled = false;
    startButton.textContent = "Start practicing →";
    startInterview();
  }, 300);
});

answerForm.addEventListener("submit", (event) => {
  event.preventDefault();
  clearError();

  if (state.waiting) return;
  const answer = answerField.value.trim();
  if (!answer) {
    showError("Write a short answer before sending.");
    answerField.focus();
    return;
  }

  if (!USE_MOCK) {
    showError("Live replies aren’t connected yet. Your answer hasn’t been sent.");
    return;
  }

  addMessage("candidate", answer);
  answerField.value = "";
  setWaiting(true);

  window.setTimeout(() => {
    try {
      state.questionIndex += 1;
      addMessage("interviewer", mockFeedback[state.questionIndex - 1]);

      if (state.questionIndex >= TOTAL_QUESTIONS) {
        setWaiting(false);
        showFinished();
        return;
      }

      addMessage("interviewer", mockQuestions[state.questionIndex]);
      updateQuestionStatus();
    } catch {
      showError("Something interrupted this practice round. Please start again.");
    } finally {
      setWaiting(false);
    }
  }, 700);
});

document.querySelector("#show-report-button").addEventListener("click", () => {
  showScreen("report");
});

document.querySelector("#practice-again-button").addEventListener("click", () => {
  state.topic = "";
  state.difficulty = "Medium";
  state.questionIndex = 0;
  setupForm.reset();
  showScreen("setup");
  document.querySelector("#topic").focus();
});

document.querySelector("#review-button").addEventListener("click", () => {
  updateQuestionStatus();
  showScreen("interview");
  answerForm.hidden = true;
  document.querySelector("#question-status").textContent = "Interview complete · Review your answers";
});

document.querySelector("#home-link").addEventListener("click", (event) => {
  event.preventDefault();
  state.topic = "";
  state.difficulty = "Medium";
  state.questionIndex = 0;
  setupForm.reset();
  answerForm.hidden = false;
  showScreen("setup");
});

document.querySelector("#topic").addEventListener("input", clearError);
answerField.addEventListener("input", clearError);
