import { useEffect, useState } from "react";
import { api } from "./api";

export type AppConfig = {
  fee_self_pct: number;
  fee_lawyer_pct: number;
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

export function useConfig(): AppConfig | null {
  const [cfg, setCfg] = useState<AppConfig | null>(cache);
  useEffect(() => {
    api<AppConfig>("/config").then((c) => { cache = c; setCfg(c); }).catch(() => {});
  }, []);
  return cfg;
}
