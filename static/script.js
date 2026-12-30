const chatForm = document.getElementById("chat-form");
const questionInput = document.getElementById("question-input");
const sendButton = document.getElementById("send-button");
const chatMessages = document.getElementById("chat-messages");
const loadingIndicator = document.getElementById("loading-indicator");
const clearChatButton = document.getElementById("clear-chat-button");
const aboutButton = document.getElementById("about-button");
const aboutModal = document.getElementById("about-modal");
const closeAbout = document.getElementById("close-about");
const menuToggle = document.getElementById("menu-toggle");
const sidebar = document.querySelector(".sidebar");

if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => sidebar.classList.toggle("open"));
}

function escapeHtml(text) {
    const div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

if (aboutButton && aboutModal && closeAbout) {
    aboutButton.addEventListener("click", () => aboutModal.classList.remove("hidden"));
    closeAbout.addEventListener("click", () => aboutModal.classList.add("hidden"));
}

// Clickable suggested question cards
document.addEventListener("click", (event) => {
    const card = event.target.closest(".suggestion-card");
    if (card) {
        questionInput.value = card.dataset.question;
        chatForm.requestSubmit();
    }
});

// Copy answer, View Sources toggle, and Feedback buttons
document.addEventListener("click", async (event) => {
    const copyBtn = event.target.closest(".copy-btn");
    if (copyBtn) {
        try {
            await navigator.clipboard.writeText(copyBtn.dataset.copy);
            copyBtn.textContent = "✅ Copied";
            setTimeout(() => { copyBtn.textContent = "📋 Copy"; }, 1500);
        } catch {
            copyBtn.textContent = "Copy failed";
        }
        return;
    }

    const viewBtn = event.target.closest(".view-sources-btn");
    if (viewBtn) {
        const botWrap = viewBtn.closest(".bot-content-wrap");
        const list = botWrap.querySelector(".sources-list");
        if (list) list.classList.toggle("hidden");
        return;
    }

    const fbBtn = event.target.closest(".fb-btn");
    if (fbBtn) {
        const bar = fbBtn.closest(".feedback-bar");
        const rating = fbBtn.dataset.rating;
        const messageIndex = Number(bar.dataset.index);
        const dataEl = bar.querySelector(".fb-data");
        const statusEl = bar.querySelector(".fb-status");

        try {
            const res = await fetch("/feedback", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message_index: messageIndex,
                    question: dataEl.dataset.question,
                    answer: dataEl.dataset.answer,
                    rating,
                    comment: "",
                }),
            });
            if (res.ok) {
                bar.querySelectorAll(".fb-btn").forEach((b) => b.classList.remove("active"));
                fbBtn.classList.add("active");
                statusEl.textContent = "Feedback saved";
            } else {
                statusEl.textContent = "Could not save";
            }
        } catch {
            statusEl.textContent = "Network error";
        }
    }
});

// Clear Chat with confirmation
clearChatButton.addEventListener("click", async () => {
    if (!window.confirm("Clear the current conversation?")) return;
    try {
        const res = await fetch("/clear", { method: "POST" });
        if (res.ok) window.location.reload();
    } catch {
        appendError("Could not clear chat history.");
    }
});

