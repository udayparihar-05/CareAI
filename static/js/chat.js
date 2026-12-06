(() => {
  const csrfToken = document.querySelector('meta[name="csrf-token"]')?.content;
  const chatForm = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const sendButton = document.getElementById("send-message");
  const count = document.getElementById("character-count");
  const messages = document.getElementById("chat-messages");
  const welcome = document.getElementById("chat-welcome");
  const historyList = document.getElementById("conversation-list");
  const conversationTitle = document.getElementById("conversation-title");
  const languageSelect = document.getElementById("chat-language");
  const errorPanel = document.getElementById("chat-error");
  const errorText = document.getElementById("chat-error-text");
  const retryButton = document.getElementById("retry-message");
  const loading = document.getElementById("assistant-loading");
  const newConversationButton = document.getElementById("new-conversation");
  const appSidebar = document.getElementById("dashboard-sidebar");
  const menuButton = document.querySelector(".mobile-menu-button");
  const scrim = document.querySelector(".sidebar-scrim");
  const historyPanel = document.querySelector(".conversation-sidebar");
  const historyToggle = document.getElementById("mobile-history-toggle");
  const historyScrim = document.getElementById("history-scrim");

  if (!csrfToken || !chatForm || !input || !messages || !historyList) {
    return;
  }

  let activeSessionId = null;
  let sessions = [];
  let pendingRetry = null;

  const translations = {
    en: {
      placeholder: "Ask a general health question…",
      thinking: "CareAI is thinking",
      retry: "Retry",
      copy: "Copy",
      copied: "Copied",
      copyFailed: "Could not copy",
      safetyApplied: "Safety check applied",
      sourcesUsed: "Sources used",
      publicationDate: "Published",
      retrievedDate: "Retrieved",
      documentVersion: "Version",
      editorialReview: "Editorially reviewed · Not clinically reviewed",
      clinicalReview: "Clinically reviewed",
      untitled: "New conversation",
      loadingHistory: "Loading your conversations…",
      emptyHistory: "Your conversations will appear here.",
      historyError: "Could not load conversation history.",
      rename: "Rename conversation",
      delete: "Delete conversation",
      confirmDelete: "Delete this conversation and all its messages?",
      renamePrompt: "Enter a new title",
      noTitle: "Please enter a title.",
      requestError: "Something went wrong. Please try again.",
      connectionError: "Could not connect to CareAI. Check your connection and try again.",
      deletingError: "Could not delete the conversation.",
      renameError: "Could not rename the conversation.",
      generalInfo: "GENERAL HEALTH INFORMATION",
      emptyTitle: "A space to ask health questions",
      emptyWelcome: "How can I help you understand health information?",
      welcomeText: "Ask a general question. I can explain common health topics, but I can’t diagnose or replace a healthcare professional.",
      suggestions: [
        "What are the common causes of headaches?",
        "Explain the symptoms of dehydration.",
        "What does a CBC blood test measure?",
        "How can I maintain a healthy lifestyle?",
        "When should I consult a doctor?"
      ]
    },
    hi: {
      placeholder: "सामान्य स्वास्थ्य प्रश्न पूछें…",
      thinking: "CareAI जवाब तैयार कर रहा है",
      retry: "फिर कोशिश करें",
      copy: "कॉपी",
      copied: "कॉपी हो गया",
      copyFailed: "कॉपी नहीं हो सका",
      safetyApplied: "सुरक्षा जाँच लागू",
      sourcesUsed: "उपयोग किए गए स्रोत",
      publicationDate: "प्रकाशित",
      retrievedDate: "प्राप्त",
      documentVersion: "संस्करण",
      editorialReview: "संपादकीय समीक्षा · चिकित्सकीय समीक्षा नहीं",
      clinicalReview: "चिकित्सकीय समीक्षा की गई",
      untitled: "नई बातचीत",
      loadingHistory: "आपकी बातचीत लोड हो रही है…",
      emptyHistory: "आपकी बातचीत यहाँ दिखाई देगी।",
      historyError: "बातचीत का इतिहास लोड नहीं हो सका।",
      rename: "बातचीत का नाम बदलें",
      delete: "बातचीत हटाएँ",
      confirmDelete: "क्या इस बातचीत और इसके सभी संदेशों को हटाना है?",
      renamePrompt: "नया नाम दर्ज करें",
      noTitle: "कृपया नाम दर्ज करें।",
      requestError: "कुछ गड़बड़ हुई। कृपया फिर कोशिश करें।",
      connectionError: "CareAI से कनेक्ट नहीं हो सका। अपना कनेक्शन जाँचकर फिर कोशिश करें।",
      deletingError: "बातचीत हटाई नहीं जा सकी।",
      renameError: "बातचीत का नाम बदला नहीं जा सका।",
      generalInfo: "सामान्य स्वास्थ्य जानकारी",
      emptyTitle: "स्वास्थ्य प्रश्न पूछने की जगह",
      emptyWelcome: "स्वास्थ्य जानकारी समझने में मैं आपकी कैसे मदद कर सकता हूँ?",
      welcomeText: "सामान्य प्रश्न पूछें। मैं स्वास्थ्य विषय समझा सकता हूँ, लेकिन निदान नहीं कर सकता और डॉक्टर का विकल्प नहीं हूँ।",
      suggestions: [
        "सिरदर्द के सामान्य कारण क्या हैं?",
        "निर्जलीकरण के लक्षण समझाएँ।",
        "CBC रक्त जाँच क्या मापती है?",
        "स्वस्थ जीवनशैली कैसे बनाए रखें?",
        "मुझे डॉक्टर से कब सलाह लेनी चाहिए?"
      ]
    },
    hinglish: {
      placeholder: "General health question poochhein…",
      thinking: "CareAI response de raha hai",
      retry: "Dobara try karein",
      copy: "Copy",
      copied: "Copied",
      copyFailed: "Copy nahi ho saka",
      safetyApplied: "Safety check apply hua",
      sourcesUsed: "Use kiye gaye sources",
      publicationDate: "Published",
      retrievedDate: "Retrieve kiya",
      documentVersion: "Version",
      editorialReview: "Editorially reviewed · Clinically reviewed nahi",
      clinicalReview: "Clinically reviewed",
      untitled: "Nayi conversation",
      loadingHistory: "Aapki conversations load ho rahi hain…",
      emptyHistory: "Aapki conversations yahan dikhengi.",
      historyError: "Conversation history load nahi hui.",
      rename: "Conversation rename karein",
      delete: "Conversation delete karein",
      confirmDelete: "Kya is conversation aur iske saare messages delete karein?",
      renamePrompt: "Naya title daalein",
      noTitle: "Title enter karein.",
      requestError: "Kuch problem hui. Dobara try karein.",
      connectionError: "CareAI se connect nahi ho saka. Connection check karke dobara try karein.",
      deletingError: "Conversation delete nahi hui.",
      renameError: "Conversation rename nahi hui.",
      generalInfo: "GENERAL HEALTH INFORMATION",
      emptyTitle: "Health questions poochhne ki jagah",
      emptyWelcome: "Health information samajhne mein main kaise madad kar sakta hoon?",
      welcomeText: "General question poochhein. Main common health topics samjha sakta hoon, lekin diagnosis ya doctor ka replacement nahi hoon.",
      suggestions: [
        "Headache ke common causes kya hain?",
        "Dehydration ke symptoms samjhaayein.",
        "CBC blood test kya measure karta hai?",
        "Healthy lifestyle kaise maintain karoon?",
        "Doctor se kab consult karna chahiye?"
      ]
    }
  };

  function t(key) {
    return (translations[languageSelect.value] || translations.en)[key] || translations.en[key];
  }

  const storedLanguage = window.localStorage.getItem("careai-dashboard-language");
  if (storedLanguage && translations[storedLanguage]) {
    languageSelect.value = storedLanguage;
  }

  function setLanguage(language) {
    if (!translations[language]) return;
    languageSelect.value = language;
    window.localStorage.setItem("careai-dashboard-language", language);
    document.documentElement.lang = language === "hi" ? "hi" : "en";
    input.placeholder = t("placeholder");
    loading.lastElementChild.textContent = t("thinking");
    retryButton.textContent = t("retry");
    const title = document.querySelector(".chat-heading-row .section-kicker");
    if (!activeSessionId) {
      title.textContent = t("generalInfo");
      conversationTitle.textContent = t("emptyTitle");
    }
    const welcomeHeading = welcome.querySelector("h3");
    const welcomeText = welcome.querySelector("p");
    if (welcomeHeading) welcomeHeading.textContent = t("emptyWelcome");
    if (welcomeText) welcomeText.textContent = t("welcomeText");
    welcome.querySelectorAll(".suggested-prompt").forEach((button, index) => {
      button.textContent = t("suggestions")[index];
    });
  }

  async function api(url, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");
    headers.set("X-CSRFToken", csrfToken);
    if (options.body) headers.set("Content-Type", "application/json");
    const response = await fetch(url, {
      ...options,
      headers,
      credentials: "same-origin"
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(body.error || t("requestError"));
    }
    return body;
  }

  function scrollToLatest() {
    messages.scrollTop = messages.scrollHeight;
  }

  function clearMessages() {
    messages.replaceChildren();
    if (welcome) {
      messages.append(welcome);
      welcome.hidden = false;
    }
  }

  function makeMessage(message, isAI = false) {
    const row = document.createElement("article");
    row.className = `chat-message ${isAI ? "assistant" : "user"}`;

    const avatar = document.createElement("span");
    avatar.className = "message-avatar";
    avatar.setAttribute("aria-hidden", "true");
    avatar.textContent = isAI ? "✦" : "●";

    const column = document.createElement("div");
    column.className = "message-column";
    const label = document.createElement("span");
    label.className = "message-label";
    label.textContent = isAI ? "CareAI" : "You";
    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = message.content;
    column.append(label, bubble);

    if (isAI) {
      if (Array.isArray(message.citations) && message.citations.length) {
        const sourceList = document.createElement("section");
        sourceList.className = "message-citations";
        const sourceHeading = document.createElement("h4");
        sourceHeading.textContent = t("sourcesUsed");
        const list = document.createElement("ul");
        for (const citation of message.citations) {
          if (
            !citation ||
            typeof citation.title !== "string" ||
            typeof citation.publisher !== "string" ||
            typeof citation.original_url !== "string"
          ) continue;
          let sourceUrl;
          try {
            sourceUrl = new URL(citation.original_url);
          } catch {
            continue;
          }
          if (sourceUrl.protocol !== "https:") continue;
          const item = document.createElement("li");
          const sourceLink = document.createElement("a");
          sourceLink.href = sourceUrl.href;
          sourceLink.target = "_blank";
          sourceLink.rel = "noopener noreferrer";
          sourceLink.textContent = citation.title;
          const publisher = document.createElement("span");
          publisher.className = "citation-publisher";
          publisher.textContent = citation.publisher;
          const reviewStatus = document.createElement("span");
          reviewStatus.className = "citation-review-status";
          if (citation.review_status === "clinically_reviewed") {
            reviewStatus.textContent = t("clinicalReview");
          } else if (citation.review_status === "editorially_reviewed") {
            reviewStatus.textContent = t("editorialReview");
          } else {
            continue;
          }
          const dates = document.createElement("span");
          dates.className = "citation-dates";
          const dateParts = [];
          if (typeof citation.publication_date === "string" && citation.publication_date) {
            dateParts.push(`${t("publicationDate")}: ${citation.publication_date}`);
          }
          if (typeof citation.retrieved_at === "string" && citation.retrieved_at) {
            dateParts.push(`${t("retrievedDate")}: ${citation.retrieved_at.slice(0, 10)}`);
          }
          if (typeof citation.document_version === "string" && citation.document_version) {
            dateParts.push(`${t("documentVersion")}: ${citation.document_version}`);
          }
          dates.textContent = dateParts.join(" · ");
          item.append(sourceLink, publisher, reviewStatus);
          if (dateParts.length) item.append(dates);
          list.append(item);
        }
        if (list.childElementCount) {
          sourceList.append(sourceHeading, list);
          column.append(sourceList);
        }
      }

      const meta = document.createElement("div");
      meta.className = "message-meta";
      if (message.safety_notice) {
        const notice = document.createElement("span");
        notice.className = "message-safety";
        notice.textContent = message.safety_notice === "emergency"
          ? "Emergency safety guidance"
          : message.safety_notice === "medication"
            ? "Medication safety guidance"
            : t("safetyApplied");
        meta.append(notice);
      }
      const copyButton = document.createElement("button");
      copyButton.className = "copy-response";
      copyButton.type = "button";
      copyButton.textContent = t("copy");
      copyButton.addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(message.content);
          copyButton.textContent = t("copied");
          window.setTimeout(() => { copyButton.textContent = t("copy"); }, 1600);
        } catch {
          copyButton.textContent = t("copyFailed");
        }
      });
      meta.append(copyButton);
      column.append(meta);
    }

    if (isAI) row.append(avatar, column);
    else row.append(column, avatar);
    return row;
  }

  function updateHistory() {
    historyList.replaceChildren();
    if (!sessions.length) {
      const empty = document.createElement("p");
      empty.className = "history-empty";
      empty.textContent = t("emptyHistory");
      historyList.append(empty);
      return;
    }

    for (const session of sessions) {
      const row = document.createElement("div");
      row.className = `conversation-item${session.id === activeSessionId ? " is-active" : ""}`;
      const select = document.createElement("button");
      select.type = "button";
      select.className = "conversation-select";
      select.title = session.title;
      const icon = document.createElement("span");
      icon.setAttribute("aria-hidden", "true");
      icon.textContent = "◷";
      const title = document.createElement("span");
      title.textContent = session.title || t("untitled");
      select.append(icon, title);
      select.addEventListener("click", () => loadSession(session.id));

      const rename = document.createElement("button");
      rename.type = "button";
      rename.className = "conversation-action";
      rename.setAttribute("aria-label", t("rename"));
      rename.title = t("rename");
      rename.textContent = "✎";
      rename.addEventListener("click", () => renameSession(session));

      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "conversation-action";
      remove.setAttribute("aria-label", t("delete"));
      remove.title = t("delete");
      remove.textContent = "×";
      remove.addEventListener("click", () => deleteSession(session));
      row.append(select, rename, remove);
      historyList.append(row);
    }
  }

  async function loadSessions(selectLatest = false) {
    historyList.replaceChildren();
    const loadingLabel = document.createElement("p");
    loadingLabel.className = "history-loading";
    loadingLabel.textContent = t("loadingHistory");
    historyList.append(loadingLabel);
    try {
      const result = await api("/api/chat/sessions");
      sessions = result.sessions;
      updateHistory();
      if (selectLatest && sessions.length) {
        await loadSession(sessions[0].id);
      }
    } catch (error) {
      historyList.replaceChildren();
      const errorLabel = document.createElement("p");
      errorLabel.className = "history-empty";
      errorLabel.textContent = error.message || t("historyError");
      historyList.append(errorLabel);
    }
  }

  async function loadSession(sessionId) {
    hideError();
    try {
      const result = await api(`/api/chat/sessions/${sessionId}`);
      activeSessionId = result.session.id;
      conversationTitle.textContent = result.session.title;
      messages.replaceChildren();
      for (const message of result.session.messages) {
        messages.append(makeMessage(message, message.role === "assistant"));
      }
      updateHistory();
      scrollToLatest();
    } catch (error) {
      showError(error.message || t("requestError"));
    }
  }

  async function newConversation() {
    hideError();
    try {
      const result = await api("/api/chat/sessions", {
        method: "POST",
        body: JSON.stringify({ title: t("untitled") })
      });
      activeSessionId = result.session.id;
      conversationTitle.textContent = t("emptyTitle");
      clearMessages();
      input.focus();
      await loadSessions();
      updateHistory();
    } catch (error) {
      showError(error.message || t("requestError"));
    }
  }

  async function renameSession(session) {
    const title = window.prompt(t("renamePrompt"), session.title);
    if (title === null) return;
    if (!title.trim()) {
      showError(t("noTitle"));
      return;
    }
    try {
      const result = await api(`/api/chat/sessions/${session.id}`, {
        method: "PATCH",
        body: JSON.stringify({ title: title.trim() })
      });
      sessions = sessions.map((item) => item.id === session.id ? result.session : item);
      if (activeSessionId === session.id) conversationTitle.textContent = result.session.title;
      updateHistory();
    } catch (error) {
      showError(error.message || t("renameError"));
    }
  }

  async function deleteSession(session) {
    if (!window.confirm(t("confirmDelete"))) return;
    try {
      await api(`/api/chat/sessions/${session.id}`, { method: "DELETE" });
      sessions = sessions.filter((item) => item.id !== session.id);
      if (activeSessionId === session.id) {
        activeSessionId = null;
        conversationTitle.textContent = t("emptyTitle");
        clearMessages();
      }
      updateHistory();
    } catch (error) {
      showError(error.message || t("deletingError"));
    }
  }

  function hideError() {
    errorPanel.hidden = true;
    errorText.textContent = "";
    retryButton.hidden = true;
  }

  function showError(message, retryable = false) {
    errorText.textContent = message;
    retryButton.hidden = !retryable;
    errorPanel.hidden = false;
  }

  function setSending(isSending) {
    sendButton.disabled = isSending;
    input.disabled = isSending;
    newConversationButton.disabled = isSending;
    historyList.querySelectorAll("button").forEach((button) => {
      button.disabled = isSending;
    });
    loading.hidden = !isSending;
    if (isSending) scrollToLatest();
    else updateCharacterCount();
  }

  async function submitMessage(rawMessage, isRetry = false) {
    const message = rawMessage.trim();
    if (!message || sendButton.disabled) return;
    hideError();
    if (!isRetry) {
      if (welcome) welcome.hidden = true;
      messages.append(makeMessage({ content: message }));
      pendingRetry = { message };
      input.value = "";
      updateCharacterCount();
      scrollToLatest();
    }

    setSending(true);
    try {
      const result = await api("/api/chat/message", {
        method: "POST",
        body: JSON.stringify({
          message,
          session_id: activeSessionId,
          language: languageSelect.value
        })
      });
      activeSessionId = result.session.id;
      conversationTitle.textContent = result.session.title;
      messages.append(makeMessage(result.assistant_message, true));
      pendingRetry = null;
      await loadSessions();
      updateHistory();
      scrollToLatest();
    } catch (error) {
      showError(error.message || t("connectionError"), true);
    } finally {
      setSending(false);
    }
  }

  function updateCharacterCount() {
    count.textContent = `${input.value.length} / 4000`;
    sendButton.disabled = !input.value.trim() || input.disabled;
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
  }

  chatForm.addEventListener("submit", (event) => {
    event.preventDefault();
    submitMessage(input.value);
  });
  input.addEventListener("input", updateCharacterCount);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      chatForm.requestSubmit();
    }
  });
  messages.addEventListener("click", (event) => {
    const button = event.target.closest(".suggested-prompt");
    if (button) submitMessage(button.textContent);
  });
  retryButton.addEventListener("click", () => {
    if (pendingRetry) submitMessage(pendingRetry.message, true);
  });
  newConversationButton.addEventListener("click", newConversation);
  languageSelect.addEventListener("change", () => {
    setLanguage(languageSelect.value);
  });

  if (appSidebar && menuButton && scrim) {
    function closeMenu() {
      appSidebar.classList.remove("is-open");
      scrim.hidden = true;
      menuButton.setAttribute("aria-expanded", "false");
    }
    menuButton.addEventListener("click", () => {
      const open = appSidebar.classList.toggle("is-open");
      scrim.hidden = !open;
      menuButton.setAttribute("aria-expanded", String(open));
    });
    scrim.addEventListener("click", closeMenu);
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeMenu();
        closeHistory();
      }
    });
  }

  function closeHistory() {
    if (!historyPanel || !historyToggle || !historyScrim) return;
    historyPanel.classList.remove("is-mobile-open");
    historyScrim.hidden = true;
    historyToggle.setAttribute("aria-expanded", "false");
  }

  if (historyPanel && historyToggle && historyScrim) {
    historyToggle.addEventListener("click", () => {
      const open = historyPanel.classList.toggle("is-mobile-open");
      historyScrim.hidden = !open;
      historyToggle.setAttribute("aria-expanded", String(open));
    });
    historyScrim.addEventListener("click", closeHistory);
    historyList.addEventListener("click", (event) => {
      if (event.target.closest(".conversation-select")) closeHistory();
    });
  }

  setLanguage(languageSelect.value);
  updateCharacterCount();
  loadSessions(true);
})();
