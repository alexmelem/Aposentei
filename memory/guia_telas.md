APOSENTEI!
— GUIA DE TELAS
Padrão único para criação e correção de páginas
Data: 15/12/2026  |  Versão 1.0  |  Repositório: alexmelem/Aposentei
Documento de orientação para o agente construtor
1. O DIAGNÓSTICO QUE ORIGINOU ESTE GUIA
Foram revisadas quatro telas do app: Serviços fiscais (NF-e), Compartilhar documentos, Pasta do cliente e Clientes. Três delas têm o mesmo defeito, e o defeito não é estético.
Tela | Fileiras de navegação | Defeito principal
Serviços fiscais (NF-e) | 1 | 33 botões visíveis de uma vez, sem hierarquia
Compartilhar documentos | 3 | Opções e ações com o mesmo visual; não se sabe o que é escolha e o que é botão
Pasta do cliente | 3 | Navegação sobrepõe o conteúdo; "Clientes" aparece cortado
Clientes | 2 | "Clientes" aparece duas vezes, em duas fileiras empilhadas
A causa comum: o app tem sete áreas (Início, Atendimento, Serviços, Financeiro, CRM, Clientes, Casos) e tenta mostrar todas no topo de qualquer tela. Em celular, a última sempre corta.
A regra que resolve: no máximo quatro áreas na barra inferior, e nenhuma segunda fileira de abas no topo.
2. A ESTRUTURA PADRÃO DE TODA TELA
2.1 As cinco faixas
Toda tela do app tem, de cima para baixo, exatamente estas cinco faixas. Nenhuma tela foge disso.
Faixa | Altura | O que contém
1. Barra do topo | 56 a 64 pontos | Logo pequeno à esquerda, título da tela, no máximo dois ícones à direita
2. Contexto | 0 a 72 pontos | Seletor de espaço, de cliente ou de mês. Só quando a tela precisa
3. Seletor de seção | 48 a 56 pontos | Uma única linha com duas a quatro opções. Só quando a tela tem subseções
4. Conteúdo | o restante | Rola livremente. Nunca fica atrás da barra inferior
5. Barra inferior | 64 a 72 pontos | Quatro áreas, fixa, sempre visível
2.2 O que nunca pode aparecer
Proibido | Por que
Segunda fileira de abas no topo | Empurra o conteúdo e corta em tela pequena
O mesmo rótulo em duas fileiras | O usuário não sabe em que nível está
Botão flutuante sobre o conteúdo | Cobre a busca e o botão de ação, como já aconteceu no CRM
Sétima aba na barra inferior | Não cabe. Máximo quatro
Texto cortado por overflow | O rodapé da pasta do cliente tinha "Inutilizar uma sequência de numeração de N..."
Elemento de depuração visível | "Image Preview" apareceu sobreposto em duas telas
Ação primária com o mesmo peso da aba ativa | Não se distingue o que é navegação do que é ação
2.3 O código da estrutura
// frontend/src/components/LayoutTela.tsx
// Estrutura unica de tela. Toda pagina usa este componente.
import React from "react";
import { View, Text, Pressable, ScrollView, StyleSheet } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { cores, espaco, raio, texto } from "../theme";
type Props = {
  titulo: string;
  aoVoltar?: () => void;
  acoes?: { icone: keyof typeof Ionicons.glyphMap; aoTocar: () => void; rotulo: string }[];
  contexto?: React.ReactNode;
  secoes?: { id: string; rotulo: string }[];
  secaoAtiva?: string;
  aoTrocarSecao?: (id: string) => void;
  children: React.ReactNode;
};
export function LayoutTela({
  titulo, aoVoltar, acoes = [], contexto, secoes, secaoAtiva, aoTrocarSecao, children,
}: Props) {
  return (
    <View style={s.tela}>
      {/* Faixa 1: barra do topo. No maximo dois icones a direita. */}
      <View style={s.topo}>
        {aoVoltar ? (
          <Pressable onPress={aoVoltar} hitSlop={12} accessibilityLabel="Voltar">
            <Ionicons name="arrow-back" size={24} color="#fff" />
          </Pressable>
        ) : (
          <View style={s.selo} />
        )}
        <Text style={s.titulo} numberOfLines={1}>{titulo}</Text>
        <View style={s.acoes}>
          {acoes.slice(0, 2).map((a) => (
            <Pressable key={a.rotulo} onPress={a.aoTocar} hitSlop={12} accessibilityLabel={a.rotulo}>
              <Ionicons name={a.icone} size={22} color="#fff" />
            </Pressable>
          ))}
        </View>
      </View>
      {/* Faixa 2: contexto. Opcional. */}
      {contexto ? <View style={s.contexto}>{contexto}</View> : null}
      {/* Faixa 3: seletor de secao. UMA linha, no maximo quatro opcoes. */}
      {secoes && secoes.length > 0 ? (
        <View style={s.seletor} accessibilityRole="tablist">
          {secoes.slice(0, 4).map((sec) => {
            const ativa = sec.id === secaoAtiva;
            return (
              <Pressable
                key={sec.id}
                onPress={() => aoTrocarSecao?.(sec.id)}
                style={[s.secao, ativa && s.secaoAtiva]}
                accessibilityRole="tab"
                accessibilityState={{ selected: ativa }}
              >
                <Text style={[s.secaoTexto, ativa && s.secaoTextoAtivo]} numberOfLines={1}>
                  {sec.rotulo}
                </Text>
              </Pressable>
            );
          })}
        </View>
      ) : null}
      {/* Faixa 4: conteudo. Rola. Nunca atras da barra inferior. */}
      <ScrollView contentContainerStyle={s.conteudo}>{children}</ScrollView>
    </View>
  );
}
const s = StyleSheet.create({
  tela: { flex: 1, backgroundColor: cores.fundo },
  topo: {
    flexDirection: "row", alignItems: "center", gap: espaco.sm,
    backgroundColor: cores.primaria, paddingHorizontal: espaco.lg, minHeight: 60,
  },
  selo: { width: 28, height: 28, borderRadius: 14, backgroundColor: cores.destaque },
  titulo: { flex: 1, color: "#fff", fontSize: texto.titulo, fontWeight: "700" },
  acoes: { flexDirection: "row", gap: espaco.md },
  contexto: { paddingHorizontal: espaco.lg, paddingVertical: espaco.sm },
  seletor: {
    flexDirection: "row", gap: espaco.xs,
    paddingHorizontal: espaco.lg, paddingVertical: espaco.sm,
    borderBottomWidth: 1, borderBottomColor: cores.borda,
  },
  secao: {
    flex: 1, alignItems: "center", justifyContent: "center",
    minHeight: 48, borderRadius: raio.pill, borderWidth: 1, borderColor: cores.borda,
  },
  secaoAtiva: { backgroundColor: cores.primaria, borderColor: cores.primaria },
  secaoTexto: { color: cores.textoFraco, fontSize: texto.legenda },
  secaoTextoAtivo: { color: "#fff", fontWeight: "700" },
  conteudo: { padding: espaco.lg, gap: espaco.lg, paddingBottom: espaco.xl },
});
3. A BARRA INFERIOR: QUATRO ÁREAS, NUNCA SETE
3.1 A decisão que precisa ser tomada
O app tem sete áreas. A barra inferior cabe quatro. É preciso escolher o que fica e o que entra dentro de outra coisa.
Perfil | Barra inferior | O que entra dentro
Consumidor | Início, Serviços, Meu caso, Conta | Nada
Escritório | Início, Atendimento, Serviços, Financeiro | CRM e Casos dentro de Atendimento
Contábil | Início, Serviços, Clientes, Fiscal | CRM e Casos dentro de Clientes
Empresa | Início, Serviços, Clientes, Fiscal | CRM dentro de Clientes; Financeiro como aba de Início
3.2 A regra
Regra | Consequência
Máximo quatro itens na barra | O quinto vira subseção de um dos quatro
O item ativo é sempre o da área, nunca o da subseção | Ao abrir CRM dentro de Atendimento, "Atendimento" continua ativo
O rótulo da subseção não repete o da área | "Clientes" não pode ser área e subseção ao mesmo tempo
Ajustes nunca é área | Fica atrás do avatar, no topo
3.3 O código da barra
// frontend/src/components/BarraInferior.tsx
import React from "react";
import { View, Text, Pressable, StyleSheet } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { cores, espaco, texto } from "../theme";
export type Area = { id: string; rotulo: string; icone: keyof typeof Ionicons.glyphMap };
// Quatro areas por perfil. Nunca cinco, nunca sete.
export const AREAS: Record<string, Area[]> = {
  consumidor: [
    { id: "inicio", rotulo: "Início", icone: "home-outline" },
    { id: "servicos", rotulo: "Serviços", icone: "briefcase-outline" },
    { id: "caso", rotulo: "Meu caso", icone: "folder-outline" },
    { id: "conta", rotulo: "Conta", icone: "person-outline" },
  ],
  escritorio: [
    { id: "inicio", rotulo: "Início", icone: "home-outline" },
    { id: "atendimento", rotulo: "Atendimento", icone: "people-outline" },
    { id: "servicos", rotulo: "Serviços", icone: "briefcase-outline" },
    { id: "financeiro", rotulo: "Financeiro", icone: "cash-outline" },
  ],
  contabil: [
    { id: "inicio", rotulo: "Início", icone: "home-outline" },
    { id: "servicos", rotulo: "Serviços", icone: "briefcase-outline" },
    { id: "clientes", rotulo: "Clientes", icone: "people-outline" },
    { id: "fiscal", rotulo: "Fiscal", icone: "document-text-outline" },
  ],
  empresa: [
    { id: "inicio", rotulo: "Início", icone: "home-outline" },
    { id: "servicos", rotulo: "Serviços", icone: "briefcase-outline" },
    { id: "clientes", rotulo: "Clientes", icone: "people-outline" },
    { id: "fiscal", rotulo: "Fiscal", icone: "document-text-outline" },
  ],
};
export function BarraInferior({
  perfil, ativa, aoTrocar,
}: { perfil: string; ativa: string; aoTrocar: (id: string) => void }) {
  const areas = (AREAS[perfil] ?? AREAS.consumidor).slice(0, 4);
  return (
    <View style={s.barra} accessibilityRole="tablist">
      {areas.map((a) => {
        const on = a.id === ativa;
        return (
          <Pressable
            key={a.id}
            onPress={() => aoTrocar(a.id)}
            style={s.item}
            accessibilityRole="tab"
            accessibilityState={{ selected: on }}
            accessibilityLabel={a.rotulo}
          >
            <Ionicons name={a.icone} size={24} color={on ? cores.primaria : cores.textoFraco} />
            <Text style={[s.rotulo, on && s.rotuloAtivo]} numberOfLines={1}>{a.rotulo}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}
const s = StyleSheet.create({
  barra: {
    flexDirection: "row", backgroundColor: cores.superficie,
    borderTopWidth: 1, borderTopColor: cores.borda, minHeight: 68,
    paddingBottom: espaco.xs,
  },
  item: { flex: 1, alignItems: "center", justifyContent: "center", gap: 2, minHeight: 56 },
  rotulo: { color: cores.textoFraco, fontSize: 12 },
  rotuloAtivo: { color: cores.primaria, fontWeight: "700" },
});
4. HIERARQUIA DE AÇÃO: O QUE É ESCOLHA E O QUE É BOTÃO
4.1 O problema real
Na tela de compartilhamento, "Só notas, guias e recibos", "Pasta inteira", "Vale 7 dias", "Vale 30 dias" e "Vale 90 dias" eram todos botões de contorno iguais. Nada indicava que os dois primeiros são escolha única e os três últimos são prazo. O usuário não sabe se está escolhendo ou apertando.
4.2 Os quatro níveis, e como cada um se parece
Nível | Forma | Cor | Quando usar
Escolha única | Círculo de rádio à esquerda | Contorno neutro; selecionado em azul-gelo | Opções mutuamente exclusivas
Escolha de valor | Pílula | Selecionada preenchida em azul-marinho | Prazo, período, filtro rápido
Ação primária | Retângulo preenchido, largura total | Azul-marinho sólido | Uma por tela, no fim do fluxo
Ação secundária | Retângulo com contorno | Contorno azul-marinho | Ao lado da primária, nunca no lugar dela
4.3 A regra que evita confusão
Regra | Por que
Escolha nunca usa preenchimento sólido igual ao da ação primária | Se parecem iguais, o usuário aperta a escolha esperando que execute
Ação primária nunca fica no meio de um grupo de escolhas | O botão de executar vem depois de todas as escolhas
Uma única ação primária por tela | Duas ações sólidas disputam a atenção e nenhuma vence
A escolha selecionada usa azul-gelo, não azul-marinho | O azul-marinho fica reservado para o que executa
4.4 O código dos controles
// frontend/src/components/Controles.tsx
import React from "react";
import { View, Text, Pressable, StyleSheet } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { cores, espaco, raio, texto } from "../theme";
// ESCOLHA UNICA: circulo de radio. Nunca preenchido em azul-marinho.
export function OpcaoUnica({
  titulo, subtitulo, selecionada, aoEscolher,
}: { titulo: string; subtitulo?: string; selecionada: boolean; aoEscolher: () => void }) {
  return (
    <Pressable
      onPress={aoEscolher}
      style={[s.opcao, selecionada && s.opcaoAtiva]}
      accessibilityRole="radio"
      accessibilityState={{ checked: selecionada }}
    >
      <Ionicons
        name={selecionada ? "radio-button-on" : "radio-button-off"}
        size={22}
        color={selecionada ? cores.primaria : cores.textoFraco}
      />
      <View style={{ flex: 1 }}>
        <Text style={s.opcaoTitulo}>{titulo}</Text>
        {subtitulo ? <Text style={s.opcaoSub}>{subtitulo}</Text> : null}
      </View>
    </Pressable>
  );
}
// ESCOLHA DE VALOR: pilula. Selecionada em azul-marinho.
export function Pilula({
  rotulo, selecionada, aoEscolher,
}: { rotulo: string; selecionada: boolean; aoEscolher: () => void }) {
  return (
    <Pressable
      onPress={aoEscolher}
      style={[s.pilula, selecionada && s.pilulaAtiva]}
      accessibilityRole="radio"
      accessibilityState={{ checked: selecionada }}
    >
      <Text style={[s.pilulaTexto, selecionada && s.pilulaTextoAtivo]}>{rotulo}</Text>
    </Pressable>
  );
}
// ACAO PRIMARIA: retangulo solido. Uma por tela.
export function AcaoPrimaria({
  rotulo, aoTocar, desabilitada,
}: { rotulo: string; aoTocar: () => void; desabilitada?: boolean }) {
  return (
    <Pressable
      onPress={aoTocar}
      disabled={desabilitada}
      style={[s.primaria, desabilitada && s.desabilitada]}
      accessibilityRole="button"
    >
      <Text style={s.primariaTexto}>{rotulo}</Text>
    </Pressable>
  );
}
// ACAO SECUNDARIA: contorno. Nunca substitui a primaria.
export function AcaoSecundaria({
  rotulo, aoTocar,
}: { rotulo: string; aoTocar: () => void }) {
  return (
    <Pressable onPress={aoTocar} style={s.secundaria} accessibilityRole="button">
      <Text style={s.secundariaTexto}>{rotulo}</Text>
    </Pressable>
  );
}
const s = StyleSheet.create({
  opcao: {
    flexDirection: "row", alignItems: "center", gap: espaco.sm,
    borderWidth: 1, borderColor: cores.borda, borderRadius: raio.md,
    padding: espaco.md, minHeight: 64, backgroundColor: cores.superficie,
  },
  opcaoAtiva: { borderColor: cores.primaria, backgroundColor: cores.primariaSuave },
  opcaoTitulo: { color: cores.texto, fontSize: texto.corpo, fontWeight: "600" },
  opcaoSub: { color: cores.textoFraco, fontSize: texto.legenda, marginTop: 2 },
  pilula: {
    paddingHorizontal: espaco.md, justifyContent: "center",
    minHeight: 44, borderRadius: raio.pill, borderWidth: 1, borderColor: cores.borda,
  },
  pilulaAtiva: { backgroundColor: cores.primaria, borderColor: cores.primaria },
  pilulaTexto: { color: cores.textoFraco, fontSize: texto.legenda },
  pilulaTextoAtivo: { color: "#fff", fontWeight: "700" },
  primaria: {
    backgroundColor: cores.primaria, borderRadius: raio.md,
    minHeight: 52, alignItems: "center", justifyContent: "center",
  },
  primariaTexto: { color: "#fff", fontSize: texto.corpo, fontWeight: "700" },
  desabilitada: { opacity: 0.45 },
  secundaria: {
    borderWidth: 1, borderColor: cores.primaria, borderRadius: raio.md,
    minHeight: 48, alignItems: "center", justifyContent: "center",
  },
  secundariaTexto: { color: cores.primaria, fontSize: texto.corpo, fontWeight: "600" },
});
5. LISTAS LONGAS: AÇÕES FREQUENTES E GRUPOS RECOLHIDOS
5.1 O problema
A tela de NF-e mostra 33 botões de uma vez. O usuário não sabe por onde começar, e o toque acidental é provável em tela pequena.
5.2 A regra dos três e do resto
Faixa | Quantos itens | Como aparece
Ações frequentes | 3 | Cartões grandes, com ícone, título e subtítulo
Grupos recolhidos | 3 a 6 grupos | Cabeçalho com nome, contagem e seta
Dentro do grupo aberto | 6 a 10 | Grade de dois por linha, botões altos
5.3 O código da lista
// frontend/src/components/ListaAcoes.tsx
import React, { useState } from "react";
import { View, Text, Pressable, StyleSheet } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { cores, espaco, raio, texto } from "../theme";
type Acao = { id: string; rotulo: string; icone: keyof typeof Ionicons.glyphMap };
type Grupo = { id: string; rotulo: string; acoes: Acao[] };
export function ListaAcoes({
  frequentes, grupos, aoTocar,
}: { frequentes: Acao[]; grupos: Grupo[]; aoTocar: (id: string) => void }) {
  const [aberto, setAberto] = useState<string | null>(grupos[0]?.id ?? null);
  return (
    <View style={{ gap: espaco.lg }}>
      {/* No maximo tres acoes frequentes, em cartoes grandes. */}
      <View style={{ gap: espaco.sm }}>
        <Text style={s.titulo}>Ações frequentes</Text>
        {frequentes.slice(0, 3).map((a) => (
          <Pressable key={a.id} onPress={() => aoTocar(a.id)} style={s.cartao} accessibilityRole="button">
            <Ionicons name={a.icone} size={24} color={cores.primaria} />
            <Text style={s.cartaoTexto} numberOfLines={2}>{a.rotulo}</Text>
            <Ionicons name="chevron-forward" size={18} color={cores.textoFraco} />
          </Pressable>
        ))}
      </View>
      {/* Grupos recolhidos. Um aberto por vez. */}
      <View style={{ gap: espaco.sm }}>
        <Text style={s.titulo}>Todas as ações</Text>
        {grupos.map((g) => {
          const on = aberto === g.id;
          return (
            <View key={g.id} style={s.grupo}>
              <Pressable
                onPress={() => setAberto(on ? null : g.id)}
                style={s.grupoCabecalho}
                accessibilityRole="button"
                accessibilityState={{ expanded: on }}
              >
                <Text style={s.grupoTitulo}>{g.rotulo}</Text>
                <View style={s.contagem}>
                  <Text style={s.contagemTexto}>{g.acoes.length}</Text>
                </View>
                <Ionicons name={on ? "chevron-up" : "chevron-down"} size={18} color={cores.textoFraco} />
              </Pressable>
              {on ? (
                <View style={s.grade}>
                  {g.acoes.map((a) => (
                    <Pressable key={a.id} onPress={() => aoTocar(a.id)} style={s.botao} accessibilityRole="button">
                      <Ionicons name={a.icone} size={20} color={cores.primaria} />
                      <Text style={s.botaoTexto} numberOfLines={2}>{a.rotulo}</Text>
                    </Pressable>
                  ))}
                </View>
              ) : null}
            </View>
          );
        })}
      </View>
    </View>
  );
}
const s = StyleSheet.create({
  titulo: { color: cores.texto, fontSize: texto.corpo, fontWeight: "700" },
  cartao: {
    flexDirection: "row", alignItems: "center", gap: espaco.md,
    backgroundColor: cores.primariaSuave, borderRadius: raio.md,
    padding: espaco.md, minHeight: 68,
  },
  cartaoTexto: { flex: 1, color: cores.texto, fontSize: texto.corpo, fontWeight: "600" },
  grupo: { borderWidth: 1, borderColor: cores.borda, borderRadius: raio.md, overflow: "hidden" },
  grupoCabecalho: {
    flexDirection: "row", alignItems: "center", gap: espaco.sm,
    padding: espaco.md, minHeight: 56,
  },
  grupoTitulo: { flex: 1, color: cores.texto, fontSize: texto.corpo, fontWeight: "600" },
  contagem: {
    minWidth: 28, height: 24, borderRadius: 12, backgroundColor: cores.fundo,
    alignItems: "center", justifyContent: "center", paddingHorizontal: espaco.xs,
  },
  contagemTexto: { color: cores.textoFraco, fontSize: texto.legenda },
  grade: { flexDirection: "row", flexWrap: "wrap", gap: espaco.sm, padding: espaco.md, paddingTop: 0 },
  botao: {
    width: "48%", minHeight: 72, alignItems: "center", justifyContent: "center", gap: espaco.xs,
    borderWidth: 1, borderColor: cores.borda, borderRadius: raio.md, padding: espaco.sm,
  },
  botaoTexto: { color: cores.texto, fontSize: texto.legenda, textAlign: "center" },
});
6. TIPOGRAFIA, CONTRASTE E TOQUE
6.1 Os números obrigatórios
Elemento | Mínimo | Recomendado
Corpo de texto | 16 pontos | 18 pontos
Título de seção | 18 pontos | 20 pontos
Título de tela | 20 pontos | 22 pontos
Altura de botão | 48 pontos | 52 pontos
Área de toque de ícone | 44 pontos | 48 pontos
Contraste de texto | 4,5:1 | 7:1
6.2 O que nunca fazer
Proibido | Por que
Texto cinza claro sobre fundo claro | O público é majoritariamente idoso
Texto abaixo de 16 pontos no corpo | Não é lido sem esforço
Botão abaixo de 48 pontos | Toque acidental
Ícone sem rótulo visível na barra inferior | O ícone sozinho não é compreendido
Texto cortado com reticências em ação | O usuário não sabe o que o botão faz
6.3 O tema
// frontend/src/theme.ts — os tokens que todas as telas usam
export const cores = {
  primaria: "#24396B",
  primariaSuave: "#E3EEF0",
  destaque: "#E9B23C",
  fundo: "#F4F8F8",
  superficie: "#FFFFFF",
  borda: "#D9E3E6",
  texto: "#1F1F1F",
  textoFraco: "#56656A",
  erro: "#B42318",
  erroSuave: "#FDECEA",
  sucesso: "#1E6B47",
  sucessoSuave: "#E8F3ED",
  sobrePrimaria: "#FFFFFF",
};
export const texto = { titulo: 22, corpo: 17, legenda: 15 };
export const espaco = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24 };
export const raio = { sm: 8, md: 12, lg: 16, pill: 999 };
7. ESTADO VAZIO E ESTADO DE ERRO
7.1 Estado vazio
Toda lista vazia mostra três coisas, nunca uma tela em branco: um ícone, uma frase que diz o que fazer, e o botão que faz.
Tela | Título | Ação
Clientes | "Nenhum cliente ainda" | "Cadastrar cliente"
Documentos | "Nenhum documento neste mês" | "Enviar documento"
Links | "Nenhum link ativo" | "Criar e enviar link"
7.2 Estado de erro
Regra | Exemplo
Diz o que aconteceu, em linguagem simples | "Não foi possível carregar os clientes."
Diz o que fazer | "Toque para tentar de novo."
Nunca mostra só código | Proibido: "erro 500" ou "transicao_invalida"
Nunca culpa o usuário | Proibido: "você digitou errado"
7.3 O código do estado vazio
// frontend/src/components/EstadoVazio.tsx
import React from "react";
import { View, Text, StyleSheet } from "react-native";
import { Ionicons } from "@expo/vector-icons";
import { cores, espaco, raio, texto } from "../theme";
import { AcaoPrimaria } from "./Controles";
export function EstadoVazio({
  icone, titulo, explicacao, rotuloAcao, aoAgir,
}: {
  icone: keyof typeof Ionicons.glyphMap; titulo: string; explicacao: string;
  rotuloAcao: string; aoAgir: () => void;
}) {
  return (
    <View style={s.cartao}>
      <Ionicons name={icone} size={48} color={cores.secundaria ?? "#4F8C8A"} />
      <Text style={s.titulo}>{titulo}</Text>
      <Text style={s.texto}>{explicacao}</Text>
      <View style={{ alignSelf: "stretch", marginTop: espaco.sm }}>
        <AcaoPrimaria rotulo={rotuloAcao} aoTocar={aoAgir} />
      </View>
    </View>
  );
}
const s = StyleSheet.create({
  cartao: {
    alignItems: "center", gap: espaco.sm, padding: espaco.xl,
    borderWidth: 1, borderColor: cores.borda, borderRadius: raio.lg,
    backgroundColor: cores.superficie,
  },
  titulo: { color: cores.texto, fontSize: 20, fontWeight: "700", textAlign: "center" },
  texto: { color: cores.texto, fontSize: texto.corpo, textAlign: "center", lineHeight: 24 },
});
8. CHECKLIST ANTES DE PUBLICAR UMA TELA
[  ]  A tela tem no máximo uma fileira de abas no topo
[  ]  A barra inferior tem no máximo quatro áreas
[  ]  Nenhum rótulo aparece em duas fileiras
[  ]  Nenhum botão flutuante cobre conteúdo
[  ]  A ação primária é única e fica depois das escolhas
[  ]  Escolha e ação têm formas visuais diferentes
[  ]  Corpo de texto com 16 pontos ou mais
[  ]  Todo botão tem 48 pontos de altura ou mais
[  ]  Nenhum texto cortado por overflow
[  ]  Lista longa tem ações frequentes e grupos recolhidos
[  ]  Lista vazia mostra ícone, explicação e ação
[  ]  Erro diz o que aconteceu e o que fazer
[  ]  Nenhum elemento de depuração visível
[  ]  A tela foi conferida em largura de 360 pontos
9. O QUE NÃO FAZER
Não empilhar fileiras de abas. Uma no topo, uma embaixo, nunca duas no topo.
Não repetir o mesmo rótulo em níveis diferentes.
Não usar azul-marinho sólido em escolha. O sólido é da ação.
Não colocar duas ações primárias na mesma tela.
Não esconder serviço travado. Ele aparece com o motivo.
Não deixar lista vazia sem explicação e sem ação.
Não usar texto cinza claro sobre fundo claro.
Não publicar antes de regerar backend/webapp/.
SUMÁRIO
1.O diagnóstico que originou este guia
2.A estrutura padrão de toda tela
3.A barra inferior: quatro áreas, nunca sete
4.Hierarquia de ação: o que é escolha e o que é botão
5.Listas longas: ações frequentes e grupos recolhidos
6.Tipografia, contraste e toque
7.Estado vazio e estado de erro
8.Checklist antes de publicar uma tela
9.O que não fazer