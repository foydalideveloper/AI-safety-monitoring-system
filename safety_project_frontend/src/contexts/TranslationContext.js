// src/contexts/TranslationContext.js - CORRECTED

import React, { createContext, useState, useEffect, useContext, useCallback } from 'react';
import { API_BASE_URL } from '../apiConfig';

const TranslationContext = createContext();

export const TranslationProvider = ({ children }) => {
  const [translations, setTranslations] = useState({});
  const [language, setLanguage] = useState('english');
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchTranslations = async () => {
      setIsLoading(true);
      try {
        const response = await fetch(`${API_BASE_URL}/translations`);
        const data = await response.json();
        setTranslations(data);
      } catch (error) {
        console.error("Failed to fetch translations:", error);
        setTranslations({ english: { app_title: "Error Loading App" } });
      } finally {
        setIsLoading(false);
      }
    };
    fetchTranslations();
  }, []);

  // This is the corrected 't' function
  const t = useCallback((key, options = {}) => {
    if (isLoading || !translations[language]) {
      return key;
    }
    let translation = translations[language][key] || key;
    
    // This loop replaces placeholders like {event_id} with their value
    Object.keys(options).forEach(optionKey => {
      const regex = new RegExp(`{${optionKey}}`, 'g');
      translation = translation.replace(regex, options[optionKey]);
    });

    return translation;
  }, [language, translations, isLoading]);

  const value = { t, language, setLanguage };

  if (isLoading) {
    return <div>Loading application...</div>; // Show a loading state
  }

  return (
    <TranslationContext.Provider value={value}>
      {children}
    </TranslationContext.Provider>
  );
};

export const useTranslation = () => useContext(TranslationContext);