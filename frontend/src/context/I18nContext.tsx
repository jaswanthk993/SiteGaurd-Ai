import React, { createContext, useContext, useEffect, useState } from 'react';
import type { Language } from '@/types';

const TRANSLATIONS: Record<Language, Record<string, string>> = {
  en: {
    brand: 'SiteGuard AI',
    tagline: 'From Hazard Detection to Verified Prevention',
    nav_dashboard: 'Executive Dashboard',
    nav_sites: 'Construction Sites',
    nav_inspections: 'Inspections',
    nav_evidence: 'Evidence Center',
    nav_hazards: 'Hazards & Review',
    nav_risk: 'Risk Assessments',
    nav_actions: 'Corrective Actions',
    nav_verification: 'Verification Center',
    nav_agents: 'AI Agent Activity',
    nav_reports: 'Reports & Audit',
    nav_settings: 'Safety Rules & Settings',
    nav_users: 'Users & Roles',
    decision_notice: 'Decision-Support Platform: Human review & officer closure remain mandatory.',
    demo_banner: 'Demonstration Environment: Includes clearly labeled synthetic records (Dubai Tower Construction Project).',
    logout: 'Sign Out',
    create_inspection: 'New Inspection',
    worker_mode: 'Simple Worker Reporting Mode',
  },
  ar: {
    brand: 'سايت جارد AI',
    tagline: 'من رصد المخاطر إلى الوقاية الموثقة',
    nav_dashboard: 'لوحة القيادة التنفيذية',
    nav_sites: 'مواقع البناء',
    nav_inspections: 'عمليات التفتيش',
    nav_evidence: 'مركز الأدلة',
    nav_hazards: 'المخاطر والمراجعة',
    nav_risk: 'تقييمات المخاطر',
    nav_actions: 'الإجراءات التصحيحية',
    nav_verification: 'مركز التحقق',
    nav_agents: 'نشاط وكلاء الذكاء الاصطناعي',
    nav_reports: 'التقارير والتدقيق',
    nav_settings: 'قواعد السلامة والإعدادات',
    nav_users: 'المستخدمون والأدوار',
    decision_notice: 'منصة دعم قرار: تظل المراجعة البشرية وموافقة مسؤول السلامة إلزامية.',
    demo_banner: 'بيئة عرض توضيحية: تتضمن سجلات اصطناعية محددة بوضوح (مشروع برج دبي).',
    logout: 'تسجيل الخروج',
    create_inspection: 'تفتيش جديد',
    worker_mode: 'وضع الإبلاغ المبسط للعمال',
  },
};

interface I18nContextValue {
  lang: Language;
  setLang: (l: Language) => void;
  t: (key: string) => string;
}

const I18nContext = createContext<I18nContextValue | null>(null);

export const I18nProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [lang, setLangState] = useState<Language>(() => {
    const saved = localStorage.getItem('siteguard_lang');
    return saved === 'ar' ? 'ar' : 'en';
  });

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    localStorage.setItem('siteguard_lang', lang);
  }, [lang]);

  const setLang = (l: Language) => setLangState(l);
  const t = (key: string) => TRANSLATIONS[lang][key] || TRANSLATIONS.en[key] || key;

  return <I18nContext.Provider value={{ lang, setLang, t }}>{children}</I18nContext.Provider>;
};

export function useI18n(): I18nContextValue {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error('useI18n must be used inside I18nProvider');
  return ctx;
}
