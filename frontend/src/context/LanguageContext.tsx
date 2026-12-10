import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { TRANSLATIONS } from "../i18n/translations";

interface LanguageContextValue {
  language: string;
  setLanguage: (lang: string) => void;
  t: (key: string) => string;
}

const LanguageContext = createContext<LanguageContextValue>({
  language: "en",
  setLanguage: () => {},
  t: (key: string) => key,
});

const LANG_KEY = "smartfind_lang";

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState<string>(() => localStorage.getItem(LANG_KEY) || "en");

  useEffect(() => {
    localStorage.setItem(LANG_KEY, language);
  }, [language]);

  const t = (key: string) => {
    const dict = (TRANSLATIONS as Record<string, Record<string, string>>)[language] || TRANSLATIONS.en;
    return dict[key] || (TRANSLATIONS.en as Record<string, string>)[key] || key;
  };

  return (
    <LanguageContext.Provider value={{ language, setLanguage, t }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  return useContext(LanguageContext);
}
