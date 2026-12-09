"use strict";

const MAX_QUESTIONS = 6;

async function requestJson(url, options = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers: { "Content-Type": "application/json", ...options.headers },
    });
  } catch {
    throw new Error("Could not reach the server. Check your connection and try again.");
  }

  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response. Please try again.");
  }
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "Something went wrong. Please try again.");
  }
  return body;
}

function showError(element, message) {
  element.textContent = message;
  element.hidden = false;
}

function setBusy(button, busy, busyText, readyText) {
  button.disabled = busy;
  button.textContent = busy ? busyText : readyText;
}

function setupPage() {
  const form = document.querySelector("#setup-form");
  if (!form) return;

  const error = document.querySelector("#setup-error");
  const button = document.querySelector("#start-button");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.hidden = true;
    const data = new FormData(form);
    setBusy(button, true, "Starting your interview…", "Start practicing →");
    try {
      const result = await requestJson("/api/interviews", {
        method: "POST",
        body: JSON.stringify({
          topic: data.get("topic"),
          difficulty: data.get("difficulty"),
        }),
      });
      sessionStorage.setItem("interviewId", result.interview_id);
      window.location.assign("/interview");
    } catch (reason) {
      showError(error, reason.message);
    } finally {
      setBusy(button, false, "", "Start practicing →");
    }
  });
}

function addMessage(container, role, text) {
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
  container.append(row);
}

function renderTranscript(container, transcript) {
  container.replaceChildren();
  for (const message of transcript) addMessage(container, message.role, message.text);
}

function interviewPage() {
  const form = document.querySelector("#answer-form");
  if (!form) return;

  const interviewId = sessionStorage.getItem("interviewId");
  const error = document.querySelector("#interview-error");
  const messages = document.querySelector("#messages");
  const button = document.querySelector("#send-button");
  const answer = document.querySelector("#answer");
  let sending = false;
  let interviewState;

  function showQuestionStatus(state) {
    document.querySelector("#interview-topic").textContent =
      `${state.topic} · ${state.difficulty.toUpperCase()}`;
    document.querySelector("#question-count").textContent =
      `${String(state.question_number).padStart(2, "0")} / ${String(MAX_QUESTIONS).padStart(2, "0")}`;
    document.querySelector("#question-status").textContent =
      `Question ${state.question_number} of ${MAX_QUESTIONS} · Take your time`;
    document.querySelector("#progress-fill").style.width =
      `${(state.question_number / MAX_QUESTIONS) * 100}%`;
  }

  async function loadInterview() {
    if (!interviewId) {
      showError(error, "No interview is open. Start a new practice session.");
      form.hidden = true;
      return;
    }
    try {
      const state = await requestJson(`/api/interviews/${encodeURIComponent(interviewId)}`);
      interviewState = state;
      showQuestionStatus(state);
      renderTranscript(messages, state.transcript);
      if (state.finished) document.querySelector("#report-link").hidden = false;
      else form.hidden = false;
    } catch (reason) {
      showError(error, reason.message);
      form.hidden = true;
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (sending || !answer.value.trim()) return;
    sending = true;
    error.hidden = true;
    setBusy(button, true, "Sending…", "Send answer ↑");
    try {
      const result = await requestJson(
        `/api/interviews/${encodeURIComponent(interviewId)}/answers`,
        { method: "POST", body: JSON.stringify({ answer: answer.value }) },
      );
      const submittedAnswer = answer.value;
      answer.value = "";
      if (result.finished) {
        addMessage(messages, "candidate", submittedAnswer);
        window.location.assign("/report");
        return;
      }
      addMessage(messages, "candidate", submittedAnswer);
      addMessage(messages, "interviewer", `${result.feedback}\n\n${result.question}`);
      interviewState.question_number = result.question_number;
      showQuestionStatus(interviewState);
      messages.lastElementChild?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    } catch (reason) {
      showError(error, reason.message);
    } finally {
      sending = false;
      setBusy(button, false, "", "Send answer ↑");
    }
  });

  loadInterview();
}

function appendList(list, entries, asChips = false) {
  list.replaceChildren();
  for (const entry of entries) {
    const item = document.createElement(asChips ? "span" : "li");
    item.textContent = entry;
    list.append(item);
  }
  if (entries.length === 0) {
    const item = document.createElement(asChips ? "span" : "li");
    item.textContent = "Nothing to add this time.";
    list.append(item);
  }
}

async function reportPage() {
  const error = document.querySelector("#report-error");
  const interviewId = sessionStorage.getItem("interviewId");
  if (!interviewId) {
    showError(error, "No completed interview was found. Start a new practice session.");
    return;
  }
  try {
    const state = await requestJson(`/api/interviews/${encodeURIComponent(interviewId)}`);
    if (!state.finished || !state.report) {
      showError(error, "This interview isn't finished yet. Complete all questions to see your report.");
      return;
    }
    const report = state.report;
    document.querySelector("#report-topic").textContent =
      `YOUR PRACTICE REPORT · ${state.topic.toUpperCase()}`;
    document.querySelector("#score").textContent = String(report.score);
    document.querySelector("#verdict").textContent = report.verdict;
    document.querySelector("#verdict").classList.toggle("verdict-fail", report.verdict === "Fail");
    document.querySelector("#score-message").textContent =
      report.verdict === "Pass"
        ? "You have a strong foundation. Keep practicing how you explain the details."
        : "Every practice round is progress. Use these notes to guide your next one.";
    document.querySelector("#difficulty").textContent = `${state.difficulty} difficulty`;
    appendList(document.querySelector("#strengths"), report.strengths);
    appendList(document.querySelector("#improvements"), report.improvements);
    appendList(document.querySelector("#topics-to-revise"), report.topics_to_revise, true);
  } catch (reason) {
    showError(error, reason.message);
  }
}

setupPage();
interviewPage();
if (document.body.dataset.page === "report") reportPage();
