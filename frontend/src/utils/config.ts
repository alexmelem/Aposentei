import { useEffect, useState } from "react";
import { api } from "./api";

export type AppConfig = {
  price_self: number;
  price_lawyer: number;
  price_upgrade: number;
  debit_discount_pct?: number;
  card_discount_pct?: number;
  card_max_installments?: number;
  card_interest_pct?: number;
  price_cnis_support?: number;
  price_guia_support?: number;
  price_ppp_analysis?: number;
  retro_pct?: number;
  retro_pct_self?: number;
  referral_bonus?: number;
  price_maternity?: number;
  maternity_installments?: number;
  installments: number;
  welcome_title: string;
  welcome_text: string;
  support_phone: string;
  notify_email: string;
  office_name?: string;
  office_lawyer_name?: string;
  office_oab?: string;
  office_address?: string;
  crm_webhook_url?: string;
  attendant_webhook_url?: string;
  webhook_secret?: string;
  help_message: string;
  process_video_url?: string;
  govbr_steps: { title: string; text: string }[];
};

let cache: AppConfig | null = null;

export function setConfigCache(c: AppConfig) { cache = c; }

const brl = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Valores dos planos: só parcela e quantidade (nunca o total). */
export function plans(cfg: AppConfig | null) {
  const n = cfg?.installments || 12;
  return {
    n,
    self: brl((cfg?.price_self ?? 2500) / n),
    lawyer: brl((cfg?.price_lawyer ?? 6000) / n),
    upgrade: brl((cfg?.price_upgrade ?? 3000) / n),
    disc: cfg?.debit_discount_pct ?? 10,
    maternity: brl(cfg?.price_maternity ?? 1621),
    mn: cfg?.maternity_installments ?? 1,
  };
}

/** Nome do plano contratado. */
export function planName(a: any) {
  return a?.plan === "maternidade" ? "Apoio no Salário-Maternidade" : a?.with_lawyer ? "Apoio Jurídico Completo" : "Contratação da Equipe de Suporte Administrativo";
}

export function useConfig(): AppConfig | null {
  const [cfg, setCfg] = useState<AppConfig | null>(cache);
  useEffect(() => {
    api<AppConfig>("/config").then((c) => { cache = c; setCfg(c); }).catch(() => {});
  }, []);
  return cfg;
}
