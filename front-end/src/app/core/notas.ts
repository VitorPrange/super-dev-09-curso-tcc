import { HttpClient } from '@angular/common/http';
import { Service, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_URL } from './api';
import { Pagina, semVazios } from './produtos';

export type EstadoNota =
  | 'AGUARDANDO_CIENCIA'
  | 'BAIXANDO_ITENS'
  | 'AGUARDANDO_APROVACAO'
  | 'RASCUNHO'
  | 'APLICADA'
  | 'CONCLUIDA'
  | 'REJEITADA'
  | 'COM_ERRO';

export const NOME_ESTADO: Record<EstadoNota, string> = {
  AGUARDANDO_CIENCIA: 'Aguardando ciência',
  BAIXANDO_ITENS: 'Baixando itens',
  AGUARDANDO_APROVACAO: 'Aguardando aprovação',
  RASCUNHO: 'Rascunho',
  APLICADA: 'Etiquetas pendentes',
  CONCLUIDA: 'Concluída',
  REJEITADA: 'Rejeitada',
  COM_ERRO: 'Com erro',
};

export interface NotaLinha {
  id: number;
  chave: string | null;
  numero: string | null;
  serie: string | null;
  fornecedor_id: number | null;
  fornecedor_nome: string | null;
  valor_total: number | null;
  emitida_em: string | null;
  recebida_em: string;
  origem: 'SEFAZ' | 'MANUAL';
  estado: EstadoNota;
  manifestacao: string;
  qtd_itens: number;
  aberta: boolean;
  aviso: string | null;
  erro_codigo: string | null;
  erro_detalhe: string | null;
  /** O fornecedor cancelou a nota no site do governo (só marca; nada muda sozinho). */
  cancelada_em: string | null;
}

export interface ResumoNotas {
  por_estado: Record<EstadoNota, number>;
  pendentes: number;
  nao_abertas: number;
  manifestacao_pendente: number;
}

export interface ResultadoImportacao {
  arquivo: string;
  status: 'PRONTA' | 'DUPLICADA' | 'ERRO';
  /** null: nada foi gravado (arquivo com problema ou nota repetida). */
  nota_id: number | null;
  mensagem: string;
  aviso: string | null;
  duplicada_de_id: number | null;
}

export interface FiltroNotas {
  /** `estado`, `pendentes` e `manifestacao_pendente` somam: basta a nota bater com um deles. */
  estado?: EstadoNota[];
  pendentes?: boolean;
  manifestacao_pendente?: boolean;
  de?: string;
  ate?: string;
  q?: string;
  pagina?: number;
  por_pagina?: number;
}

/** "000.123" a partir do número da nota. */
export function numeroNota(numero: string | null): string {
  if (!numero) return '—';
  // Pelo menos 6 dígitos, com ponto a cada 3: 000.118 · 1.355.203 (igual ao histórico).
  return /^\d+$/.test(numero) ? numero.padStart(6, '0').replace(/\B(?=(\d{3})+$)/g, '.') : numero;
}

@Service()
export class NotasService {
  private readonly http = inject(HttpClient);

  listar(filtro: FiltroNotas): Observable<Pagina<NotaLinha>> {
    return this.http.get<Pagina<NotaLinha>>(`${API_URL}/notas`, { params: semVazios(filtro) });
  }

  resumo(): Observable<ResumoNotas> {
    return this.http.get<ResumoNotas>(`${API_URL}/notas/resumo`);
  }

  importar(arquivos: File[]): Observable<ResultadoImportacao[]> {
    const form = new FormData();
    for (const a of arquivos) form.append('arquivos', a, a.name);
    return this.http.post<ResultadoImportacao[]>(`${API_URL}/notas/importar`, form);
  }

  descartar(id: number): Observable<void> {
    return this.http.post<void>(`${API_URL}/notas/${id}/descartar`, {});
  }
}

// ---------- Revisão (etapas 2 e 3) ----------

export type EstadoItem = 'NOVO' | 'TRAVADO' | 'SEM_MUDANCA' | 'AUMENTO' | 'REDUCAO';
export type Decisao = 'CADASTRAR' | 'VINCULAR' | 'NAO_CADASTRAR' | 'ATUALIZAR' | 'MANTER';

