import React, { createContext, useContext, useEffect, useRef, useState } from "react";
import { Platform } from "react-native";
import Purchases, { LOG_LEVEL } from "react-native-purchases";
import type { CustomerInfo, PurchasesPackage } from "react-native-purchases";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

const REVENUECAT_TEST_API_KEY = process.env.EXPO_PUBLIC_REVENUECAT_TEST_API_KEY;
const REVENUECAT_IOS_API_KEY = process.env.EXPO_PUBLIC_REVENUECAT_IOS_API_KEY;
const REVENUECAT_ANDROID_API_KEY = process.env.EXPO_PUBLIC_REVENUECAT_ANDROID_API_KEY;

export const REVENUECAT_ENTITLEMENT_IDENTIFIER = "pro"; // entitlement_lookup_key do setup

export const rcEnabled = Platform.OS !== "web" || __DEV__; // Apple (iPhone) e Google Play (Android); a prévia web usa a Test Store
export const rcTeste = Platform.OS === "web" || __DEV__; // compras simuladas (Test Store)

function getRevenueCatApiKey() {
  if (!REVENUECAT_TEST_API_KEY || !REVENUECAT_IOS_API_KEY || !REVENUECAT_ANDROID_API_KEY) {
    throw new Error("RevenueCat public API keys not found — run the Setup section first");
  }
  if (Platform.OS === "web" || __DEV__) return REVENUECAT_TEST_API_KEY;
  if (Platform.OS === "ios") return REVENUECAT_IOS_API_KEY;
  if (Platform.OS === "android") return REVENUECAT_ANDROID_API_KEY;
  return REVENUECAT_TEST_API_KEY;
}

export function initializeRevenueCat() {
  if (!rcEnabled) return;
  Purchases.setLogLevel(__DEV__ ? LOG_LEVEL.DEBUG : LOG_LEVEL.WARN);
  Purchases.configure({ apiKey: getRevenueCatApiKey() });
}

function useSubscriptionContext() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const uid = (user as any)?.user_id as string | undefined;
  const rcIdentityRef = useRef<string | null>(null);
  const [purchaseIdentityError, setPurchaseIdentityError] = useState<string | null>(null);
  // conta ligada no RevenueCat (originalAppUserId pode continuar $RCAnonymousID após o alias, então não serve de prova)
  const [rcUser, setRcUser] = useState<string | null>(null);

  // identidade: a compra fica sempre ligada à conta do app (nunca a um comprador anônimo)
  useEffect(() => {
    if (!rcEnabled) return;
    (async () => {
      try {
        if (uid && rcIdentityRef.current !== uid) {
          const { customerInfo } = await Purchases.logIn(uid);
          rcIdentityRef.current = uid;
          setRcUser(uid);
          setPurchaseIdentityError(null);
          queryClient.setQueryData(["revenuecat", "customer-info"], customerInfo);
        } else if (!uid && rcIdentityRef.current) {
          rcIdentityRef.current = null;
          setRcUser(null);
          await Purchases.logOut();
        }
      } catch (e) {
        setPurchaseIdentityError(String((e as any)?.message || e));
      }
    })();
  }, [uid, queryClient]);

  const customerInfoQuery = useQuery({
    queryKey: ["revenuecat", "customer-info"],
    queryFn: () => Purchases.getCustomerInfo(),
    enabled: rcEnabled,
    staleTime: 60 * 1000,
  });
  const offeringsQuery = useQuery({
    queryKey: ["revenuecat", "offerings"],
    queryFn: () => Purchases.getOfferings(),
    enabled: rcEnabled,
    staleTime: 300 * 1000,
  });

  useEffect(() => {
    if (!rcEnabled) return;
    const listener = (info: CustomerInfo) => queryClient.setQueryData(["revenuecat", "customer-info"], info);
    Purchases.addCustomerInfoUpdateListener(listener);
    return () => { Purchases.removeCustomerInfoUpdateListener(listener); };
  }, [queryClient]);

  const purchaseMutation = useMutation({
    mutationFn: async (pkg: PurchasesPackage) => {
      if (!uid || rcIdentityRef.current !== uid) throw new Error("identity_not_ready");
      const { customerInfo, transaction } = await Purchases.purchasePackage(pkg);
      // o servidor confere a compra direto na Apple/Google e libera o plano e os créditos na hora
      const tx = (transaction as any)?.transactionIdentifier;
      if (tx && Platform.OS !== "web") {
        await api("/loja/confirmar", { method: "POST", body: JSON.stringify({ plataforma: Platform.OS === "ios" ? "apple" : "google", transacao: tx }) }).catch(() => {});
      }
      return customerInfo;
    },
    // o listener nem sempre dispara (web/Test Store): atualiza o cache para a tela mostrar a assinatura ativa na hora
    onSuccess: (info) => queryClient.setQueryData(["revenuecat", "customer-info"], info),
  });
  const restoreMutation = useMutation({
    mutationFn: () => Purchases.restorePurchases(),
    onSuccess: (info) => queryClient.setQueryData(["revenuecat", "customer-info"], info),
  });

  const isSubscribed = customerInfoQuery.data?.entitlements.active?.[REVENUECAT_ENTITLEMENT_IDENTIFIER] !== undefined;
  const identityReady = !!uid && rcUser === uid;

  return {
    customerInfo: customerInfoQuery.data,
    offerings: offeringsQuery.data,
    offeringsError: offeringsQuery.error,
    isSubscribed,
    identityReady,
    purchaseIdentityError,
    isLoading: customerInfoQuery.isLoading || offeringsQuery.isLoading,
    purchase: purchaseMutation.mutateAsync,
    restore: restoreMutation.mutateAsync,
    isPurchasing: purchaseMutation.isPending,
    isRestoring: restoreMutation.isPending,
  };
}

type SubscriptionContextValue = ReturnType<typeof useSubscriptionContext>;
const Context = createContext<SubscriptionContextValue | null>(null);

export function SubscriptionProvider({ children }: { children: React.ReactNode }) {
  const value = useSubscriptionContext();
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useSubscription() {
  const ctx = useContext(Context);
  if (!ctx) throw new Error("useSubscription must be used within a SubscriptionProvider");
  return ctx;
}