function appendUserMessage(text) {
    const row = document.createElement("div");
    row.className = "msg-row user-row";
    row.innerHTML = `
        <div class="user-bubble">${escapeHtml(text)}</div>
        <div class="avatar-circle user-avatar">👤</div>
    `;
    chatMessages.appendChild(row);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function appendBotMessage(question, answer, sources, messageIndex) {
    const sourcesHtml = (sources && sources.length > 0)
        ? `<div class="sources-list hidden">${sources.map((s) => `
            <details class="source-dropdown">
                <summary>📄 Source: ${escapeHtml(s.source)} &bull; Page ${escapeHtml(String(s.page))}</summary>
                <div class="source-chunk-text">${escapeHtml(s.text)}</div>
            </details>`).join("")}</div>`
        : "";

    const viewSourcesBtn = (sources && sources.length > 0)
        ? `<button type="button" class="action-btn view-sources-btn">View Sources ▾</button>`
        : "";

    const row = document.createElement("div");
    row.className = "msg-row bot-row";
    row.innerHTML = `
        <div class="avatar-circle bot-avatar">🤖</div>
        <div class="bot-content-wrap">
            <div class="bot-card">
                <div class="bot-text">${escapeHtml(answer)}</div>
                ${sourcesHtml}
            </div>
            <div class="action-bar feedback-bar" data-index="${messageIndex}">
                <button type="button" class="action-btn fb-btn" data-rating="up">👍 Helpful</button>
                <button type="button" class="action-btn fb-btn" data-rating="down">👎 Not Helpful</button>
                <button type="button" class="action-btn copy-btn">📋 Copy</button>
                ${viewSourcesBtn}
                <span class="fb-status"></span>
                <span class="fb-data" hidden></span>
            </div>
        </div>
    `;
    row.querySelector(".copy-btn").dataset.copy = answer;
    const dataEl = row.querySelector(".fb-data");
    dataEl.dataset.question = question;
    dataEl.dataset.answer = answer;

    chatMessages.appendChild(row);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function appendError(text) {
    const div = document.createElement("div");
    div.className = "error-banner";
    div.textContent = text;
    chatMessages.appendChild(div);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

let activeController = null;

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    // Allow stopping an active stream
    if (activeController) {
        activeController.abort();
        return;
    }

    const question = questionInput.value.trim();
    if (!question) {
        appendError("Please enter a valid HR policy question.");
        return;
    }

    appendUserMessage(question);
    questionInput.value = "";
    loadingIndicator.classList.remove("hidden");
    questionInput.disabled = true;
    sendButton.textContent = "■";
    sendButton.title = "Stop generating";

    activeController = new AbortController();

    // Create empty assistant bubble to stream into
    const row = document.createElement("div");
    row.className = "msg-row bot-row hidden";
    row.innerHTML = `
        <div class="avatar-circle bot-avatar">🤖</div>
        <div class="bot-content-wrap">
            <div class="bot-card">
                <div class="bot-text"></div>
            </div>
        </div>
    `;
    const botTextEl = row.querySelector(".bot-text");
    const botWrap = row.querySelector(".bot-content-wrap");
    const botCard = row.querySelector(".bot-card");
    chatMessages.appendChild(row);

    let fullAnswer = "";

    try {
        const res = await fetch("/ask_stream", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question }),
            signal: activeController.signal,
        });

        if (!res.ok) {
            const errData = await res.json();
            row.remove();
            appendError(errData.error || "Unable to get an answer.");
            return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop();

            for (const line of lines) {
                if (!line.trim()) continue;
                const evt = JSON.parse(line);
                if (evt.type === "chunk") {
                    loadingIndicator.classList.add("hidden");
                    row.classList.remove("hidden");
                    fullAnswer += evt.text;
                    botTextEl.textContent = fullAnswer;
                    chatMessages.scrollTop = chatMessages.scrollHeight;
                } else if (evt.type === "error") {
                    row.remove();
                    appendError(evt.text);
                } else if (evt.type === "done") {
                    const sources = evt.sources || [];
                    if (sources.length > 0) {
                        const sourcesDiv = document.createElement("div");
                        sourcesDiv.className = "sources-list hidden";
                        sourcesDiv.innerHTML = sources.map((s) => `
                            <details class="source-dropdown">
                                <summary>📄 Source: ${escapeHtml(s.source)} &bull; Page ${escapeHtml(String(s.page))}</summary>
                                <div class="source-chunk-text">${escapeHtml(s.text)}</div>
                            </details>`).join("");
                        botCard.appendChild(sourcesDiv);
                    }

                    const viewBtnHtml = sources.length > 0
                        ? `<button type="button" class="action-btn view-sources-btn">View Sources ▾</button>`
                        : "";

                    const bar = document.createElement("div");
                    bar.className = "action-bar feedback-bar";
                    bar.dataset.index = evt.message_index;
                    bar.innerHTML = `
                        <button type="button" class="action-btn fb-btn" data-rating="up">👍 Helpful</button>
                        <button type="button" class="action-btn fb-btn" data-rating="down">👎 Not Helpful</button>
                        <button type="button" class="action-btn copy-btn">📋 Copy</button>
                        ${viewBtnHtml}
                        <span class="fb-status"></span>
                        <span class="fb-data" hidden></span>
                    `;
                    bar.querySelector(".copy-btn").dataset.copy = evt.answer || fullAnswer;
                    const dataEl = bar.querySelector(".fb-data");
                    dataEl.dataset.question = question;
                    dataEl.dataset.answer = evt.answer || fullAnswer;
                    botWrap.appendChild(bar);
                    chatMessages.scrollTop = chatMessages.scrollHeight;
                }
            }
        }
    } catch (err) {
        if (err.name !== "AbortError") {
            row.remove();
            appendError("Network error: Could not reach the server.");
        }
    } finally {
        activeController = null;
        loadingIndicator.classList.add("hidden");
        questionInput.disabled = false;
        sendButton.innerHTML = "&#10148;";
        sendButton.title = "Send";
        questionInput.focus();
    }
});
