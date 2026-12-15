// gerado por backend/scripts/export_catalogo.py - nao editar
export const CATALOGO = {
  "etapas": [
    {
      "numero": 1,
      "nome": "Entender o caso"
    },
    {
      "numero": 2,
      "nome": "Conferir a prova"
    },
    {
      "numero": 3,
      "nome": "Calcular"
    },
    {
      "numero": 4,
      "nome": "Pedir e recorrer"
    },
    {
      "numero": 5,
      "nome": "Entregar"
    },
    {
      "numero": 6,
      "nome": "Fechar o financeiro"
    }
  ],
  "perfis": {
    "consumidor": {
      "fluxo": [
        {
          "etapa": 1,
          "nome": "Entender o caso",
          "itens": [
            {
              "slug": "diagnostico-caso",
              "nome": "Descobrir o meu direito",
              "perfil": "consumidor",
              "ato": "Entender o caso",
              "ordem": 0,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 1
            }
          ]
        },
        {
          "etapa": 2,
          "nome": "Conferir a prova",
          "itens": [
            {
              "slug": "revisao-beneficio",
              "nome": "Conferir o valor do beneficio",
              "perfil": "consumidor",
              "ato": "Conferir a prova",
              "ordem": 5,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "pagamento-nao-recebido",
              "nome": "Meu pagamento nao caiu",
              "perfil": "consumidor",
              "ato": "Conferir a prova",
              "ordem": 9,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "relatorio-caso-especial",
              "nome": "Raio-X com tempo especial",
              "perfil": "consumidor",
              "ato": "Conferir a prova",
              "ordem": 10,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "relatorio-caso",
              "nome": "Raio-X do CNIS e da carteira",
              "perfil": "consumidor",
              "ato": "Conferir a prova",
              "ordem": 11,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            }
          ]
        },
        {
          "etapa": 3,
          "nome": "Calcular",
          "itens": [
            {
              "slug": "guia-contribuicao-atraso",
              "nome": "Pagar contribuicoes atrasadas",
              "perfil": "consumidor",
              "ato": "Calcular",
              "ordem": 19,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "planejamento-empresario",
              "nome": "Planejar a aposentadoria do socio",
              "perfil": "consumidor",
              "ato": "Calcular",
              "ordem": 21,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "simulacao-beneficio",
              "nome": "Quando e com quanto me aposento",
              "perfil": "consumidor",
              "ato": "Calcular",
              "ordem": 22,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 3
            }
          ]
        },
        {
          "etapa": 4,
          "nome": "Pedir e recorrer",
          "itens": [
            {
              "slug": "acompanhamento-caso",
              "nome": "Acompanhar o pedido no INSS",
              "perfil": "consumidor",
              "ato": "Pedir e recorrer",
              "ordem": 27,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "auxilio-acidente",
              "nome": "Auxilio-acidente",
              "perfil": "consumidor",
              "ato": "Pedir e recorrer",
              "ordem": 28,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "bpc-loas",
              "nome": "BPC/LOAS",
              "perfil": "consumidor",
              "ato": "Pedir e recorrer",
              "ordem": 29,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "requerimento-beneficio",
              "nome": "Pedir o meu beneficio ao INSS",
              "perfil": "consumidor",
              "ato": "Pedir e recorrer",
              "ordem": 38,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 4
            },
            {
              "slug": "preparacao-pericia",
              "nome": "Preparar a pericia medica",
              "perfil": "consumidor",
              "ato": "Pedir e recorrer",
              "ordem": 42,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "recurso-negativa",
              "nome": "Recorrer da negativa do INSS",
              "perfil": "consumidor",
              "ato": "Pedir e recorrer",
              "ordem": 43,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            }
          ]
        },
        {
          "etapa": 6,
          "nome": "Fechar o financeiro",
          "itens": [
            {
              "slug": "isencao-ir-doenca-grave",
              "nome": "Parar de pagar IR por doenca grave",
              "perfil": "consumidor",
              "ato": "Fechar o financeiro",
              "ordem": 53,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "restituicao-teto",
              "nome": "Receber o INSS pago acima do teto",
              "perfil": "consumidor",
              "ato": "Fechar o financeiro",
              "ordem": 54,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            }
          ]
        }
      ],
      "destaques": [
        "diagnostico-caso",
        "simulacao-beneficio",
        "requerimento-beneficio"
      ]
    },
    "escritorio": {
      "fluxo": [
        {
          "etapa": 1,
          "nome": "Entender o caso",
          "itens": [
            {
              "slug": "diagnostico-caso",
              "nome": "Descobrir o meu direito",
              "perfil": "escritorio",
              "ato": "Entender o caso",
              "ordem": 0,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 1
            }
          ]
        },
        {
          "etapa": 2,
          "nome": "Conferir a prova",
          "itens": [
            {
              "slug": "conferencia-carta",
              "nome": "Conferencia da carta de concessao",
              "perfil": "escritorio",
              "ato": "Conferir a prova",
              "ordem": 2,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "conferencia-pagamento",
              "nome": "Conferencia dos pagamentos",
              "perfil": "escritorio",
              "ato": "Conferir a prova",
              "ordem": 4,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "leitura-cnis-ppp",
              "nome": "Leitura do CNIS e do PPP",
              "perfil": "escritorio",
              "ato": "Conferir a prova",
              "ordem": 6,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "mapa-auto-infracao",
              "nome": "Leitura do auto de infracao",
              "perfil": "escritorio",
              "ato": "Conferir a prova",
              "ordem": 7,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "leitura-cnis",
              "nome": "Leitura e conferencia do CNIS",
              "perfil": "escritorio",
              "ato": "Conferir a prova",
              "ordem": 8,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": true,
              "etapa": 2
            }
          ]
        },
        {
          "etapa": 3,
          "nome": "Calcular",
          "itens": [
            {
              "slug": "analise-revisao",
              "nome": "Analise de revisao",
              "perfil": "escritorio",
              "ato": "Calcular",
              "ordem": 12,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": true,
              "etapa": 3
            },
            {
              "slug": "correcao-vinculos",
              "nome": "Correcao de vinculos do CNIS",
              "perfil": "escritorio",
              "ato": "Calcular",
              "ordem": 15,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "guia-contribuicao-atraso",
              "nome": "Pagar contribuicoes atrasadas",
              "perfil": "escritorio",
              "ato": "Calcular",
              "ordem": 19,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "planejamento-empresario",
              "nome": "Planejar a aposentadoria do socio",
              "perfil": "escritorio",
              "ato": "Calcular",
              "ordem": 21,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "simulacao-aposentadoria",
              "nome": "Simulacao de aposentadoria",
              "perfil": "escritorio",
              "ato": "Calcular",
              "ordem": 25,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            }
          ]
        },
        {
          "etapa": 4,
          "nome": "Pedir e recorrer",
          "itens": [
            {
              "slug": "acompanhamento-caso",
              "nome": "Acompanhar o pedido no INSS",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 27,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "peca-judicial-recurso",
              "nome": "Peca judicial a partir do recurso",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 34,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "requerimento-beneficio-cliente",
              "nome": "Pedido de beneficio do cliente",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 35,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "requerimento-pagamento",
              "nome": "Pedido dos meses nao pagos",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 37,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "peticao-revisao",
              "nome": "Peticao de revisao",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 39,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "acao-justica",
              "nome": "Peticao inicial",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 40,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "preparacao-pericia",
              "nome": "Preparar a pericia medica",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 42,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "recurso-indeferimento",
              "nome": "Recurso administrativo",
              "perfil": "escritorio",
              "ato": "Pedir e recorrer",
              "ordem": 44,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": true,
              "etapa": 4
            }
          ]
        },
        {
          "etapa": 5,
          "nome": "Entregar",
          "itens": [
            {
              "slug": "procuracao",
              "nome": "Procuracao e contrato",
              "perfil": "escritorio",
              "ato": "Entregar",
              "ordem": 46,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 5
            },
            {
              "slug": "relatorio-pendencias",
              "nome": "Relatorio de pendencias",
              "perfil": "escritorio",
              "ato": "Entregar",
              "ordem": 47,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 5
            }
          ]
        },
        {
          "etapa": 6,
          "nome": "Fechar o financeiro",
          "itens": [
            {
              "slug": "gestao-caixa",
              "nome": "Caixa e a receber",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 48,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "consulta-receita",
              "nome": "Consulta Receita de CNPJ",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 49,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "emissao-nfse",
              "nome": "Emissao de NFS-e",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 50,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "honorarios",
              "nome": "Honorarios e parcelamento",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 51,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "integra-contador",
              "nome": "Integra Contador",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 52,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "isencao-ir-doenca-grave",
              "nome": "Parar de pagar IR por doenca grave",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 53,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "restituicao-teto",
              "nome": "Receber o INSS pago acima do teto",
              "perfil": "escritorio",
              "ato": "Fechar o financeiro",
              "ordem": 54,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            }
          ]
        }
      ],
      "destaques": [
        "leitura-cnis",
        "analise-revisao",
        "recurso-indeferimento"
      ]
    },
    "contabil": {
      "fluxo": [
        {
          "etapa": 1,
          "nome": "Entender o caso",
          "itens": [
            {
              "slug": "mapa-envelhecimento",
              "nome": "Mapa de envelhecimento da equipe",
              "perfil": "contabil",
              "ato": "Entender o caso",
              "ordem": 1,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 1
            }
          ]
        },
        {
          "etapa": 2,
          "nome": "Conferir a prova",
          "itens": [
            {
              "slug": "conferencia-evento-folha",
              "nome": "Conferencia do eSocial",
              "perfil": "contabil",
              "ato": "Conferir a prova",
              "ordem": 3,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "mapa-auto-infracao",
              "nome": "Leitura do auto de infracao",
              "perfil": "contabil",
              "ato": "Conferir a prova",
              "ordem": 7,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            }
          ]
        },
        {
          "etapa": 3,
          "nome": "Calcular",
          "itens": [
            {
              "slug": "conferencia-compensacao",
              "nome": "Compensacao previdenciaria",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 13,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "conferencia-enquadramento",
              "nome": "Conferencia de enquadramento",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 14,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 3
            },
            {
              "slug": "simulacao-desoneracao",
              "nome": "Desoneracao da folha",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 16,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "auditoria-exposicao",
              "nome": "Exposicao por funcao",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 17,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": true,
              "etapa": 3
            },
            {
              "slug": "mapa-tecnico-tempo-especial",
              "nome": "Mapa de tempo especial por funcao",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 18,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "guia-contribuicao-atraso",
              "nome": "Pagar contribuicoes atrasadas",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 19,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "diagnostico-passivo",
              "nome": "Passivo previdenciario",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 20,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "planejamento-empresario",
              "nome": "Planejar a aposentadoria do socio",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 21,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "conferencia-retencao",
              "nome": "Retencao de 11 por cento",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 23,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "revisao-beneficio-trabalhador",
              "nome": "Revisao do beneficio do funcionario",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 24,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "simulacao-aposentadoria-trabalhador",
              "nome": "Simulacao do funcionario",
              "perfil": "contabil",
              "ato": "Calcular",
              "ordem": 26,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            }
          ]
        },
        {
          "etapa": 4,
          "nome": "Pedir e recorrer",
          "itens": [
            {
              "slug": "guia-defesa-administrativa",
              "nome": "Defesa administrativa do auto",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 30,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "tese-defensiva-auto",
              "nome": "Escolha da tese de defesa",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 32,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "folha-pagamento",
              "nome": "Folha de pagamento completa",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 33,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 4
            },
            {
              "slug": "peca-judicial-recurso",
              "nome": "Peca judicial a partir do recurso",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 34,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "requerimento-beneficio-trabalhador",
              "nome": "Pedido de beneficio do funcionario",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 36,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "preparacao-pericia-trabalhador",
              "nome": "Preparacao para a pericia",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 41,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "recurso-indeferimento-trabalhador",
              "nome": "Recurso da negativa do funcionario",
              "perfil": "contabil",
              "ato": "Pedir e recorrer",
              "ordem": 45,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            }
          ]
        },
        {
          "etapa": 6,
          "nome": "Fechar o financeiro",
          "itens": [
            {
              "slug": "gestao-caixa",
              "nome": "Caixa e a receber",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 48,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "consulta-receita",
              "nome": "Consulta Receita de CNPJ",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 49,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "emissao-nfse",
              "nome": "Emissao de NFS-e",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 50,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "honorarios",
              "nome": "Honorarios e parcelamento",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 51,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "integra-contador",
              "nome": "Integra Contador",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 52,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "isencao-ir-doenca-grave",
              "nome": "Parar de pagar IR por doenca grave",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 53,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "restituicao-teto",
              "nome": "Receber o INSS pago acima do teto",
              "perfil": "contabil",
              "ato": "Fechar o financeiro",
              "ordem": 54,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            }
          ]
        }
      ],
      "destaques": [
        "folha-pagamento",
        "auditoria-exposicao",
        "conferencia-enquadramento"
      ]
    },
    "empresa": {
      "fluxo": [
        {
          "etapa": 1,
          "nome": "Entender o caso",
          "itens": [
            {
              "slug": "mapa-envelhecimento",
              "nome": "Mapa de envelhecimento da equipe",
              "perfil": "empresa",
              "ato": "Entender o caso",
              "ordem": 1,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 1
            }
          ]
        },
        {
          "etapa": 2,
          "nome": "Conferir a prova",
          "itens": [
            {
              "slug": "conferencia-evento-folha",
              "nome": "Conferencia do eSocial",
              "perfil": "empresa",
              "ato": "Conferir a prova",
              "ordem": 3,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 2
            },
            {
              "slug": "mapa-auto-infracao",
              "nome": "Leitura do auto de infracao",
              "perfil": "empresa",
              "ato": "Conferir a prova",
              "ordem": 7,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 2
            }
          ]
        },
        {
          "etapa": 3,
          "nome": "Calcular",
          "itens": [
            {
              "slug": "conferencia-enquadramento",
              "nome": "Conferencia de enquadramento",
              "perfil": "empresa",
              "ato": "Calcular",
              "ordem": 14,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "auditoria-exposicao",
              "nome": "Exposicao por funcao",
              "perfil": "empresa",
              "ato": "Calcular",
              "ordem": 17,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "diagnostico-passivo",
              "nome": "Passivo previdenciario",
              "perfil": "empresa",
              "ato": "Calcular",
              "ordem": 20,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 3
            },
            {
              "slug": "planejamento-empresario",
              "nome": "Planejar a aposentadoria do socio",
              "perfil": "empresa",
              "ato": "Calcular",
              "ordem": 21,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 3
            }
          ]
        },
        {
          "etapa": 4,
          "nome": "Pedir e recorrer",
          "itens": [
            {
              "slug": "guia-orientacao-defesa",
              "nome": "Defesa administrativa do auto",
              "perfil": "empresa",
              "ato": "Pedir e recorrer",
              "ordem": 31,
              "modelo": "assinatura",
              "usa_ia": true,
              "creditos": 1,
              "creditos_ia": 1,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - 1 credito",
              "destaque": false,
              "etapa": 4
            },
            {
              "slug": "folha-pagamento",
              "nome": "Folha de pagamento completa",
              "perfil": "empresa",
              "ato": "Pedir e recorrer",
              "ordem": 33,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 4
            }
          ]
        },
        {
          "etapa": 6,
          "nome": "Fechar o financeiro",
          "itens": [
            {
              "slug": "gestao-caixa",
              "nome": "Caixa e a receber",
              "perfil": "empresa",
              "ato": "Fechar o financeiro",
              "ordem": 48,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 6
            },
            {
              "slug": "consulta-receita",
              "nome": "Consulta Receita de CNPJ",
              "perfil": "empresa",
              "ato": "Fechar o financeiro",
              "ordem": 49,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            },
            {
              "slug": "emissao-nfse",
              "nome": "Emissao de NFS-e",
              "perfil": "empresa",
              "ato": "Fechar o financeiro",
              "ordem": 50,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": true,
              "etapa": 6
            },
            {
              "slug": "integra-contador",
              "nome": "Integra Contador",
              "perfil": "empresa",
              "ato": "Fechar o financeiro",
              "ordem": 52,
              "modelo": "assinatura",
              "usa_ia": false,
              "creditos": 0,
              "creditos_ia": 0,
              "preco_centavos": null,
              "preco_mensal_centavos": null,
              "preco_anual_centavos": null,
              "rotulo_plano": "Incluido na assinatura - sem credito",
              "destaque": false,
              "etapa": 6
            }
          ]
        }
      ],
      "destaques": [
        "gestao-caixa",
        "emissao-nfse",
        "folha-pagamento"
      ]
    }
  },
  "planos": [
    {
      "perfil": "escritorio",
      "plano": "basico",
      "nome": "Basico",
      "assentos": 1,
      "mensal": 69.9,
      "orcamento": 15.4,
      "franquia": {
        "leituras": 25
      },
      "ciclos": [
        {
          "perfil": "escritorio",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 69.9,
          "total": 69.9,
          "assentos": 1,
          "franquia": {
            "leituras": 25
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        },
        {
          "perfil": "escritorio",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 62.91,
          "total": 377.46,
          "assentos": 1,
          "franquia": {
            "leituras": 25
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        },
        {
          "perfil": "escritorio",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 55.92,
          "total": 671.04,
          "assentos": 1,
          "franquia": {
            "leituras": 25
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        }
      ],
      "oabs": 1
    },
    {
      "perfil": "escritorio",
      "plano": "inter",
      "nome": "Intermediario",
      "assentos": 3,
      "mensal": 149.9,
      "orcamento": 39.0,
      "franquia": {
        "leituras": 65
      },
      "ciclos": [
        {
          "perfil": "escritorio",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 149.9,
          "total": 149.9,
          "assentos": 3,
          "franquia": {
            "leituras": 65
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        },
        {
          "perfil": "escritorio",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 134.91,
          "total": 809.46,
          "assentos": 3,
          "franquia": {
            "leituras": 65
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        },
        {
          "perfil": "escritorio",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 119.92,
          "total": 1439.04,
          "assentos": 3,
          "franquia": {
            "leituras": 65
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        }
      ],
      "oabs": 3
    },
    {
      "perfil": "escritorio",
      "plano": "pro",
      "nome": "Pro",
      "assentos": 6,
      "mensal": 229.9,
      "orcamento": 73.5,
      "franquia": {
        "leituras": 122
      },
      "ciclos": [
        {
          "perfil": "escritorio",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 229.9,
          "total": 229.9,
          "assentos": 6,
          "franquia": {
            "leituras": 122
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        },
        {
          "perfil": "escritorio",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 206.91,
          "total": 1241.46,
          "assentos": 6,
          "franquia": {
            "leituras": 122
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        },
        {
          "perfil": "escritorio",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 183.92,
          "total": 2207.04,
          "assentos": 6,
          "franquia": {
            "leituras": 122
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        }
      ],
      "oabs": 6
    },
    {
      "perfil": "contabil",
      "plano": "basico",
      "nome": "Basico",
      "assentos": 1,
      "mensal": 69.9,
      "orcamento": 15.4,
      "franquia": {
        "declaracoes": 7,
        "notas": 56
      },
      "ciclos": [
        {
          "perfil": "contabil",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 69.9,
          "total": 69.9,
          "assentos": 1,
          "franquia": {
            "declaracoes": 7,
            "notas": 56
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        },
        {
          "perfil": "contabil",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 62.91,
          "total": 377.46,
          "assentos": 1,
          "franquia": {
            "declaracoes": 7,
            "notas": 56
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        },
        {
          "perfil": "contabil",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 55.92,
          "total": 671.04,
          "assentos": 1,
          "franquia": {
            "declaracoes": 7,
            "notas": 56
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        }
      ],
      "oabs": 1
    },
    {
      "perfil": "contabil",
      "plano": "inter",
      "nome": "Intermediario",
      "assentos": 3,
      "mensal": 149.9,
      "orcamento": 39.0,
      "franquia": {
        "declaracoes": 18,
        "notas": 143
      },
      "ciclos": [
        {
          "perfil": "contabil",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 149.9,
          "total": 149.9,
          "assentos": 3,
          "franquia": {
            "declaracoes": 18,
            "notas": 143
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        },
        {
          "perfil": "contabil",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 134.91,
          "total": 809.46,
          "assentos": 3,
          "franquia": {
            "declaracoes": 18,
            "notas": 143
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        },
        {
          "perfil": "contabil",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 119.92,
          "total": 1439.04,
          "assentos": 3,
          "franquia": {
            "declaracoes": 18,
            "notas": 143
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        }
      ],
      "oabs": 3
    },
    {
      "perfil": "contabil",
      "plano": "pro",
      "nome": "Pro",
      "assentos": 6,
      "mensal": 229.9,
      "orcamento": 73.5,
      "franquia": {
        "declaracoes": 34,
        "notas": 269
      },
      "ciclos": [
        {
          "perfil": "contabil",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 229.9,
          "total": 229.9,
          "assentos": 6,
          "franquia": {
            "declaracoes": 34,
            "notas": 269
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        },
        {
          "perfil": "contabil",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 206.91,
          "total": 1241.46,
          "assentos": 6,
          "franquia": {
            "declaracoes": 34,
            "notas": 269
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        },
        {
          "perfil": "contabil",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 183.92,
          "total": 2207.04,
          "assentos": 6,
          "franquia": {
            "declaracoes": 34,
            "notas": 269
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        }
      ],
      "oabs": 6
    },
    {
      "perfil": "contabil",
      "plano": "volume",
      "nome": "Volume",
      "assentos": 6,
      "mensal": 399.0,
      "orcamento": 150.0,
      "franquia": {
        "declaracoes": 70,
        "notas": 550
      },
      "ciclos": [
        {
          "perfil": "contabil",
          "plano": "volume",
          "nome": "Volume",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 399.0,
          "total": 399.0,
          "assentos": 6,
          "franquia": {
            "declaracoes": 70,
            "notas": 550
          },
          "orcamento": 150.0,
          "custo_pct": 37.59,
          "margem_pct": 62.41
        },
        {
          "perfil": "contabil",
          "plano": "volume",
          "nome": "Volume",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 359.1,
          "total": 2154.6,
          "assentos": 6,
          "franquia": {
            "declaracoes": 70,
            "notas": 550
          },
          "orcamento": 150.0,
          "custo_pct": 37.59,
          "margem_pct": 62.41
        },
        {
          "perfil": "contabil",
          "plano": "volume",
          "nome": "Volume",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 319.2,
          "total": 3830.4,
          "assentos": 6,
          "franquia": {
            "declaracoes": 70,
            "notas": 550
          },
          "orcamento": 150.0,
          "custo_pct": 37.59,
          "margem_pct": 62.41
        }
      ],
      "oabs": 10
    },
    {
      "perfil": "empresa",
      "plano": "basico",
      "nome": "Basico",
      "assentos": 1,
      "mensal": 69.9,
      "orcamento": 15.4,
      "franquia": {
        "leituras": 7,
        "declaracoes": 2,
        "notas": 56
      },
      "ciclos": [
        {
          "perfil": "empresa",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 69.9,
          "total": 69.9,
          "assentos": 1,
          "franquia": {
            "leituras": 7,
            "declaracoes": 2,
            "notas": 56
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        },
        {
          "perfil": "empresa",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 62.91,
          "total": 377.46,
          "assentos": 1,
          "franquia": {
            "leituras": 7,
            "declaracoes": 2,
            "notas": 56
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        },
        {
          "perfil": "empresa",
          "plano": "basico",
          "nome": "Basico",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 55.92,
          "total": 671.04,
          "assentos": 1,
          "franquia": {
            "leituras": 7,
            "declaracoes": 2,
            "notas": 56
          },
          "orcamento": 15.4,
          "custo_pct": 22.03,
          "margem_pct": 77.97
        }
      ],
      "oabs": 1
    },
    {
      "perfil": "empresa",
      "plano": "inter",
      "nome": "Intermediario",
      "assentos": 3,
      "mensal": 149.9,
      "orcamento": 39.0,
      "franquia": {
        "leituras": 19,
        "declaracoes": 6,
        "notas": 143
      },
      "ciclos": [
        {
          "perfil": "empresa",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 149.9,
          "total": 149.9,
          "assentos": 3,
          "franquia": {
            "leituras": 19,
            "declaracoes": 6,
            "notas": 143
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        },
        {
          "perfil": "empresa",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 134.91,
          "total": 809.46,
          "assentos": 3,
          "franquia": {
            "leituras": 19,
            "declaracoes": 6,
            "notas": 143
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        },
        {
          "perfil": "empresa",
          "plano": "inter",
          "nome": "Intermediario",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 119.92,
          "total": 1439.04,
          "assentos": 3,
          "franquia": {
            "leituras": 19,
            "declaracoes": 6,
            "notas": 143
          },
          "orcamento": 39.0,
          "custo_pct": 26.02,
          "margem_pct": 73.98
        }
      ],
      "oabs": 3
    },
    {
      "perfil": "empresa",
      "plano": "pro",
      "nome": "Pro",
      "assentos": 6,
      "mensal": 229.9,
      "orcamento": 73.5,
      "franquia": {
        "leituras": 36,
        "declaracoes": 11,
        "notas": 269
      },
      "ciclos": [
        {
          "perfil": "empresa",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 229.9,
          "total": 229.9,
          "assentos": 6,
          "franquia": {
            "leituras": 36,
            "declaracoes": 11,
            "notas": 269
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        },
        {
          "perfil": "empresa",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 206.91,
          "total": 1241.46,
          "assentos": 6,
          "franquia": {
            "leituras": 36,
            "declaracoes": 11,
            "notas": 269
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        },
        {
          "perfil": "empresa",
          "plano": "pro",
          "nome": "Pro",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 183.92,
          "total": 2207.04,
          "assentos": 6,
          "franquia": {
            "leituras": 36,
            "declaracoes": 11,
            "notas": 269
          },
          "orcamento": 73.5,
          "custo_pct": 31.97,
          "margem_pct": 68.03
        }
      ],
      "oabs": 6
    },
    {
      "perfil": "empresa",
      "plano": "volume",
      "nome": "Volume",
      "assentos": 6,
      "mensal": 399.0,
      "orcamento": 150.0,
      "franquia": {
        "leituras": 75,
        "declaracoes": 23,
        "notas": 550
      },
      "ciclos": [
        {
          "perfil": "empresa",
          "plano": "volume",
          "nome": "Volume",
          "ciclo": "mensal",
          "meses": 1,
          "desconto_pct": 0.0,
          "por_mes": 399.0,
          "total": 399.0,
          "assentos": 6,
          "franquia": {
            "leituras": 75,
            "declaracoes": 23,
            "notas": 550
          },
          "orcamento": 150.0,
          "custo_pct": 37.59,
          "margem_pct": 62.41
        },
        {
          "perfil": "empresa",
          "plano": "volume",
          "nome": "Volume",
          "ciclo": "semestral",
          "meses": 6,
          "desconto_pct": 10.0,
          "por_mes": 359.1,
          "total": 2154.6,
          "assentos": 6,
          "franquia": {
            "leituras": 75,
            "declaracoes": 23,
            "notas": 550
          },
          "orcamento": 150.0,
          "custo_pct": 37.59,
          "margem_pct": 62.41
        },
        {
          "perfil": "empresa",
          "plano": "volume",
          "nome": "Volume",
          "ciclo": "anual",
          "meses": 12,
          "desconto_pct": 20.0,
          "por_mes": 319.2,
          "total": 3830.4,
          "assentos": 6,
          "franquia": {
            "leituras": 75,
            "declaracoes": 23,
            "notas": 550
          },
          "orcamento": 150.0,
          "custo_pct": 37.59,
          "margem_pct": 62.41
        }
      ],
      "oabs": 10
    }
  ],
  "pacotes": {}
} as const;