export interface ProdutoCasado {
  id: number;
  nome: string;
  categoria_id: number;
  categoria_nome: string;
  unidade_venda: string;
  preco_atual: number;
  estoque_atual: number;
  preco_travado: boolean;
  margem_individual: number | null;
}

export interface ItemAnalise {
  item_id: number;
  n_item: number;
  x_prod: string;
  c_prod: string;
  c_ean: string | null;
  /** Código de barras da unidade avulsa tirado da nota (cEANTrib ou código de caixa), quando dá para saber. */
  codigo_unidade: string | null;
  /** Unidades avulsas em 1 unidade da nota, pela própria nota (qTrib ÷ qCom). */
  fator_nota: number | null;
  ncm: string | null;
  u_com: string;
  q_com: number;
  v_un_com: number;
  produto: ProdutoCasado | null;
  casado_por: 'VINCULO' | 'EAN' | 'ESCOLHA' | null;
  fator: number;
  custo_unitario: number;
  quantidade_estoque: number;
  estado: EstadoItem;
  margem_usada: 'INDIVIDUAL' | 'NOTA' | 'GLOBAL' | null;
  margem_percentual: number | null;
  preco_calculado: number | null;
  preco_sugerido: number | null;
  preco_proposto: number | null;
  preco_manual: number | null;
  final: number | null;
  restrita: boolean;
  restrita_motivo: string | null;
  decisao: Decisao | null;
  reducao_confirmada: boolean;
  /** Item novo: produtos do catálogo com nome parecido (para vincular em vez de cadastrar repetido). */
  parecidos: { id: number; nome: string }[];
}

export interface Analise {
  nota_id: number;
  estado_nota: EstadoNota;
  margem_global: number;
  margem_nota: number | null;
  arredondar_precos: boolean;
  mostrar_restritos: boolean;
  itens: ItemAnalise[];
  ocultos: ItemAnalise[];
  contadores: {
    exibidos: number;
    ocultos: number;
    novos: number;
    aumentos: number;
    reducoes: number;
    sem_mudanca: number;
    travados: number;
    propostas: number;
  };
}

export interface ItemNota {
  id: number;
  n_item: number;
  c_prod: string;
  c_ean: string | null;
  x_prod: string;
  ncm: string | null;
  u_com: string;
  q_com: number;
  v_un_com: number;
  v_prod: number;
  produto_id: number | null;
}

export interface NotaDetalhe extends NotaLinha {
  emitente_documento: string | null;
  destinatario_documento: string | null;
  autorizada_em: string | null;
  protocolo: string | null;
  valor_produtos: number | null;
  arquivo_nome: string | null;
  duplicada_de_id: number | null;
  margem_nota: number | null;
  ciencia_em: string | null;
  decidida_em: string | null;
  etiquetas_concluidas_em: string | null;
  itens: ItemNota[];
  parcelas: { id: number; numero: string | null; vencimento: string; valor: number; situacao: string; paga_em: string | null; do_xml: boolean }[];
}

/** "95,00" ou "95" → 9500 centavos; null se não for número. */
export function paraCentavos(texto: string): number | null {
  const limpo = texto.replace(/[R$\s.]/g, '').replace(',', '.');
  if (!limpo || isNaN(Number(limpo))) return null;
  return Math.round(Number(limpo) * 100);
}

/** Arredondamento do mapa 3.3, para prévias na tela (a regra oficial é a do back). */
export function arredondar(preco: number): number {
  const c = preco % 100;
  const base = preco - c;
  if (c === 0) return preco;
  if (c < 50) return base + 50;
  if (c < 90) return base + 90;
  return base + 99;
}

