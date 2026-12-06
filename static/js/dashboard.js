(() => {
  const sidebar = document.getElementById("dashboard-sidebar");
  const menuButton = document.querySelector(".mobile-menu-button");
  const scrim = document.querySelector(".sidebar-scrim");
  const languageSelect = document.getElementById("dashboard-language");

  if (!sidebar || !menuButton || !scrim) {
    return;
  }

  const translations = {
    en: {},
    hi: {
      workspace: "कार्यस्थल",
      overview: "अवलोकन",
      ai_health_chat: "AI स्वास्थ्य चैट",
      symptom_checker: "लक्षण जाँच",
      medical_reports: "मेडिकल रिपोर्ट",
      find_doctors: "डॉक्टर खोजें",
      appointments: "अपॉइंटमेंट",
      health_history: "स्वास्थ्य इतिहास",
      privacy_and_consent: "गोपनीयता और सहमति",
      settings: "सेटिंग्स",
      safety_note: "CareAI आपातकालीन सेवा नहीं है। तत्काल सहायता के लिए स्थानीय आपातकालीन सेवाओं से संपर्क करें।",
      sign_out: "साइन आउट",
      patient_space: "रोगी स्थान",
      language: "भाषा",
      your_health_space: "आपका स्वास्थ्य स्थान",
      welcome_back: "वापस स्वागत है",
      welcome_subtitle: "आपका व्यक्तिगत स्वास्थ्य कार्यक्षेत्र।",
      private_by_default: "डिफ़ॉल्ट रूप से निजी",
      careai_assistant: "CAREAI सहायक",
      assistant_heading: "जब ज़रूरत हो, थोड़ी और स्पष्टता।",
      assistant_description: "सामान्य स्वास्थ्य जानकारी के लिए प्रश्न पूछें। उपलब्धता सर्वर की AI कॉन्फ़िगरेशन पर निर्भर करती है।",
      start_conversation: "स्वास्थ्य बातचीत शुरू करें",
      in_development: "विकासाधीन",
      ai_chat_setup: "सर्वर कॉन्फ़िगरेशन जाँचें",
      get_started: "शुरू करें",
      quick_actions: "त्वरित विकल्प",
      tools_coming_soon: "आपके स्वास्थ्य उपकरण जल्द आ रहे हैं",
      coming_soon: "जल्द आ रहा है",
      symptom_description: "आप जो महसूस कर रहे हैं, उसे व्यवस्थित करने का एक मार्गदर्शित तरीका।",
      not_clinically_available: "अभी उपलब्ध नहीं",
      reports_description: "सुरक्षित रिपोर्ट संग्रह और व्याख्या अभी उपलब्ध नहीं है।",
      secure_upload_unavailable: "सुरक्षित अपलोड उपलब्ध नहीं",
      find_a_doctor: "डॉक्टर खोजें",
      doctors_description: "सत्यापित स्रोत जुड़ने पर डॉक्टर खोज उपलब्ध होगी।",
      no_provider_connected: "कोई प्रदाता जुड़ा नहीं",
      your_schedule: "आपका कार्यक्रम",
      upcoming_appointments: "आगामी अपॉइंटमेंट",
      your_journey: "आपकी यात्रा",
      recent_activity: "हाल की स्वास्थ्य गतिविधि",
      no_appointments: "अभी कोई अपॉइंटमेंट नहीं",
      appointments_empty_description: "जुड़े हुए प्रदाताओं के अपॉइंटमेंट यहाँ दिखेंगे।",
      nothing_to_show: "अभी दिखाने के लिए कुछ नहीं",
      activity_empty_description: "आपका स्वास्थ्य इतिहास खाली है। चैट संदेश अपने आप इसमें नहीं जोड़े जाएंगे।",
      medical_disclaimer: "CareAI एक सॉफ़्टवेयर प्रोटोटाइप है, चिकित्सा सेवा नहीं। AI, लक्षण, रिपोर्ट, प्रदाता या बुकिंग सुविधाएँ अभी सक्रिय नहीं हैं। स्वास्थ्य संबंधी चिंता के लिए योग्य स्वास्थ्य पेशेवर से सलाह लें।"
    },
    hinglish: {
      workspace: "WORKSPACE",
      overview: "Overview",
      ai_health_chat: "AI Health Chat",
      symptom_checker: "Symptom Checker",
      medical_reports: "Medical Reports",
      find_doctors: "Doctor dhundhein",
      appointments: "Appointments",
      health_history: "Health History",
      privacy_and_consent: "Privacy & Consent",
      settings: "Settings",
      safety_note: "CareAI emergency service nahi hai. Zaroori madad ke liye local emergency services se contact karein.",
      sign_out: "Sign out",
      patient_space: "PATIENT SPACE",
      language: "Language",
      your_health_space: "AAPKA HEALTH SPACE",
      welcome_back: "Welcome back",
      welcome_subtitle: "Aapka personal health workspace.",
      private_by_default: "By default private",
      careai_assistant: "CAREAI ASSISTANT",
      assistant_heading: "Jab zaroorat ho, thodi aur clarity.",
      assistant_description: "General health information ke liye questions poochhein. Availability server AI configuration par depend karti hai.",
      start_conversation: "Health conversation shuru karein",
      in_development: "Development mein",
      ai_chat_setup: "Server setup check karein",
      get_started: "SHURU KAREIN",
      quick_actions: "Quick actions",
      tools_coming_soon: "Aapke care tools jald aa rahe hain",
      coming_soon: "Jald aa raha hai",
      symptom_description: "Aap jo experience kar rahe hain use samajhne ka guided tareeka.",
      not_clinically_available: "Abhi available nahi",
      reports_description: "Secure report storage aur explanation abhi set up nahi hain.",
      secure_upload_unavailable: "Secure upload available nahi",
      find_a_doctor: "Doctor dhundhein",
      doctors_description: "Verified sources connect hone par provider search available hoga.",
      no_provider_connected: "Koi provider connected nahi",
      your_schedule: "AAPKA SCHEDULE",
      upcoming_appointments: "Upcoming appointments",
      your_journey: "AAPKI JOURNEY",
      recent_activity: "Recent health activity",
      no_appointments: "Abhi koi appointment nahi",
      appointments_empty_description: "Connected providers ke appointments yahan dikhai denge.",
      nothing_to_show: "Abhi dikhane ke liye kuch nahi",
      activity_empty_description: "Aapki health history khaali hai. Chat messages automatically add nahi honge.",
      medical_disclaimer: "CareAI ek software prototype hai, medical service nahi. AI, symptom, report, provider ya booking features abhi active nahi hain. Medical concern ke liye qualified healthcare professional se salah lein."
    }
  };

  const savedLanguage = window.localStorage.getItem("careai-dashboard-language");
  if (languageSelect && savedLanguage && translations[savedLanguage]) {
    languageSelect.value = savedLanguage;
  }

  function applyLanguage(language) {
    const dictionary = translations[language] || translations.en;
    document.documentElement.lang = language === "hi" ? "hi" : "en";
    document.querySelectorAll("[data-i18n]").forEach((element) => {
      const key = element.dataset.i18n;
      if (Object.hasOwn(dictionary, key)) {
        element.textContent = dictionary[key];
      }
    });
  }

  function closeMenu() {
    sidebar.classList.remove("is-open");
    scrim.hidden = true;
    menuButton.setAttribute("aria-expanded", "false");
  }

  menuButton.addEventListener("click", () => {
    const isOpen = sidebar.classList.toggle("is-open");
    scrim.hidden = !isOpen;
    menuButton.setAttribute("aria-expanded", String(isOpen));
  });

  scrim.addEventListener("click", closeMenu);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenu();
    }
  });

  if (languageSelect) {
    languageSelect.addEventListener("change", () => {
      window.localStorage.setItem("careai-dashboard-language", languageSelect.value);
      applyLanguage(languageSelect.value);
    });
    applyLanguage(languageSelect.value);
  }
})();
