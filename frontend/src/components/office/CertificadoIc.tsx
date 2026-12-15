import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";

const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
export function base64(buf: ArrayBuffer): string {
  const b = new Uint8Array(buf);
  let out = "";
  for (let i = 0; i < b.length; i += 3) {
    const n = (b[i] << 16) | ((b[i + 1] || 0) << 8) | (b[i + 2] || 0);
    out += B64[(n >> 18) & 63] + B64[(n >> 12) & 63] + (i + 1 < b.length ? B64[(n >> 6) & 63] : "=") + (i + 2 < b.length ? B64[n & 63] : "=");
  }
  return out;
}

/** e-CNPJ A1 do escritório: assina o termo de autorização exigido pelo Serpro. O arquivo vai cifrado para o servidor e nunca volta ao app. */
export function CertificadoIc({ cert, onSalvo }: { cert: any; onSalvo: (d: any) => void }) {
  const [arq, setArq] = useState<{ nome: string; b64: string } | null>(null);
  const [senha, setSenha] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  const escolher = async () => {
    setMsg("");
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/x-pkcs12", "application/octet-stream", "*/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    if (!/\.(pfx|p12)$/i.test(a.name || "")) { setMsg("Escolha o arquivo do certificado A1 (.pfx ou .p12)."); return; }
    const buf = await (await fetch(a.uri)).arrayBuffer();
    setArq({ nome: a.name, b64: base64(buf) });
  };
  const enviar = async () => {
    if (!arq) return;
    setBusy(true); setMsg("");
    try {
      onSalvo(await api<any>("/office/integra-contador/certificado", { method: "PUT", body: JSON.stringify({ pfx_b64: arq.b64, senha }) }));
      setArq(null); setSenha(""); setMsg("Certificado conferido e guardado.");
    } catch (e: any) { setMsg(msgErro(e, "Não foi possível conferir o certificado.")); } finally { setBusy(false); }
  };

  return (
    <View style={s.box} testID="ic-cert">
      <Text style={s.b}>Certificado e-CNPJ do escritório</Text>
      {cert ? <Text style={[s.small, { color: colors.success }]} testID="ic-cert-ok">✓ {cert.nome} · válido até {String(cert.valido_ate).split("-").reverse().join("/")}</Text>
        : <Text style={[s.small, { color: colors.warning }]}>Obrigatório: o Serpro exige o termo assinado com o e-CNPJ do escritório (A1).</Text>}
      <View style={s.linha}>
        <Pressable onPress={escolher} style={s.out} testID="ic-cert-escolher" accessibilityRole="button">
          <Text style={s.outT} numberOfLines={1}>{arq ? arq.nome : cert ? "Trocar certificado" : "Escolher .pfx"}</Text>
        </Pressable>
        {arq ? <TextInput testID="ic-cert-senha" value={senha} onChangeText={setSenha} secureTextEntry placeholder="Senha do certificado" placeholderTextColor={colors.muted} style={s.input} /> : null}
        {arq ? (
          <Pressable onPress={enviar} disabled={busy || !senha} style={[s.btn, !senha && { opacity: 0.5 }]} testID="ic-cert-enviar" accessibilityRole="button">
            {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Enviar</Text>}
          </Pressable>
        ) : null}
      </View>
      {msg ? <Text style={s.small} testID="ic-cert-msg">{msg}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.xs, paddingVertical: spacing.xs },
  b: { fontSize: 15, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  linha: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs, alignItems: "center" },
  input: { flexGrow: 1, flexBasis: 160, minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.background },
  out: { minHeight: 48, borderWidth: 1, borderColor: colors.brandPrimary, borderRadius: radius.md, paddingHorizontal: spacing.md, justifyContent: "center", alignItems: "center", flexGrow: 1 },
  outT: { fontSize: 14, fontWeight: "700", color: colors.brandPrimary },
  btn: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