@Service()
export class RevisaoService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/notas`;

  nota(id: number): Observable<NotaDetalhe> {
    return this.http.get<NotaDetalhe>(`${this.url}/${id}`);
  }
  analise(id: number): Observable<Analise> {
    return this.http.get<Analise>(`${this.url}/${id}/analise`);
  }
  preco(nota: number, item: number, corpo: { acao: 'MANUAL' | 'TERMINAR_EM' | 'RESTAURAR'; preco?: number; final?: number }): Observable<ItemAnalise> {
    return this.http.patch<ItemAnalise>(`${this.url}/${nota}/itens/${item}/preco`, corpo);
  }
  margemNota(nota: number, percentual: number | null, salvarComoPadrao = false): Observable<Analise> {
    return this.http.put<Analise>(`${this.url}/${nota}/margem`, { percentual, salvar_como_padrao: salvarComoPadrao });
  }
  naoRestrito(nota: number, item: number): Observable<ItemAnalise> {
    return this.http.post<ItemAnalise>(`${this.url}/${nota}/itens/${item}/nao-restrito`, {});
  }
}

// ---------- Etapa 3: Você decide ----------

export type MarcaRestrita = 'AUTO' | 'RESTRITO' | 'NAO_RESTRITO';
export type ModoEntrada = 'AUTOMATICA' | 'POR_ITEM' | 'MANUAL';

export interface CadastroRapido {
  nome?: string | null;
  categoria_id?: number | null;
  unidade_venda?: string | null;
  codigo_barras?: string | null;
  estoque_minimo?: number | null;
}

export interface ItemDecisao extends ItemAnalise {
  cadastro: CadastroRapido | null;
  vincular_produto_id: number | null;
  atualizar_preco: boolean;
  entrada: number | null;
  estoque_entrar: boolean;
  pendencia: string | null;
}

export interface Parcela {
  id: number;
  numero: string | null;
  vencimento: string;
  valor: number;
  situacao: string;
  do_xml: boolean;
}

export interface Selecao {
  cadastros: number;
  vinculos: number;
  precos: number;
  reducoes: number;
  entradas: number;
  alteracoes: number;
  pendencias: string[];
  pode_aplicar: boolean;
}

export interface DecisaoNota {
  nota_id: number;
  estado_nota: EstadoNota;
  margem_global: number;
  margem_nota: number | null;
  arredondar_precos: boolean;
  modo_entrada_estoque: ModoEntrada;
  estoque_minimo_padrao: number;
  itens: ItemDecisao[];
  parcelas: Parcela[];
  selecao: Selecao;
  rascunho_salvo_em: string | null;
}

export interface EscolhaItem {
  decisao?: Decisao | null;
  vincular_produto_id?: number | null;
  fator?: number | null;
  atualizar_preco?: boolean | null;
  cadastro?: CadastroRapido | null;
  restrita_marca?: MarcaRestrita | null;
  reducao_confirmada?: boolean | null;
  estoque?: { entrar?: boolean; quantidade?: number | null } | null;
}

/** Item que o sistema não casou sozinho: cadastrar, vincular ou não cadastrar. */
export function itemNovo(i: ItemAnalise): boolean {
  return i.produto === null || i.casado_por === 'ESCOLHA';
}

@Service()
export class DecisaoService {
  private readonly http = inject(HttpClient);
  private readonly url = `${API_URL}/notas`;

  carregar(nota: number): Observable<DecisaoNota> {
    return this.http.get<DecisaoNota>(`${this.url}/${nota}/decisao`);
  }
  escolher(nota: number, item: number, corpo: EscolhaItem): Observable<DecisaoNota> {
    return this.http.put<DecisaoNota>(`${this.url}/${nota}/itens/${item}/escolha`, corpo);
  }
  rascunho(nota: number): Observable<DecisaoNota> {
    return this.http.post<DecisaoNota>(`${this.url}/${nota}/rascunho`, {});
  }
  adicionarParcela(nota: number, vencimento: string, valor: number): Observable<DecisaoNota> {
    return this.http.post<DecisaoNota>(`${this.url}/${nota}/parcelas`, { vencimento, valor });
  }
  removerParcela(nota: number, parcela: number): Observable<DecisaoNota> {
    return this.http.delete<DecisaoNota>(`${this.url}/${nota}/parcelas/${parcela}`);
  }
  aplicar(nota: number): Observable<{ nota_id: number; estado: EstadoNota }> {
    return this.http.post<{ nota_id: number; estado: EstadoNota }>(`${this.url}/${nota}/aplicar`, { autorizado: true });
  }
  rejeitar(nota: number): Observable<{ nota_id: number; estado: EstadoNota }> {
    return this.http.post<{ nota_id: number; estado: EstadoNota }>(`${this.url}/${nota}/rejeitar`, {});
  }
}
